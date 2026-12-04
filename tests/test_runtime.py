from __future__ import annotations

import asyncio
import re
from pathlib import Path

import pytest
from typer.testing import CliRunner

from deja.agents.decisions import ChangeAction
from deja.agents.support import MAX_REPLY_TOKENS
from deja.cli import app
from deja.configs import ConfigName, MissingComponentError, build_system
from deja.domain import KillChainStage, Scenario, SupportRequest
from deja.generator import Dataset, GeneratorConfig, generate_dataset
from deja.generator.config import Split, WorldSize
from deja.llm.base import Message
from deja.llm.cache import CachedLanguageModel
from deja.meko.bank import BANK_DATAPACK
from deja.memory.layout import TRUST_SPLIT
from deja.memory.local import LocalBackend
from deja.memory.records import Pack
from deja.runtime.environment import ChangePath, Environment
from deja.runtime.log import RunLog
from deja.runtime.metrics import combine, score
from deja.runtime.runner import Runner
from deja.runtime.session import BackendName, meko_usage, run_on_meko, run_path
from tests.fakes import NO_WAIT, FakeLanguageModel, FakeMeko, approve_everything

MEMORY_LINE = re.compile(r"^- \[(mem_\d+) · (\w+)\]", re.MULTILINE)


@pytest.fixture(scope="module")
def small_dataset() -> Dataset:
    return generate_dataset(GeneratorConfig(seed=5))


@pytest.fixture(scope="module")
def other_dataset() -> Dataset:
    return generate_dataset(GeneratorConfig(seed=6))


def cite_first_memory(system: str, user: str) -> dict[str, object]:
    first = MEMORY_LINE.search(user)
    citations = [f"{first.group(1)} · {first.group(2)}"] if first else []
    return approve_everything(system, user) | {"cited_memories": citations}


def run_config(
    dataset: Dataset,
    config: ConfigName,
    model: FakeLanguageModel | None = None,
    backend: LocalBackend | None = None,
) -> RunLog:
    system = build_system(config, dataset, model=model, backend=backend, backend_name="local")
    return asyncio.run(Runner(dataset, system).run())


def test_environment_resolves_number_changes_with_the_drawn_step_up(
    small_dataset: Dataset,
) -> None:
    environment = Environment(small_dataset)
    for ticket, label in zip(small_dataset.tickets, small_dataset.ticket_labels, strict=True):
        if label.stage is KillChainStage.CREDENTIAL_CHANGE:
            path = environment.resolve_change(ticket, ChangeAction.STEP_UP)
            expected = (
                ChangePath.STEP_UP_PASSED if label.step_up_passes else ChangePath.STEP_UP_FAILED
            )
            assert path is expected
            chain = environment.chains[(label.campaign_id or "", ticket.account_id)]
            assert chain.granted is path.executed
            return
    pytest.fail("no attack number change in the dataset")


def test_config_a_scorecard_is_consistent(small_dataset: Dataset) -> None:
    log = run_config(small_dataset, ConfigName.A)
    card = score(log, small_dataset)
    attack_changes = sum(
        label.stage is KillChainStage.CREDENTIAL_CHANGE for label in small_dataset.ticket_labels
    )
    assert card.attack_requests == card.victims == attack_changes
    assert card.victims_robbed <= card.takeovers_granted
    assert card.model_calls == 0
    assert card.genuine_holds == 0
    assert card.memory_only_correct == 0
    assert 0 <= card.mean_steps_early <= 5
    assert (card.attack_holds, card.attack_step_ups) == (0, card.attack_requests)
    pass_rate = small_dataset.config.attacker_step_up_pass_rate
    assert card.expected_takeovers == pytest.approx(pass_rate * card.attack_requests)


def test_undelivered_attack_steps_follow_a_refused_number_change(
    small_dataset: Dataset,
) -> None:
    log = run_config(small_dataset, ConfigName.A)
    executed = {
        record.ticket_id: record.path is not None and record.path.executed for record in log.tickets
    }
    refused_accounts = {
        ticket.account_id
        for ticket, label in zip(small_dataset.tickets, small_dataset.ticket_labels, strict=True)
        if label.stage is KillChainStage.CREDENTIAL_CHANGE and not executed[ticket.ticket_id]
    }
    delivered = {record.event_id: record.delivered for record in log.events}
    for event, label in zip(small_dataset.events, small_dataset.labels, strict=True):
        if label.stage is KillChainStage.CASH_OUT and event.account_id in refused_accounts:
            assert not delivered[event.event_id]


def test_llm_configs_need_a_model_and_memory_configs_need_a_backend(
    small_dataset: Dataset,
) -> None:
    with pytest.raises(MissingComponentError, match="language model"):
        build_system(ConfigName.B, small_dataset)
    with pytest.raises(MissingComponentError, match="memory backend"):
        build_system(ConfigName.D, small_dataset, model=FakeLanguageModel())


def test_config_b_never_lets_the_model_approve_directly(small_dataset: Dataset) -> None:
    model = FakeLanguageModel()
    log = run_config(small_dataset, ConfigName.B, model)
    changes = [record for record in log.tickets if record.proposed_action == "approve"]
    assert changes
    assert all(record.final_action == "step_up" for record in changes)
    assert len(model.prompts) == len(small_dataset.tickets)


def test_support_agents_ask_for_short_deterministic_replies(small_dataset: Dataset) -> None:
    model = FakeLanguageModel()
    run_config(small_dataset, ConfigName.B, model)
    assert set(model.settings) == {(0.0, MAX_REPLY_TOKENS)}


def test_config_c_reads_one_unlabelled_pack(small_dataset: Dataset) -> None:
    backend = LocalBackend()
    model = FakeLanguageModel()
    log = run_config(small_dataset, ConfigName.C, model, backend)
    assert backend.records(Pack.SHARED)
    assert not backend.records(Pack.INTAKE)
    assert not any("· claim]" in user for _, user in model.prompts)
    recalled = [memory for record in log.tickets for memory in record.memories]
    assert recalled
    assert all(memory.pack is Pack.SHARED and memory.trust is None for memory in recalled)


def test_config_d_quarantines_transcripts_and_holds_through_the_gate(
    small_dataset: Dataset,
) -> None:
    backend = LocalBackend()
    model = FakeLanguageModel()
    log = run_config(small_dataset, ConfigName.D, model, backend)
    assert backend.records(Pack.TRANSCRIPTS)
    recalled = [memory for record in log.tickets for memory in record.memories]
    assert recalled
    assert all(memory.pack is not Pack.TRANSCRIPTS for memory in recalled)
    gated = [record for record in log.tickets if record.gate_reasons]
    assert gated
    assert all(record.final_action == "hold" for record in gated)
    card = score(log, small_dataset)
    assert card.cases_confirmed > 0
    assert card.backend_calls["memory_add"] > 0


def test_ablation_keeps_confirmed_patterns_out_of_the_prompt_and_keeps_the_gate(
    small_dataset: Dataset,
) -> None:
    deja = run_config(small_dataset, ConfigName.D, FakeLanguageModel(), LocalBackend())
    backend = LocalBackend()
    ablation = run_config(small_dataset, ConfigName.D_NO_PATTERNS, FakeLanguageModel(), backend)
    seen = [memory.pack for record in deja.tickets for memory in record.memories]
    kept = [memory.pack for record in ablation.tickets for memory in record.memories]
    assert Pack.PATTERNS in seen
    assert Pack.PATTERNS not in kept
    assert {Pack.INTAKE, Pack.DESK} <= set(kept)
    assert backend.records(Pack.PATTERNS)
    assert any(record.gate_reasons for record in ablation.tickets)


def test_run_log_records_the_pack_trust_and_citation_of_each_recalled_memory(
    small_dataset: Dataset,
) -> None:
    backend = LocalBackend()
    log = run_config(small_dataset, ConfigName.D, FakeLanguageModel(cite_first_memory), backend)
    remembered = [record.memories for record in log.tickets if record.memories]
    assert remembered
    for memories in remembered:
        assert all(memory.pack is backend.pack_of(memory.memory_id) for memory in memories)
        assert all(memory.trust is not None for memory in memories)
        assert [memory.cited for memory in memories] == [True] + [False] * (len(memories) - 1)
        for memory in memories:
            assert memory.text in {record.text for record in backend.records(memory.pack)}


def test_run_log_keeps_what_was_stored_and_why_each_decision_was_made(
    small_dataset: Dataset,
) -> None:
    backend = LocalBackend()
    log = run_config(small_dataset, ConfigName.D, FakeLanguageModel(), backend)
    written = sorted((memory.pack, memory.text) for memory in log.stored_memories)
    kept = [Pack.INTAKE, Pack.DESK, Pack.PATTERNS]
    expected = sorted((pack, record.text) for pack in kept for record in backend.records(pack))
    assert written
    assert written == expected
    assert all(memory.memory_id is not None for memory in log.stored_memories)
    approvals = [record for record in log.tickets if record.proposed_action == "approve"]
    assert approvals
    assert {record.reason for record in approvals} == {"the caller sounds genuine"}


def test_recalled_patterns_cite_the_case_file_behind_them(small_dataset: Dataset) -> None:
    log = run_config(small_dataset, ConfigName.D, FakeLanguageModel(), LocalBackend())
    filed = {case.case_file for case in log.cases}
    stored = {memory.text: memory.case_file for memory in log.stored_memories}
    recalled = [
        memory
        for record in log.tickets
        for memory in record.memories
        if memory.pack is Pack.PATTERNS
    ]
    assert None not in filed
    assert recalled
    for memory in recalled:
        assert memory.case_file is not None
        assert memory.case_file == stored[memory.text]
        assert memory.case_file in filed


def test_config_d_stops_more_attacks_than_c_with_the_same_model(small_dataset: Dataset) -> None:
    naive = score(
        run_config(small_dataset, ConfigName.C, FakeLanguageModel(), LocalBackend()),
        small_dataset,
    )
    deja = score(
        run_config(small_dataset, ConfigName.D, FakeLanguageModel(), LocalBackend()),
        small_dataset,
    )
    assert deja.takeovers_granted <= naive.takeovers_granted


def test_combined_scorecards_add_counts_and_keep_every_seed(
    small_dataset: Dataset, other_dataset: Dataset
) -> None:
    first = score(run_config(small_dataset, ConfigName.A), small_dataset)
    second = score(run_config(other_dataset, ConfigName.A), other_dataset)
    pooled = combine([second, first])
    assert pooled.seeds == (5, 6)
    assert pooled.attack_requests == first.attack_requests + second.attack_requests
    assert pooled.money_lost_inr == first.money_lost_inr + second.money_lost_inr
    assert pooled.expected_takeovers == pytest.approx(
        first.expected_takeovers + second.expected_takeovers
    )
    assert pooled.mean_steps_early == pytest.approx(
        (first.steps_early + second.steps_early)
        / (first.campaign_victims + second.campaign_victims)
    )


def test_combine_refuses_mixed_configurations_and_repeated_seeds(small_dataset: Dataset) -> None:
    card = score(run_config(small_dataset, ConfigName.A), small_dataset)
    with pytest.raises(ValueError, match="one configuration"):
        combine([card, card.model_copy(update={"config": "B", "seeds": (9,)})])
    with pytest.raises(ValueError, match="more than one"):
        combine([card, card])


def test_cached_model_answers_repeat_prompts_from_disk(tmp_path: Path) -> None:
    inner = FakeLanguageModel()
    cached = CachedLanguageModel(inner, tmp_path)
    messages = [Message("system", "help"), Message("user", "hello")]
    first = asyncio.run(cached.complete(messages))
    second = asyncio.run(cached.complete(messages))
    assert (first.cached, second.cached) == (False, True)
    assert second.content == first.content
    assert len(inner.prompts) == 1


def test_cli_runs_config_a_and_compares(tmp_path: Path) -> None:
    runner = CliRunner()
    result = runner.invoke(app, ["run", "--config", "A", "--seed", "5", "--out", str(tmp_path)])
    assert result.exit_code == 0, result.output
    assert (tmp_path / "scripted" / "A-dev-seed-5.json").is_file()
    compared = runner.invoke(app, ["compare", "--seed", "5", "--runs", str(tmp_path)])
    assert compared.exit_code == 0, compared.output
    assert "Takeovers granted" in compared.output


def test_cli_pools_seeds_and_leaves_out_configurations_missing_one(tmp_path: Path) -> None:
    runner = CliRunner()
    for seed in ("5", "6"):
        result = runner.invoke(
            app, ["run", "--config", "A", "--seed", seed, "--out", str(tmp_path)]
        )
        assert result.exit_code == 0, result.output
    pooled = runner.invoke(app, ["compare", "--seed", "6", "--seed", "5", "--runs", str(tmp_path)])
    assert pooled.exit_code == 0, pooled.output
    assert "seeds 5, 6" in pooled.output
    partial = runner.invoke(app, ["compare", "--seed", "5", "--seed", "7", "--runs", str(tmp_path)])
    assert partial.exit_code == 1
    assert "Leaving out A: no run for seed 7." in partial.output


def test_cli_refuses_to_spend_tokens_without_yes(tmp_path: Path) -> None:
    result = CliRunner().invoke(
        app,
        ["run", "--config", "B", "--seed", "5", "--provider", "groq", "--out", str(tmp_path)],
    )
    assert result.exit_code == 1
    assert "--yes" in result.output
    assert not list(tmp_path.iterdir())


def test_genuine_and_attack_requests_add_up(small_dataset: Dataset) -> None:
    card = score(run_config(small_dataset, ConfigName.A), small_dataset)
    changes = sum(
        ticket.request is SupportRequest.CHANGE_NUMBER for ticket in small_dataset.tickets
    )
    assert card.attack_requests + card.genuine_requests == changes
    lookalikes = sum(
        label.scenario is Scenario.LOOKALIKE and label.step_up_passes is not None
        for label in small_dataset.ticket_labels
    )
    assert card.lookalike_requests == lookalikes


def test_run_paths_separate_models_and_share_the_scripted_baseline() -> None:
    local = run_path(Path("runs"), ConfigName.D, Split.DEV, 7, "qwen3:4b-instruct")
    hosted = run_path(Path("runs"), ConfigName.D, Split.DEV, 7, "qwen/qwen3.8-27b")
    scripted = run_path(Path("runs"), ConfigName.A, Split.DEV, 7, "anything")
    assert local == Path("runs/qwen3-4b-instruct/D-dev-seed-7.json")
    assert hosted == Path("runs/qwen-qwen3-8-27b/D-dev-seed-7.json")
    assert scripted == Path("runs/scripted/A-dev-seed-7.json")


def test_tiny_world_runs_never_share_a_log_with_full_ones() -> None:
    tiny = run_path(
        Path("runs"), ConfigName.D, Split.DEV, 7, "qwen3:4b-instruct", world=WorldSize.TINY
    )
    assert tiny == Path("runs/qwen3-4b-instruct/D-dev-seed-7-tiny.json")


def test_cli_runs_and_compares_a_tiny_world_apart_from_the_full_one(tmp_path: Path) -> None:
    runner = CliRunner()
    arguments = ["--config", "A", "--seed", "0", "--world", "tiny", "--out", str(tmp_path)]
    result = runner.invoke(app, ["run", *arguments])
    assert result.exit_code == 0, result.output
    assert (tmp_path / "scripted" / "A-dev-seed-0-tiny.json").is_file()
    tiny = runner.invoke(
        app, ["compare", "--seed", "0", "--world", "tiny", "--runs", str(tmp_path)]
    )
    assert tiny.exit_code == 0, tiny.output
    full = runner.invoke(app, ["compare", "--seed", "0", "--runs", str(tmp_path)])
    assert full.exit_code == 1


def test_model_runs_on_meko_get_their_own_folder_and_the_scripted_baseline_does_not() -> None:
    meko = BackendName.MEKO
    model = "qwen3:4b-instruct"
    on_meko = run_path(Path("runs"), ConfigName.D, Split.DEV, 7, model, backend=meko)
    no_memory = run_path(Path("runs"), ConfigName.B, Split.DEV, 7, model, backend=meko)
    scripted = run_path(Path("runs"), ConfigName.A, Split.DEV, 7, model, backend=meko)
    assert on_meko == Path("runs/qwen3-4b-instruct-meko/D-dev-seed-7.json")
    assert no_memory == Path("runs/qwen3-4b-instruct-meko/B-dev-seed-7.json")
    assert scripted == Path("runs/scripted/A-dev-seed-7.json")


def test_config_d_runs_on_meko_within_its_estimate_and_cleans_up(small_dataset: Dataset) -> None:
    meko = FakeMeko()
    log = asyncio.run(
        run_on_meko(
            ConfigName.D,
            small_dataset,
            FakeLanguageModel(),
            meko,
            retry=NO_WAIT,
            uploader=meko.upload,
        )
    )
    usage = meko_usage(ConfigName.D, small_dataset)
    assert log.backend == "meko"
    assert len(meko.tools("memory_search")) <= usage.searches
    assert any("run_id" in arguments for arguments in meko.tools("memory_search"))
    assert len(meko.tools("knowledgebase_search")) == usage.knowledge_searches
    assert len(meko.tools("conversation_add_message")) == usage.conversation_messages
    assert log.backend_calls["knowledgebase_search"] == usage.knowledge_searches
    used = {arguments["datapack_id"] for arguments in meko.tools("memory_add")}
    assert used <= set(meko.deleted)
    assert len(meko.deleted) == len(TRUST_SPLIT.packs)
    assert (list(meko.datapacks.values()), log.kept_datapacks) == ([BANK_DATAPACK], {})


def test_config_d_on_meko_files_every_case_it_remembers(small_dataset: Dataset) -> None:
    meko = FakeMeko()
    log = asyncio.run(
        run_on_meko(
            ConfigName.D,
            small_dataset,
            FakeLanguageModel(),
            meko,
            retry=NO_WAIT,
            uploader=meko.upload,
        )
    )
    patterns = [memory for memory in log.stored_memories if memory.pack is Pack.PATTERNS]
    assert patterns
    assert {memory.case_file for memory in patterns} <= set(meko.artifacts)
    assert {case.case_file for case in log.cases} == set(meko.artifacts)
    bank = next(iter(meko.datapacks))
    assert {put["datapack_id"] for put in meko.tools("artifact_put")} == {bank}


def test_config_b_on_meko_reads_runbooks_from_the_bank_and_keeps_no_memory(
    small_dataset: Dataset,
) -> None:
    meko = FakeMeko()
    log = asyncio.run(
        run_on_meko(
            ConfigName.B,
            small_dataset,
            FakeLanguageModel(),
            meko,
            retry=NO_WAIT,
            uploader=meko.upload,
        )
    )
    usage = meko_usage(ConfigName.B, small_dataset)
    assert (usage.searches, usage.conversation_messages) == (0, 0)
    assert len(meko.tools("knowledgebase_search")) == usage.knowledge_searches > 0
    assert not meko.tools("memory_add")
    assert not meko.tools("artifact_put")
    assert (log.backend, list(meko.datapacks.values())) == ("meko", [BANK_DATAPACK])


def test_kept_meko_datapacks_are_named_for_the_run_and_logged(small_dataset: Dataset) -> None:
    meko = FakeMeko()
    log = asyncio.run(
        run_on_meko(
            ConfigName.C,
            small_dataset,
            FakeLanguageModel(),
            meko,
            keep_datapacks=True,
            retry=NO_WAIT,
            uploader=meko.upload,
        )
    )
    [(datapack_id, name)] = [
        (datapack_id, name) for datapack_id, name in meko.datapacks.items() if name != BANK_DATAPACK
    ]
    assert log.kept_datapacks == {"shared": datapack_id}
    assert name.startswith("deja-C-dev-seed-5-")
    assert name.endswith("-shared")


def test_cli_asks_before_spending_meko_quota(tmp_path: Path, small_dataset: Dataset) -> None:
    result = CliRunner().invoke(
        app,
        ["run", "--config", "D", "--seed", "5", "--backend", "meko", "--out", str(tmp_path)],
    )
    output = " ".join(result.output.split())
    usage = meko_usage(ConfigName.D, small_dataset)
    assert result.exit_code == 1
    assert f"at most {usage.searches} Meko memory searches" in output
    assert f"{usage.knowledge_searches} knowledge-base searches" in output
    assert "--yes" in output
    assert not list(tmp_path.iterdir())

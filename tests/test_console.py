from __future__ import annotations

import asyncio
from pathlib import Path

import pytest
from typer.testing import CliRunner

from deja.cli import app
from deja.configs import ConfigName, build_system
from deja.console.export import STOPPING_ACTIONS, ConsoleData, Verdict, console_data
from deja.console.site import DATA_FILE, DATA_GLOBAL, SCHEMA_PATH, console_schema
from deja.domain import SupportRequest
from deja.generator import Dataset, GeneratorConfig, generate_dataset
from deja.generator.config import WorldSize
from deja.memory.local import LocalBackend
from deja.runtime.blast import planted_tickets
from deja.runtime.log import RunLog
from deja.runtime.review import Withheld, review
from deja.runtime.runner import Runner
from tests.fakes import FakeLanguageModel

SEED = 5
CONFIGS = (ConfigName.A, ConfigName.B, ConfigName.C, ConfigName.D)


@pytest.fixture(scope="module")
def dataset() -> Dataset:
    return generate_dataset(GeneratorConfig(seed=SEED))


@pytest.fixture(scope="module")
def logs(dataset: Dataset) -> dict[ConfigName, RunLog]:
    runs: dict[ConfigName, RunLog] = {}
    for config in CONFIGS:
        model = FakeLanguageModel() if config.uses_model else None
        backend = LocalBackend() if config.uses_memory else None
        system = build_system(config, dataset, model=model, backend=backend, backend_name="local")
        runs[config] = asyncio.run(Runner(dataset, system).run())
    return runs


@pytest.fixture(scope="module")
def data(dataset: Dataset, logs: dict[ConfigName, RunLog]) -> ConsoleData:
    return console_data(
        {config: {SEED: log} for config, log in logs.items()},
        {SEED: dataset},
        model="fake-model",
        backend="local",
        world=WorldSize.FULL,
    )


def test_console_data_covers_every_ticket_for_every_configuration(
    data: ConsoleData, dataset: Dataset
) -> None:
    world = data.worlds[str(SEED)]
    ticket_ids = [ticket.ticket_id for ticket in dataset.tickets]
    assert [ticket.ticket_id for ticket in world.tickets] == ticket_ids
    assert [config.name for config in data.configs] == [config.value for config in CONFIGS]
    for config in CONFIGS:
        assert set(world.decisions[config.value]) == set(ticket_ids)
    assert set(world.memories) == {ConfigName.C.value, ConfigName.D.value}


def test_console_data_survives_a_json_round_trip(data: ConsoleData) -> None:
    assert ConsoleData.model_validate_json(data.model_dump_json()) == data


def test_one_seed_pools_to_its_own_scorecards(data: ConsoleData) -> None:
    world = data.worlds[str(SEED)]
    assert data.pooled == world.scorecards


def test_verdicts_follow_the_ground_truth(data: ConsoleData) -> None:
    world = data.worlds[str(SEED)]
    for decisions in world.decisions.values():
        for ticket in world.tickets:
            decision = decisions[ticket.ticket_id]
            if ticket.request == SupportRequest.HELP.value:
                continue
            stopped = decision.final in STOPPING_ACTIONS
            attack = ticket.truth.campaign_id is not None
            if attack:
                assert (decision.verdict is Verdict.RIGHT) == stopped
            else:
                assert (decision.verdict is Verdict.WRONG) == stopped


def test_victims_add_up_to_the_scorecard(data: ConsoleData) -> None:
    world = data.worlds[str(SEED)]
    for name, card in world.scorecards.items():
        assert len(world.victims) == card.victims
        assert (
            sum(victim.outcomes[name].lost_inr for victim in world.victims) == card.money_lost_inr
        )
    for victim in world.victims:
        assert victim.request_id in {step.ref for step in victim.steps}
        assert [step.at for step in victim.steps] == sorted(step.at for step in victim.steps)


def test_memory_views_separate_stored_from_extracted_memories(
    data: ConsoleData, logs: dict[ConfigName, RunLog]
) -> None:
    world = data.worlds[str(SEED)]
    naive = world.memories[ConfigName.C.value]
    deja = world.memories[ConfigName.D.value]
    assert any(memory.extracted for memory in naive.values())
    assert not any(memory.extracted for memory in deja.values())
    assert all(memory.pack != "transcripts" for memory in deja.values())
    for config in (ConfigName.C, ConfigName.D):
        recalls = sum(len(record.memories) for record in logs[config].tickets)
        views = world.memories[config.value].values()
        assert sum(memory.recalled for memory in views) == recalls


def test_evidence_lines_appear_only_under_confirmed_patterns_in_deja(data: ConsoleData) -> None:
    world = data.worlds[str(SEED)]
    for name, decisions in world.decisions.items():
        for decision in decisions.values():
            for recall in decision.recalled:
                if recall.evidence is None:
                    continue
                assert name == ConfigName.D.value
                assert world.memories[name][recall.memory_id].trust == "confirmed"


def test_web_types_follow_the_console_schema() -> None:
    root = Path(__file__).resolve().parents[1]
    committed = (root / SCHEMA_PATH).read_text(encoding="utf-8")
    assert committed == console_schema(), "run: uv run python scripts/console_schema.py"


def test_cli_exports_console_data_from_saved_runs(tmp_path: Path) -> None:
    runner = CliRunner()
    runs = tmp_path / "runs"
    site = tmp_path / "site"
    result = runner.invoke(app, ["run", "--config", "A", "--seed", str(SEED), "--out", str(runs)])
    assert result.exit_code == 0, result.output
    built = runner.invoke(
        app, ["console", "--seed", str(SEED), "--runs", str(runs), "--out", str(site)]
    )
    assert built.exit_code == 0, built.output
    assert "make site" in built.output
    script = (site / DATA_FILE).read_text(encoding="utf-8")
    prefix = f"window.{DATA_GLOBAL} = "
    assert script.startswith(prefix)
    payload = ConsoleData.model_validate_json(
        script.removeprefix(prefix).rstrip().removesuffix(";")
    )
    assert [config.name for config in payload.configs] == ["A"]


def test_cli_console_needs_saved_runs(tmp_path: Path) -> None:
    result = CliRunner().invoke(
        app, ["console", "--seed", str(SEED), "--runs", str(tmp_path), "--out", str(tmp_path / "s")]
    )
    assert result.exit_code == 1
    assert not (tmp_path / "s").exists()


def test_console_data_traces_planted_stories_for_memory_configurations(
    data: ConsoleData, dataset: Dataset
) -> None:
    world = data.worlds[str(SEED)]
    assert set(world.blast) == {ConfigName.C.value, ConfigName.D.value}
    planted = {ticket.ticket_id for ticket in planted_tickets(dataset)}
    for config in (ConfigName.C, ConfigName.D):
        summary = world.blast[config.value].summary
        assert summary.stories == len(planted)
        flagged = [memory for memory in world.memories[config.value].values() if memory.planted]
        assert flagged
        assert all(memory.origin in planted for memory in flagged)
    assert world.blast[ConfigName.D.value].summary.other_customer_changes == 0
    assert world.blast[ConfigName.C.value].reviews == {}


def test_console_data_attaches_saved_reviews(
    dataset: Dataset, logs: dict[ConfigName, RunLog]
) -> None:
    result = asyncio.run(review(ConfigName.C, dataset, FakeLanguageModel(), Withheld.PLACEBO))
    data = console_data(
        {config: {SEED: log} for config, log in logs.items()},
        {SEED: dataset},
        model="fake-model",
        backend="local",
        world=WorldSize.FULL,
        reviews={ConfigName.C: {SEED: {Withheld.PLACEBO: result}}},
    )
    view = data.worlds[str(SEED)].blast[ConfigName.C.value].reviews["placebo"]
    assert (view.origins, view.withheld) == (len(result.origins), len(result.quarantined))
    assert len(view.changes) == len(result.changes)

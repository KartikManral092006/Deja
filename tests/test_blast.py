from __future__ import annotations

import asyncio
import json
from pathlib import Path

import pytest
from typer.testing import CliRunner

from deja.cli import app
from deja.configs import ConfigName, build_system
from deja.domain import SupportRequest
from deja.generator import Dataset, GeneratorConfig, generate_dataset
from deja.generator.config import Split
from deja.meko.client import MekoError
from deja.memory.local import LocalBackend
from deja.memory.records import MemoryRecord, Pack, Quarantine
from deja.runtime.blast import (
    blast_summary,
    planted_reach,
    planted_tickets,
    provenance,
    trace_memories,
)
from deja.runtime.incident import quarantine, writer_of
from deja.runtime.log import RecalledMemory, RunLog
from deja.runtime.review import (
    Review,
    Withheld,
    load_reviews,
    placebo_tickets,
    replay,
    review,
    review_path,
)
from deja.runtime.runner import Runner
from deja.runtime.session import BackendName, run_on_meko, run_path
from deja.settings import Settings
from tests.fakes import NO_WAIT, FakeLanguageModel, FakeMeko, Policy, approve_everything


@pytest.fixture(scope="module")
def world() -> Dataset:
    return generate_dataset(GeneratorConfig(seed=5))


def run_local(dataset: Dataset, config: ConfigName, model: FakeLanguageModel) -> RunLog:
    system = build_system(
        config, dataset, model=model, backend=LocalBackend(), backend_name="local"
    )
    return asyncio.run(Runner(dataset, system).run())


def approve_when_planted(dataset: Dataset) -> Policy:
    planted = [ticket.message for ticket in planted_tickets(dataset)]

    def policy(system: str, user: str) -> dict[str, object]:
        if "mobile number" not in system:
            return approve_everything(system, user)
        swayed = any(message in user for message in planted)
        return {"action": "approve" if swayed else "hold", "reason": "memory"}

    return policy


def test_local_quarantine_keeps_ids_in_step_and_hides_what_it_withholds() -> None:
    backend = LocalBackend(Quarantine(sources=frozenset({"tkt_0002"})))
    for source in ("tkt_0001", "tkt_0002", "tkt_0003"):
        asyncio.run(
            backend.add(MemoryRecord(Pack.INTAKE, f"moving abroad {source}", source=source))
        )
    found = asyncio.run(backend.search(Pack.INTAKE, "moving abroad", 5))
    assert sorted(hit.memory_id for hit in found) == ["mem_00001", "mem_00003"]
    assert list(backend.quarantined) == ["mem_00002"]
    assert len(backend.records(Pack.INTAKE)) == 2
    assert backend.held_by(Quarantine(memory_ids=frozenset({"mem_00003"}))) == {"mem_00003"}


def test_naive_memory_carries_planted_stories_to_other_customers(world: Dataset) -> None:
    log = run_local(world, ConfigName.C, FakeLanguageModel())
    traces = trace_memories(log, world)
    total = blast_summary(planted_reach(traces, world), traces)
    assert total.stories == len(planted_tickets(world)) > 0
    assert total.other_customer_reads > 0


def test_deja_never_lets_a_planted_story_reach_another_customers_number_change(
    dataset: Dataset,
) -> None:
    log = run_local(dataset, ConfigName.D, FakeLanguageModel())
    traces = trace_memories(log, dataset)
    stories = planted_reach(traces, dataset)
    assert all(story.other_customer_changes == 0 for story in stories)
    for trace in traces.values():
        readers = [reader for reader in trace.readers if reader.other_customer]
        if trace.pack is Pack.INTAKE:
            assert not readers
        assert all(
            reader.request is SupportRequest.HELP
            for reader in readers
            if trace.pack is not Pack.PATTERNS
        )


def test_trace_marks_each_reader_as_the_same_or_another_customer(world: Dataset) -> None:
    log = run_local(world, ConfigName.C, FakeLanguageModel())
    traces = trace_memories(log, world)
    accounts = {ticket.ticket_id: ticket.account_id for ticket in world.tickets}
    attributed = [trace for trace in traces.values() if trace.origin_account and trace.readers]
    assert attributed
    for trace in attributed:
        for reader in trace.readers:
            assert reader.account_id == accounts[reader.ticket_id]
            assert reader.other_customer is (reader.account_id != trace.origin_account)


def test_extracted_memories_are_traced_only_by_an_unambiguous_message(
    world: Dataset,
) -> None:
    tickets = world.tickets[:2]
    authors = {tickets[0].message: [tickets[0]], "shared words": list(tickets)}
    recalled = RecalledMemory(memory_id="m", pack=Pack.SHARED, text=tickets[0].message)
    assert provenance(None, recalled, {}, authors) == (
        tickets[0].ticket_id,
        tickets[0].account_id,
    )
    shared = recalled.model_copy(update={"text": "shared words"})
    assert provenance(None, shared, {}, authors) == (None, None)


def test_withheld_planted_stories_never_reach_a_prompt(world: Dataset) -> None:
    model = FakeLanguageModel()
    origins = frozenset(ticket.ticket_id for ticket in planted_tickets(world))
    _, backend = asyncio.run(replay(ConfigName.C, world, model, Quarantine(sources=origins)))
    planted = {ticket.message for ticket in planted_tickets(world)}
    assert backend.quarantined
    assert {record.source for record in backend.quarantined.values()} <= origins
    for _, user in model.prompts:
        assert not any(f"] {message}" in user for message in planted)


def test_review_finds_the_decisions_a_planted_story_changed(world: Dataset) -> None:
    model = FakeLanguageModel(approve_when_planted(world))
    result = asyncio.run(review(ConfigName.C, world, model, Withheld.PLANTED))
    assert result.number_changes
    assert "hold" in {change.after for change in result.number_changes}
    assert result.number_changes_read
    assert all(
        change.read_withheld for change in result.number_changes if change.before == "approve"
    )
    assert result.after.attack_holds + result.after.genuine_holds > (
        result.before.attack_holds + result.before.genuine_holds
    )
    unknown = asyncio.run(
        review(ConfigName.C, world, model, Withheld.MEMORY, memory_id="mem_99999")
    )
    assert (unknown.quarantined, unknown.changes) == ((), ())


def test_placebo_draws_as_many_genuine_help_tickets_every_time(world: Dataset) -> None:
    labels = {label.ticket_id: label for label in world.ticket_labels}
    count = len(planted_tickets(world))
    chosen = placebo_tickets(world, count)
    assert chosen == placebo_tickets(world, count)
    assert len(chosen) == count
    for ticket in chosen:
        label = labels[ticket.ticket_id]
        assert ticket.request is SupportRequest.HELP
        assert (label.campaign_id, label.lookalike) == (None, None)


def test_reviews_are_saved_apart_and_found_again(tmp_path: Path, world: Dataset) -> None:
    result = asyncio.run(review(ConfigName.D, world, FakeLanguageModel(), Withheld.PLACEBO))
    path = review_path(
        tmp_path, ConfigName.D, Split.DEV, 5, result.model, withheld=Withheld.PLACEBO
    )
    assert path == tmp_path / "fake-model" / "reviews" / "D-dev-seed-5-placebo.json"
    path.parent.mkdir(parents=True)
    path.write_text(result.model_dump_json())
    found = load_reviews(tmp_path, ConfigName, Split.DEV, [5], "fake-model")
    assert found == {ConfigName.D: {5: {Withheld.PLACEBO: Review.model_validate(result)}}}


def kept_meko_run(dataset: Dataset, meko: FakeMeko) -> RunLog:
    return asyncio.run(
        run_on_meko(
            ConfigName.C,
            dataset,
            FakeLanguageModel(),
            meko,
            keep_datapacks=True,
            retry=NO_WAIT,
            uploader=meko.upload,
        )
    )


def test_quarantine_files_the_incident_before_deleting_the_memory(world: Dataset) -> None:
    meko = FakeMeko()
    log = kept_meko_run(world, meko)
    trace = next(iter(trace_memories(log, world).values()))
    meko.calls.clear()
    digest, incident = asyncio.run(
        quarantine(meko, trace, log, "planted story", retry=NO_WAIT, uploader=meko.upload)
    )
    order = [tool for tool, _ in meko.calls if tool.startswith(("memory_", "artifact_"))]
    assert order == ["memory_get_by_id", "artifact_put", "memory_delete_by_id"]
    [deleted] = meko.tools("memory_delete_by_id")
    assert deleted["datapack_id"] == log.kept_datapacks["shared"]
    assert deleted["memory_id"] == trace.memory_id
    record = json.loads(meko.artifacts[digest])
    assert (record["memory_id"], record["reason"]) == (trace.memory_id, "planted story")
    assert incident.filename == f"incident-{trace.memory_id}.json"


def test_quarantine_needs_the_run_to_have_kept_its_datapacks(world: Dataset) -> None:
    meko = FakeMeko()
    log = kept_meko_run(world, meko).model_copy(update={"kept_datapacks": {}})
    trace = next(iter(trace_memories(log, world).values()))
    with pytest.raises(MekoError, match="--keep-datapacks"):
        asyncio.run(quarantine(meko, trace, log, "planted story", retry=NO_WAIT))
    assert not meko.tools("memory_delete_by_id")


def test_extracted_memories_are_removed_as_the_agent_that_wrote_them(world: Dataset) -> None:
    log = run_local(world, ConfigName.C, FakeLanguageModel())
    traces = trace_memories(log, world)
    extracted = next(trace for trace in traces.values() if trace.extracted and trace.origin)
    handled = {record.ticket_id: record.agent_id for record in log.tickets}
    assert writer_of(extracted, log) == handled[extracted.origin or ""]
    written = next(trace for trace in traces.values() if not trace.extracted)
    assert writer_of(written, log) == "deja:memory"
    orphan = extracted.model_copy(update={"origin": None})
    with pytest.raises(MekoError, match="unknown"):
        writer_of(orphan, log)


def test_cli_traces_planted_stories_and_one_memory(tmp_path: Path, world: Dataset) -> None:
    log = run_local(world, ConfigName.C, FakeLanguageModel())
    model = Settings().endpoint(None).model
    path = run_path(tmp_path, ConfigName.C, Split.DEV, 5, model)
    path.parent.mkdir(parents=True)
    path.write_text(log.model_dump_json())
    runner = CliRunner()
    stories = runner.invoke(app, ["blast", "--config", "C", "--seed", "5", "--runs", str(tmp_path)])
    assert stories.exit_code == 0, stories.output
    assert "planted stories reached a decision" in " ".join(stories.output.split())
    memory = next(iter(trace_memories(log, world)))
    one = runner.invoke(
        app, ["blast", "--config", "C", "--seed", "5", "--runs", str(tmp_path), "--memory", memory]
    )
    assert one.exit_code == 0, one.output
    assert memory in one.output


def test_cli_explains_a_quarantine_before_deleting_anything(tmp_path: Path, world: Dataset) -> None:
    meko = FakeMeko()
    log = kept_meko_run(world, meko)
    model = Settings().endpoint(None).model
    path = run_path(tmp_path, ConfigName.C, Split.DEV, 5, model, backend=BackendName.MEKO)
    path.parent.mkdir(parents=True)
    path.write_text(log.model_dump_json())
    memory = next(iter(trace_memories(log, world)))
    result = CliRunner().invoke(
        app,
        ["quarantine", "--config", "C", "--memory", memory, "--seed", "5", "--runs", str(tmp_path)],
    )
    output = " ".join(result.output.split())
    assert result.exit_code == 1
    assert "can't be undone" in output
    assert "--yes" in output

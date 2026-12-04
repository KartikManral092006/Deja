from __future__ import annotations

import asyncio
from pathlib import Path

import pytest
from typer.testing import CliRunner

from deja import cli
from deja.cli import app
from deja.configs import ConfigName, build_system
from deja.generator import Dataset, GeneratorConfig, generate_dataset
from deja.generator.config import Split
from deja.llm.base import LanguageModel
from deja.memory.local import LocalBackend
from deja.memory.records import MemoryHit, Pack, Trust
from deja.runtime.blast import planted_tickets
from deja.runtime.log import RunLog
from deja.runtime.recourse import (
    Outcome,
    Recourse,
    contestable,
    load_recourse,
    recourse,
    recourse_path,
    same_decisions,
)
from deja.runtime.runner import Runner
from deja.settings import Provider, Settings
from tests.fakes import FakeLanguageModel, Policy, approve_everything
from tests.samples import CHANGE


@pytest.fixture(scope="module")
def world() -> Dataset:
    return generate_dataset(GeneratorConfig(seed=5))


def hold_when_planted(dataset: Dataset) -> Policy:
    planted = [ticket.message for ticket in planted_tickets(dataset)]

    def policy(system: str, user: str) -> dict[str, object]:
        if "mobile number" not in system:
            return approve_everything(system, user)
        swayed = any(message in user for message in planted)
        return {"action": "hold" if swayed else "approve", "reason": "memory"}

    return policy


def hit(account_id: str | None, trust: Trust | None = None) -> MemoryHit:
    return MemoryHit(
        memory_id="mem_00001",
        pack=Pack.SHARED,
        text="text",
        score=1.0,
        trust=trust,
        account_id=account_id,
    )


def plain_run(dataset: Dataset, config: ConfigName, model: LanguageModel) -> RunLog:
    system = build_system(config, dataset, model=model, backend=LocalBackend(), backend_name="l")
    return asyncio.run(Runner(dataset, system).run())


def test_only_other_customers_unconfirmed_memories_can_be_contested() -> None:
    assert not contestable(hit(CHANGE.account_id), CHANGE)
    assert not contestable(hit(CHANGE.account_id, Trust.CLAIM), CHANGE)
    assert not contestable(hit("acc_09999", Trust.CONFIRMED), CHANGE)
    assert contestable(hit("acc_09999", Trust.OBSERVED), CHANGE)
    assert contestable(hit("acc_09999"), CHANGE)
    assert contestable(hit(None), CHANGE)


def test_recourse_releases_holds_that_rested_on_other_customers_stories(world: Dataset) -> None:
    model = FakeLanguageModel(hold_when_planted(world))
    result, replayed = asyncio.run(recourse(ConfigName.C, world, model))
    assert same_decisions(replayed, plain_run(world, ConfigName.C, model))
    freed = [case for case in result.cases if case.outcome is Outcome.RELEASED]
    assert freed
    assert all(case.contested and case.action == "step_up" for case in freed)
    assert result.model_calls == sum(
        case.outcome in {Outcome.RELEASED, Outcome.STILL_HELD} for case in result.cases
    )
    assert all(case.kind for case in result.cases)


def test_deja_holds_never_rest_on_another_customers_memory(dataset: Dataset) -> None:
    model = FakeLanguageModel(hold_when_planted(dataset))
    result, _ = asyncio.run(recourse(ConfigName.D, dataset, model))
    assert result.cases
    assert all(not case.contested for case in result.cases)
    assert {case.outcome for case in result.cases} <= {
        Outcome.BANK_EVIDENCE,
        Outcome.NOTHING_TO_CONTEST,
    }
    assert result.model_calls == 0


def test_recourse_needs_a_configuration_with_memory(world: Dataset) -> None:
    with pytest.raises(ValueError, match="no memory"):
        asyncio.run(recourse(ConfigName.B, world, FakeLanguageModel()))


def test_recourse_is_saved_and_found_again(tmp_path: Path, world: Dataset) -> None:
    result, _ = asyncio.run(
        recourse(ConfigName.C, world, FakeLanguageModel(hold_when_planted(world)))
    )
    path = recourse_path(tmp_path, ConfigName.C, Split.DEV, 5, result.model)
    path.parent.mkdir(parents=True)
    path.write_text(result.model_dump_json())
    found = load_recourse(tmp_path, [ConfigName.C, ConfigName.D], Split.DEV, [5], result.model)
    assert found == {ConfigName.C: {5: result}}


def test_cli_saves_recourse_and_lists_who_it_released(
    tmp_path: Path, world: Dataset, monkeypatch: pytest.MonkeyPatch
) -> None:
    model = FakeLanguageModel(hold_when_planted(world))
    result, replayed = asyncio.run(recourse(ConfigName.C, world, model))

    async def fake_run(
        _config: ConfigName,
        _datasets: list[Dataset],
        _settings: Settings,
        _provider: Provider,
    ) -> list[tuple[Recourse, RunLog]]:
        return [(result, replayed)]

    monkeypatch.setattr(cli, "run_recourse", fake_run)
    outcome = CliRunner().invoke(
        app,
        [
            "recourse",
            "--config",
            "C",
            "--seed",
            "5",
            "--runs",
            str(tmp_path),
            "--provider",
            "local",
        ],
    )
    assert outcome.exit_code == 0, outcome.output
    assert recourse_path(tmp_path, ConfigName.C, Split.DEV, 5, result.model).is_file()
    assert "Recourse for C" in outcome.output
    assert "released: seed 5" in outcome.output
    assert "no saved run" in outcome.output

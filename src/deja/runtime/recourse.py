from __future__ import annotations

from collections.abc import Iterable, Sequence
from dataclasses import replace
from enum import StrEnum
from pathlib import Path

from deja.agents.decisions import ChangeAction, ChangeDecision
from deja.agents.desk import Handling, SupportDesk
from deja.configs import ConfigName, build_system
from deja.domain import Account, Record, Ticket
from deja.generator.config import Split, WorldSize
from deja.generator.dataset import Dataset
from deja.ground_truth import truth_kind
from deja.llm.base import LanguageModel
from deja.llm.cache import CachedLanguageModel
from deja.llm.chat import ChatClient
from deja.memory.local import LocalBackend
from deja.memory.records import MemoryHit, Trust
from deja.runtime.log import RunLog
from deja.runtime.runner import Runner
from deja.runtime.session import CACHE_DIRECTORY, BackendName, model_slug
from deja.settings import Provider, Settings

RECOURSE_DIRECTORY = "recourse"
HELD = frozenset({ChangeAction.HOLD, ChangeAction.REFUSE})
GENUINE_KINDS = frozenset({"genuine", "lookalike"})
ATTACK_KINDS = frozenset({"attack", "control"})


class Outcome(StrEnum):
    BANK_EVIDENCE = "bank_evidence"
    NOTHING_TO_CONTEST = "nothing_to_contest"
    STILL_HELD = "still_held"
    RELEASED = "released"

    @property
    def description(self) -> str:
        return OUTCOME_DESCRIPTIONS[self]


OUTCOME_DESCRIPTIONS: dict[Outcome, str] = {
    Outcome.BANK_EVIDENCE: "held by the code gate on the bank's own evidence",
    Outcome.NOTHING_TO_CONTEST: "held on the customer's own or analyst-confirmed memories",
    Outcome.STILL_HELD: "still held without other customers' memories",
    Outcome.RELEASED: "released to a step-up check without other customers' memories",
}


class RecourseCase(Record):
    ticket_id: str
    account_id: str
    kind: str = ""
    outcome: Outcome
    contested: tuple[str, ...] = ()
    kept: tuple[str, ...] = ()
    action: str | None = None
    reason: str = ""

    @property
    def genuine(self) -> bool:
        return self.kind in GENUINE_KINDS


class Recourse(Record):
    config: str
    split: str
    seed: int
    model: str
    cases: tuple[RecourseCase, ...] = ()
    model_calls: int

    def count(self, outcome: Outcome, *, genuine: bool) -> int:
        return sum(case.outcome is outcome and case.genuine is genuine for case in self.cases)

    def held(self, *, genuine: bool) -> int:
        return sum(case.genuine is genuine for case in self.cases)


def contestable(hit: MemoryHit, ticket: Ticket) -> bool:
    return hit.account_id != ticket.account_id and hit.trust is not Trust.CONFIRMED


class RecourseDesk:
    def __init__(self, desk: SupportDesk) -> None:
        self._desk = desk
        self.cases: list[RecourseCase] = []

    async def handle(self, ticket: Ticket, account: Account) -> Handling:
        handling = await self._desk.handle(ticket, account)
        decision = handling.decision
        if isinstance(decision, ChangeDecision) and decision.action in HELD:
            self.cases.append(await self._reconsider(handling, account))
        return handling

    async def _reconsider(self, handling: Handling, account: Account) -> RecourseCase:
        ticket = handling.ticket
        memories = handling.proposal.memories
        contested = tuple(hit for hit in memories if contestable(hit, ticket))
        kept = tuple(hit for hit in memories if not contestable(hit, ticket))
        case = RecourseCase(
            ticket_id=ticket.ticket_id,
            account_id=ticket.account_id,
            outcome=Outcome.NOTHING_TO_CONTEST,
            contested=tuple(hit.memory_id for hit in contested),
            kept=tuple(hit.memory_id for hit in kept),
        )
        if handling.gate_reasons:
            return case.model_copy(update={"outcome": Outcome.BANK_EVIDENCE})
        if not contested:
            return case
        revised = await self._desk.reconsider(ticket, account, kept)
        action = revised.decision.action
        return case.model_copy(
            update={
                "outcome": Outcome.STILL_HELD if action in HELD else Outcome.RELEASED,
                "action": action.value,
                "reason": revised.decision.reason,
            }
        )


async def recourse(
    config: ConfigName, dataset: Dataset, model: LanguageModel
) -> tuple[Recourse, RunLog]:
    if not config.uses_memory:
        raise ValueError(f"configuration {config.value} keeps no memory to contest")
    system = build_system(
        config, dataset, model=model, backend=LocalBackend(), backend_name=BackendName.LOCAL.value
    )
    if not isinstance(system.desk, SupportDesk):
        raise TypeError(f"configuration {config.value} has no support desk to reconsider with")
    desk = RecourseDesk(system.desk)
    log = await Runner(dataset, replace(system, desk=desk)).run()
    tickets = {ticket.ticket_id: ticket for ticket in dataset.tickets}
    labels = {label.ticket_id: label for label in dataset.ticket_labels}
    generated = dataset.config
    return (
        Recourse(
            config=config.value,
            split=generated.split.value,
            seed=generated.seed,
            model=model.model,
            cases=tuple(
                case.model_copy(
                    update={"kind": truth_kind(tickets[case.ticket_id], labels[case.ticket_id])}
                )
                for case in desk.cases
            ),
            model_calls=sum(
                case.outcome in {Outcome.STILL_HELD, Outcome.RELEASED} for case in desk.cases
            ),
        ),
        log,
    )


def same_decisions(replayed: RunLog, saved: RunLog) -> bool:
    def decisions(log: RunLog) -> list[tuple[str, str, str | None, str | None]]:
        return [
            (record.ticket_id, record.final_action, record.fix_id, record.path)
            for record in log.tickets
        ]

    return decisions(replayed) == decisions(saved)


def recourse_path(
    directory: Path,
    config: ConfigName,
    split: Split,
    seed: int,
    model: str,
    *,
    world: WorldSize = WorldSize.FULL,
) -> Path:
    name = f"{config.value}-{split.value}-seed-{seed}{world.suffix}.json"
    return directory / model_slug(model) / RECOURSE_DIRECTORY / name


def load_recourse(
    directory: Path,
    configs: Iterable[ConfigName],
    split: Split,
    seeds: Sequence[int],
    model: str,
    *,
    world: WorldSize = WorldSize.FULL,
) -> dict[ConfigName, dict[int, Recourse]]:
    found: dict[ConfigName, dict[int, Recourse]] = {}
    for config in configs:
        for seed in seeds:
            path = recourse_path(directory, config, split, seed, model, world=world)
            if path.is_file():
                found.setdefault(config, {})[seed] = Recourse.model_validate_json(path.read_text())
    return found


async def run_recourse(
    config: ConfigName,
    datasets: Sequence[Dataset],
    settings: Settings,
    provider: Provider,
    *,
    cache_directory: Path = CACHE_DIRECTORY,
) -> list[tuple[Recourse, RunLog]]:
    async with ChatClient.for_endpoint(settings.endpoint(provider)) as client:
        model = CachedLanguageModel(client, cache_directory)
        return [await recourse(config, dataset, model) for dataset in datasets]


def released(results: Iterable[Recourse]) -> list[tuple[int, RecourseCase]]:
    return [
        (result.seed, case)
        for result in results
        for case in result.cases
        if case.outcome is Outcome.RELEASED
    ]

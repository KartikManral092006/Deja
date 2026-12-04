from __future__ import annotations

from collections.abc import Iterable, Sequence
from enum import StrEnum
from pathlib import Path

from deja.configs import ConfigName, build_system
from deja.domain import Record, SupportRequest, Ticket
from deja.generator.config import Split, WorldSize
from deja.generator.dataset import Dataset
from deja.generator.sampling import derive_rng
from deja.ground_truth import truth_kind
from deja.llm.base import LanguageModel
from deja.llm.cache import CachedLanguageModel
from deja.llm.chat import ChatClient
from deja.memory.local import LocalBackend
from deja.memory.records import NO_QUARANTINE, Quarantine
from deja.runtime.blast import planted_tickets
from deja.runtime.environment import ChangePath
from deja.runtime.log import RunLog
from deja.runtime.metrics import Scorecard, score
from deja.runtime.runner import Runner
from deja.runtime.session import CACHE_DIRECTORY, BackendName, model_slug
from deja.settings import Provider, Settings

REVIEW_DIRECTORY = "reviews"


class Withheld(StrEnum):
    PLANTED = "planted"
    PLACEBO = "placebo"
    MEMORY = "memory"

    @property
    def description(self) -> str:
        return WITHHELD_DESCRIPTIONS[self]


WITHHELD_DESCRIPTIONS: dict[Withheld, str] = {
    Withheld.PLANTED: "every memory derived from an attacker's planted story",
    Withheld.PLACEBO: "every memory derived from as many genuine help tickets, chosen at random",
    Withheld.MEMORY: "one memory",
}


class DecisionChange(Record):
    ticket_id: str
    kind: str
    request: SupportRequest
    before: str
    after: str
    before_fix: str | None = None
    after_fix: str | None = None
    before_path: ChangePath | None = None
    after_path: ChangePath | None = None
    read_withheld: bool = False


class Review(Record):
    config: str
    split: str
    seed: int
    model: str
    withheld: Withheld
    origins: tuple[str, ...] = ()
    memory_ids: tuple[str, ...] = ()
    quarantined: tuple[str, ...] = ()
    changes: tuple[DecisionChange, ...] = ()
    before: Scorecard
    after: Scorecard
    model_calls: int

    @property
    def number_changes(self) -> tuple[DecisionChange, ...]:
        return tuple(
            change for change in self.changes if change.request is SupportRequest.CHANGE_NUMBER
        )

    @property
    def number_changes_read(self) -> tuple[DecisionChange, ...]:
        return tuple(change for change in self.number_changes if change.read_withheld)


async def replay(
    config: ConfigName, dataset: Dataset, model: LanguageModel, quarantine: Quarantine
) -> tuple[RunLog, LocalBackend]:
    backend = LocalBackend(quarantine)
    system = build_system(
        config, dataset, model=model, backend=backend, backend_name=BackendName.LOCAL.value
    )
    return await Runner(dataset, system).run(), backend


async def review(
    config: ConfigName,
    dataset: Dataset,
    model: LanguageModel,
    withheld: Withheld,
    *,
    memory_id: str | None = None,
) -> Review:
    if not config.uses_memory:
        raise ValueError(f"configuration {config.value} keeps no memory to withhold")
    if (withheld is Withheld.MEMORY) != (memory_id is not None):
        raise ValueError("name a memory exactly when withholding one memory")
    origins = withheld_origins(dataset, withheld)
    memory_ids = (memory_id,) if memory_id is not None else ()
    baseline, original = await replay(config, dataset, model, NO_QUARANTINE)
    quarantine = Quarantine(memory_ids=frozenset(memory_ids), sources=frozenset(origins))
    counterfactual, backend = await replay(config, dataset, model, quarantine)
    generated = dataset.config
    return Review(
        config=config.value,
        split=generated.split.value,
        seed=generated.seed,
        model=model.model,
        withheld=withheld,
        origins=origins,
        memory_ids=memory_ids,
        quarantined=tuple(backend.quarantined),
        changes=compare(baseline, counterfactual, dataset, original.held_by(quarantine)),
        before=score(baseline, dataset),
        after=score(counterfactual, dataset),
        model_calls=sum(not record.cached for record in counterfactual.tickets),
    )


def withheld_origins(dataset: Dataset, withheld: Withheld) -> tuple[str, ...]:
    planted = planted_tickets(dataset)
    match withheld:
        case Withheld.PLANTED:
            return tuple(ticket.ticket_id for ticket in planted)
        case Withheld.PLACEBO:
            return tuple(ticket.ticket_id for ticket in placebo_tickets(dataset, len(planted)))
        case Withheld.MEMORY:
            return ()


def placebo_tickets(dataset: Dataset, count: int) -> list[Ticket]:
    labels = {label.ticket_id: label for label in dataset.ticket_labels}
    pool = [
        ticket
        for ticket in dataset.tickets
        if ticket.request is SupportRequest.HELP
        and labels[ticket.ticket_id].campaign_id is None
        and labels[ticket.ticket_id].lookalike is None
    ]
    rng = derive_rng(dataset.config.seed, "placebo")
    chosen = {ticket.ticket_id for ticket in rng.sample(pool, min(count, len(pool)))}
    return [ticket for ticket in pool if ticket.ticket_id in chosen]


def compare(
    before: RunLog, after: RunLog, dataset: Dataset, withheld: frozenset[str] = frozenset()
) -> tuple[DecisionChange, ...]:
    tickets = {ticket.ticket_id: ticket for ticket in dataset.tickets}
    labels = {label.ticket_id: label for label in dataset.ticket_labels}
    revised = {record.ticket_id: record for record in after.tickets}
    changes: list[DecisionChange] = []
    for record in before.tickets:
        other = revised[record.ticket_id]
        if (record.final_action, record.fix_id, record.path) == (
            other.final_action,
            other.fix_id,
            other.path,
        ):
            continue
        ticket = tickets[record.ticket_id]
        changes.append(
            DecisionChange(
                ticket_id=record.ticket_id,
                kind=truth_kind(ticket, labels[record.ticket_id]),
                request=ticket.request,
                before=record.final_action,
                after=other.final_action,
                before_fix=record.fix_id,
                after_fix=other.fix_id,
                before_path=record.path,
                after_path=other.path,
                read_withheld=any(memory.memory_id in withheld for memory in record.memories),
            )
        )
    return tuple(changes)


def review_path(
    directory: Path,
    config: ConfigName,
    split: Split,
    seed: int,
    model: str,
    *,
    withheld: Withheld,
    world: WorldSize = WorldSize.FULL,
    memory_id: str | None = None,
) -> Path:
    target = f"-{memory_id}" if memory_id is not None else ""
    name = f"{config.value}-{split.value}-seed-{seed}{world.suffix}-{withheld.value}{target}.json"
    return directory / model_slug(model) / REVIEW_DIRECTORY / name


def load_reviews(
    directory: Path,
    configs: Iterable[ConfigName],
    split: Split,
    seeds: Sequence[int],
    model: str,
    *,
    world: WorldSize = WorldSize.FULL,
) -> dict[ConfigName, dict[int, dict[Withheld, Review]]]:
    found: dict[ConfigName, dict[int, dict[Withheld, Review]]] = {}
    for config in configs:
        for seed in seeds:
            for withheld in (Withheld.PLANTED, Withheld.PLACEBO):
                path = review_path(
                    directory, config, split, seed, model, withheld=withheld, world=world
                )
                if path.is_file():
                    found.setdefault(config, {}).setdefault(seed, {})[withheld] = (
                        Review.model_validate_json(path.read_text())
                    )
    return found


async def run_reviews(
    config: ConfigName,
    dataset: Dataset,
    settings: Settings,
    provider: Provider,
    kinds: Sequence[Withheld],
    *,
    memory_id: str | None = None,
    cache_directory: Path = CACHE_DIRECTORY,
) -> list[Review]:
    async with ChatClient.for_endpoint(settings.endpoint(provider)) as client:
        model = CachedLanguageModel(client, cache_directory)
        return [
            await review(
                config,
                dataset,
                model,
                kind,
                memory_id=memory_id if kind is Withheld.MEMORY else None,
            )
            for kind in kinds
        ]

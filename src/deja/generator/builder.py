from __future__ import annotations

import random
from collections.abc import Iterable
from itertools import chain

from deja.domain import Event, Label, Story, Ticket, TicketLabel
from deja.generator.baseline import BaselineSimulator
from deja.generator.campaigns import CampaignResult, CampaignRunner
from deja.generator.config import GeneratorConfig
from deja.generator.dataset import Dataset
from deja.generator.drafts import DraftEvent, DraftTicket
from deja.generator.helpdesk import HelpDeskSimulator
from deja.generator.lookalikes import LookalikeStager
from deja.generator.population import AccountPool, build_population
from deja.generator.sampling import derive_rng
from deja.generator.world import World

EVENT_ID_DIGITS = 6
TICKET_ID_DIGITS = 4


def generate_dataset(config: GeneratorConfig) -> Dataset:
    seed = config.seed
    world = World.create(config)
    accounts = build_population(config, world.network, world.ids, derive_rng(seed, "population"))
    pool = AccountPool(accounts, derive_rng(seed, "selection"))

    runner = CampaignRunner(world, derive_rng(seed, "campaigns"))
    campaigns = _run_campaigns(config, runner, pool, derive_rng(seed, "campaign_plans"))
    lookalikes = LookalikeStager(world, derive_rng(seed, "lookalikes")).stage(pool, campaigns)
    baseline = BaselineSimulator(world, derive_rng(seed, "baseline")).simulate(
        accounts, config.sessions_per_account
    )
    help_desk = HelpDeskSimulator(world, derive_rng(seed, "help_desk"))
    help_tickets = help_desk.tickets(accounts, config.help_ticket_count)
    number_changes = help_desk.number_changes(pool.remaining(), config.genuine_change_count)

    events, labels = assemble_events(
        chain(baseline, *(campaign.events for campaign in campaigns), lookalikes.events)
    )
    tickets, ticket_labels = assemble_tickets(
        chain(
            help_tickets,
            number_changes,
            *(campaign.tickets for campaign in campaigns),
            lookalikes.tickets,
        )
    )
    return Dataset(
        config=config,
        accounts=accounts,
        events=events,
        labels=labels,
        tickets=tickets,
        ticket_labels=ticket_labels,
    )


def assemble_events(drafts: Iterable[DraftEvent]) -> tuple[tuple[Event, ...], tuple[Label, ...]]:
    ordered = sorted(drafts, key=lambda draft: (draft.occurred_at, draft.account_id))
    event_ids = sequential_ids("evt", len(ordered), EVENT_ID_DIGITS)
    pairs = list(zip(ordered, event_ids, strict=True))
    events = tuple(draft.to_event(event_id) for draft, event_id in pairs)
    labels = tuple(draft.to_label(event_id) for draft, event_id in pairs)
    return events, labels


def assemble_tickets(
    drafts: Iterable[DraftTicket],
) -> tuple[tuple[Ticket, ...], tuple[TicketLabel, ...]]:
    ordered = sorted(drafts, key=lambda draft: (draft.opened_at, draft.account_id))
    ticket_ids = dict(
        zip(ordered, sequential_ids("tkt", len(ordered), TICKET_ID_DIGITS), strict=True)
    )
    tickets = tuple(draft.to_ticket(ticket_ids[draft]) for draft in ordered)
    labels = tuple(
        draft.to_label(ticket_ids[draft], None if draft.prior is None else ticket_ids[draft.prior])
        for draft in ordered
    )
    return tickets, labels


def sequential_ids(prefix: str, count: int, min_digits: int) -> list[str]:
    digits = max(min_digits, len(str(count)))
    return [f"{prefix}_{number:0{digits}d}" for number in range(1, count + 1)]


def _run_campaigns(
    config: GeneratorConfig,
    runner: CampaignRunner,
    pool: AccountPool,
    rng: random.Random,
) -> list[CampaignResult]:
    stories = list(Story)
    rng.shuffle(stories)
    campaigns = [
        runner.campaign(
            f"cmp_{number:02d}",
            pool.draw(rng.randint(config.min_victims, config.max_victims)),
            stories[(number - 1) % len(stories)],
            uses_carrier_network=number % 2 == 1,
        )
        for number in range(1, config.campaign_count + 1)
    ]
    controls = [
        runner.control(
            f"ctl_{number:02d}",
            pool.draw(rng.randint(config.min_victims, config.max_victims)),
        )
        for number in range(1, config.control_campaign_count + 1)
    ]
    return [*campaigns, *controls]

from __future__ import annotations

from collections.abc import Iterable
from itertools import chain

from deja.domain import Event, Label
from deja.generator.baseline import BaselineSimulator
from deja.generator.campaigns import CampaignResult, CampaignRunner
from deja.generator.config import GeneratorConfig
from deja.generator.dataset import Dataset
from deja.generator.drafts import DraftEvent
from deja.generator.identifiers import IdentifierFactory
from deja.generator.lookalikes import LookalikeStager
from deja.generator.network import NetworkMap
from deja.generator.population import AccountPool, build_population
from deja.generator.sampling import derive_rng
from deja.generator.timeline import Timeline

EVENT_ID_DIGITS = 6


def generate_dataset(config: GeneratorConfig) -> Dataset:
    ids = IdentifierFactory(derive_rng(config.seed, "identifiers"))
    network = NetworkMap(ids)
    timeline = Timeline(config.start, config.end)
    accounts = build_population(config, network, ids, derive_rng(config.seed, "population"))
    pool = AccountPool(accounts, derive_rng(config.seed, "selection"))

    campaigns = _run_campaigns(config, timeline, network, ids, pool)
    stager = LookalikeStager(timeline, network, ids, derive_rng(config.seed, "lookalikes"))
    lookalikes = stager.stage(config, pool, campaigns)
    simulator = BaselineSimulator(timeline, network, ids, derive_rng(config.seed, "baseline"))
    baseline = simulator.simulate(accounts, config.sessions_per_account)

    attacks = chain.from_iterable(campaign.events for campaign in campaigns)
    events, labels = assemble([*baseline, *attacks, *lookalikes])
    return Dataset(config=config, accounts=accounts, events=events, labels=labels)


def assemble(drafts: Iterable[DraftEvent]) -> tuple[tuple[Event, ...], tuple[Label, ...]]:
    ordered = sorted(drafts, key=lambda draft: (draft.occurred_at, draft.account_id))
    digits = max(EVENT_ID_DIGITS, len(str(len(ordered))))
    event_ids = [f"evt_{number:0{digits}d}" for number in range(1, len(ordered) + 1)]
    pairs = list(zip(ordered, event_ids, strict=True))
    events = tuple(draft.to_event(event_id) for draft, event_id in pairs)
    labels = tuple(draft.to_label(event_id) for draft, event_id in pairs)
    return events, labels


def _run_campaigns(
    config: GeneratorConfig,
    timeline: Timeline,
    network: NetworkMap,
    ids: IdentifierFactory,
    pool: AccountPool,
) -> list[CampaignResult]:
    rng = derive_rng(config.seed, "campaigns")
    runner = CampaignRunner(timeline, network, ids, rng, config.infrastructure_reuse)
    campaigns = [
        runner.campaign(
            f"cmp_{number:02d}",
            pool.draw(rng.randint(config.min_victims, config.max_victims)),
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

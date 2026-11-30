from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from datetime import datetime

from deja.domain import EventType, LookalikeKind, Scenario
from deja.generator.dataset import Dataset
from deja.ground_truth import linked_victims, victims_by_campaign


@dataclass(frozen=True, slots=True)
class CampaignSummary:
    campaign_id: str
    scenario: Scenario
    victims: int
    linked_victims: int
    first_attack: datetime
    last_attack: datetime


@dataclass(frozen=True, slots=True)
class DatasetSummary:
    seed: int
    accounts: int
    events: int
    fraud_events: int
    by_scenario: dict[Scenario, int]
    by_event_type: dict[EventType, int]
    lookalike_accounts: dict[LookalikeKind, int]
    campaigns: tuple[CampaignSummary, ...]


def summarize(dataset: Dataset) -> DatasetSummary:
    lookalike_accounts: dict[LookalikeKind, set[str]] = {kind: set() for kind in LookalikeKind}
    for event, label in zip(dataset.events, dataset.labels, strict=True):
        if label.lookalike is not None:
            lookalike_accounts[label.lookalike].add(event.account_id)

    campaigns = tuple(
        CampaignSummary(
            campaign_id=campaign_id,
            scenario=victims[0].scenario,
            victims=len(victims),
            linked_victims=linked_victims(victims),
            first_attack=victims[0].attacked_at,
            last_attack=victims[-1].attacked_at,
        )
        for campaign_id, victims in victims_by_campaign(dataset).items()
    )
    by_scenario = Counter(label.scenario for label in dataset.labels)
    by_event_type = Counter(event.event_type for event in dataset.events)
    return DatasetSummary(
        seed=dataset.config.seed,
        accounts=len(dataset.accounts),
        events=len(dataset.events),
        fraud_events=sum(label.is_fraud for label in dataset.labels),
        by_scenario={scenario: by_scenario[scenario] for scenario in Scenario},
        by_event_type={event_type: by_event_type[event_type] for event_type in EventType},
        lookalike_accounts={kind: len(accounts) for kind, accounts in lookalike_accounts.items()},
        campaigns=campaigns,
    )

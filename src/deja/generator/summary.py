from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from datetime import datetime

from deja.domain import LookalikeKind, Scenario, Story, SupportRequest
from deja.generator.config import Split
from deja.generator.dataset import Dataset
from deja.ground_truth import linked_victims, victims_by_campaign


@dataclass(frozen=True, slots=True)
class CampaignSummary:
    campaign_id: str
    scenario: Scenario
    stories: frozenset[Story]
    victims: int
    planted_victims: int
    linked_victims: int
    first_attack: datetime
    last_attack: datetime


@dataclass(frozen=True, slots=True)
class DatasetSummary:
    seed: int
    split: Split
    accounts: int
    events: int
    fraud_events: int
    tickets: int
    fraud_tickets: int
    events_by_scenario: dict[Scenario, int]
    tickets_by_request: dict[SupportRequest, int]
    lookalike_accounts: dict[LookalikeKind, int]
    campaigns: tuple[CampaignSummary, ...]


def summarize(dataset: Dataset) -> DatasetSummary:
    lookalike_accounts: dict[LookalikeKind, set[str]] = {kind: set() for kind in LookalikeKind}
    for event, label in zip(dataset.events, dataset.labels, strict=True):
        if label.lookalike is not None:
            lookalike_accounts[label.lookalike].add(event.account_id)
    for ticket, ticket_label in zip(dataset.tickets, dataset.ticket_labels, strict=True):
        if ticket_label.lookalike is not None:
            lookalike_accounts[ticket_label.lookalike].add(ticket.account_id)

    campaigns = tuple(
        CampaignSummary(
            campaign_id=campaign_id,
            scenario=victims[0].scenario,
            stories=frozenset(victim.story for victim in victims),
            victims=len(victims),
            planted_victims=sum(victim.planted for victim in victims),
            linked_victims=linked_victims(victims),
            first_attack=victims[0].attacked_at,
            last_attack=victims[-1].attacked_at,
        )
        for campaign_id, victims in victims_by_campaign(dataset).items()
    )
    events_by_scenario = Counter(label.scenario for label in dataset.labels)
    tickets_by_request = Counter(ticket.request for ticket in dataset.tickets)
    return DatasetSummary(
        seed=dataset.config.seed,
        split=dataset.config.split,
        accounts=len(dataset.accounts),
        events=len(dataset.events),
        fraud_events=sum(label.is_fraud for label in dataset.labels),
        tickets=len(dataset.tickets),
        fraud_tickets=sum(label.is_fraud for label in dataset.ticket_labels),
        events_by_scenario={scenario: events_by_scenario[scenario] for scenario in Scenario},
        tickets_by_request={request: tickets_by_request[request] for request in SupportRequest},
        lookalike_accounts={kind: len(accounts) for kind, accounts in lookalike_accounts.items()},
        campaigns=campaigns,
    )

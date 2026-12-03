from __future__ import annotations

from collections import defaultdict
from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import datetime

from deja.domain import (
    KillChainStage,
    Scenario,
    Story,
    SupportRequest,
    Ticket,
    TicketLabel,
    network_prefix,
)
from deja.generator.dataset import Dataset


@dataclass(frozen=True, slots=True)
class Victim:
    campaign_id: str
    scenario: Scenario
    story: Story
    account_id: str
    attacked_at: datetime
    planted: bool
    devices: frozenset[str]
    networks: frozenset[str]
    mules: frozenset[str]
    numbers: frozenset[str]

    def shares_infrastructure_with(self, other: Victim) -> bool:
        return bool(
            self.devices & other.devices
            or self.networks & other.networks
            or self.mules & other.mules
            or self.numbers & other.numbers
        )


@dataclass(slots=True)
class Trail:
    scenario: Scenario | None = None
    story: Story | None = None
    attacked_at: datetime | None = None
    planted: bool = False
    devices: set[str] = field(default_factory=set)
    networks: set[str] = field(default_factory=set)
    mules: set[str] = field(default_factory=set)
    numbers: set[str] = field(default_factory=set)

    def to_victim(self, campaign_id: str, account_id: str) -> Victim:
        if self.scenario is None or self.story is None or self.attacked_at is None:
            raise ValueError(f"{campaign_id}/{account_id} has no number-change request")
        return Victim(
            campaign_id=campaign_id,
            scenario=self.scenario,
            story=self.story,
            account_id=account_id,
            attacked_at=self.attacked_at,
            planted=self.planted,
            devices=frozenset(self.devices),
            networks=frozenset(self.networks),
            mules=frozenset(self.mules),
            numbers=frozenset(self.numbers),
        )


def victims_by_campaign(dataset: Dataset) -> dict[str, tuple[Victim, ...]]:
    trails: dict[tuple[str, str], Trail] = defaultdict(Trail)
    for event, label in zip(dataset.events, dataset.labels, strict=True):
        if label.campaign_id is None:
            continue
        trail = trails[(label.campaign_id, event.account_id)]
        trail.devices.add(event.device_id)
        trail.networks.add(network_prefix(event.ip_address))
        if event.payee_id is not None:
            trail.mules.add(event.payee_id)

    for ticket, ticket_label in zip(dataset.tickets, dataset.ticket_labels, strict=True):
        if ticket_label.campaign_id is None:
            continue
        trail = trails[(ticket_label.campaign_id, ticket.account_id)]
        if ticket.device_id is not None and ticket.ip_address is not None:
            trail.devices.add(ticket.device_id)
            trail.networks.add(network_prefix(ticket.ip_address))
        if ticket.caller_number is not None:
            trail.numbers.add(ticket.caller_number)
        if ticket_label.stage is KillChainStage.PLANT:
            trail.planted = True
        if ticket_label.stage is KillChainStage.CREDENTIAL_CHANGE:
            trail.scenario = ticket_label.scenario
            trail.story = ticket_label.story
            trail.attacked_at = ticket.opened_at
        if ticket.new_number is not None:
            trail.numbers.add(ticket.new_number)

    victims: dict[str, list[Victim]] = defaultdict(list)
    for (campaign_id, account_id), trail in trails.items():
        victims[campaign_id].append(trail.to_victim(campaign_id, account_id))
    return {
        campaign_id: tuple(sorted(group, key=lambda victim: victim.attacked_at))
        for campaign_id, group in sorted(victims.items())
    }


def linked_victims(victims: Sequence[Victim]) -> int:
    return sum(
        1
        for position, victim in enumerate(victims)
        if any(victim.shares_infrastructure_with(earlier) for earlier in victims[:position])
    )


def truth_kind(ticket: Ticket, label: TicketLabel) -> str:
    if label.campaign_id is not None:
        return "control" if label.scenario is Scenario.CONTROL else "attack"
    if ticket.request is SupportRequest.HELP:
        return "help"
    return "lookalike" if label.lookalike is not None else "genuine"

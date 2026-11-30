from __future__ import annotations

from collections import defaultdict
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime

from deja.domain import Event, Label, Scenario, network_prefix
from deja.generator.dataset import Dataset


@dataclass(frozen=True, slots=True)
class Victim:
    campaign_id: str
    scenario: Scenario
    account_id: str
    attacked_at: datetime
    devices: frozenset[str]
    networks: frozenset[str]
    mules: frozenset[str]

    def shares_infrastructure_with(self, other: Victim) -> bool:
        return bool(
            self.devices & other.devices
            or self.networks & other.networks
            or self.mules & other.mules
        )


def victims_by_campaign(dataset: Dataset) -> dict[str, tuple[Victim, ...]]:
    attacks: dict[tuple[str, str], list[tuple[Event, Label]]] = defaultdict(list)
    for event, label in zip(dataset.events, dataset.labels, strict=True):
        if label.campaign_id is not None:
            attacks[(label.campaign_id, event.account_id)].append((event, label))

    victims: dict[str, list[Victim]] = defaultdict(list)
    for (campaign_id, account_id), pairs in attacks.items():
        events = [event for event, _ in pairs]
        victims[campaign_id].append(
            Victim(
                campaign_id=campaign_id,
                scenario=pairs[0][1].scenario,
                account_id=account_id,
                attacked_at=min(event.occurred_at for event in events),
                devices=frozenset(event.device_id for event in events),
                networks=frozenset(network_prefix(event.ip_address) for event in events),
                mules=frozenset(event.payee_id for event in events if event.payee_id is not None),
            )
        )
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

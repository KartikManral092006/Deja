from __future__ import annotations

import random
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime, timedelta
from enum import StrEnum

from deja.domain import CREDENTIAL_CHANGES, Account, EventType, KillChainStage, Scenario
from deja.generator.drafts import DraftEvent, Footprint, Session, Truth
from deja.generator.identifiers import IdentifierFactory
from deja.generator.network import CITIES, Network, NetworkKind, NetworkMap
from deja.generator.sampling import minutes, rounded
from deja.generator.timeline import Timeline

FARM_DEVICES = 3
MULE_ACCOUNTS = 2
START_FRACTION = (0.02, 0.30)
SPAN_FRACTION = (0.40, 0.65)
CASH_OUT_SHARE = (0.60, 0.95)
END_MARGIN = timedelta(hours=2)


class Asset(StrEnum):
    DEVICE = "device"
    NETWORK = "network"
    MULE = "mule"


@dataclass(frozen=True, slots=True)
class Infrastructure:
    network: Network
    devices: tuple[str, ...]
    mules: tuple[str, ...]
    takeover: EventType


@dataclass(frozen=True, slots=True)
class AttackKit:
    footprint: Footprint
    mule: str
    takeover: EventType


@dataclass(frozen=True, slots=True)
class CampaignResult:
    campaign_id: str
    scenario: Scenario
    infrastructure: Infrastructure | None
    first_seen_at: datetime
    events: tuple[DraftEvent, ...]

    @property
    def carrier_network(self) -> Network | None:
        if self.infrastructure is None:
            return None
        if self.infrastructure.network.kind is not NetworkKind.CARRIER:
            return None
        return self.infrastructure.network


class CampaignRunner:
    def __init__(
        self,
        timeline: Timeline,
        network: NetworkMap,
        ids: IdentifierFactory,
        rng: random.Random,
        infrastructure_reuse: float,
    ) -> None:
        self._timeline = timeline
        self._network = network
        self._ids = ids
        self._rng = rng
        self._reuse = infrastructure_reuse

    def campaign(
        self,
        campaign_id: str,
        victims: Sequence[Account],
        *,
        uses_carrier_network: bool,
    ) -> CampaignResult:
        infrastructure = self._provision(uses_carrier_network=uses_carrier_network)
        schedule = self._schedule(len(victims))
        events: list[DraftEvent] = []
        for position, (victim, moment) in enumerate(zip(victims, schedule, strict=True)):
            kit = self._reuse_kit(infrastructure, first_victim=position == 0)
            events.extend(self._take_over(campaign_id, Scenario.CAMPAIGN, victim, moment, kit))
        return CampaignResult(
            campaign_id, Scenario.CAMPAIGN, infrastructure, schedule[0], tuple(events)
        )

    def control(self, campaign_id: str, victims: Sequence[Account]) -> CampaignResult:
        schedule = self._schedule(len(victims))
        events: list[DraftEvent] = []
        for victim, moment in zip(victims, schedule, strict=True):
            kit = self._fresh_kit()
            events.extend(self._take_over(campaign_id, Scenario.CONTROL, victim, moment, kit))
        return CampaignResult(campaign_id, Scenario.CONTROL, None, schedule[0], tuple(events))

    def _provision(self, *, uses_carrier_network: bool) -> Infrastructure:
        if uses_carrier_network:
            network = self._network.claim_carrier(self._rng)
        else:
            network = self._network.new_hosting(self._rng.choice(CITIES))
        return Infrastructure(
            network=network,
            devices=tuple(self._ids.device() for _ in range(FARM_DEVICES)),
            mules=tuple(self._ids.payee() for _ in range(MULE_ACCOUNTS)),
            takeover=self._rng.choice(CREDENTIAL_CHANGES),
        )

    def _schedule(self, victim_count: int) -> list[datetime]:
        first = self._timeline.at_fraction(self._rng.uniform(*START_FRACTION))
        span = self._timeline.duration * self._rng.uniform(*SPAN_FRACTION)
        last = min(first + span, self._timeline.end - END_MARGIN)
        later = sorted(
            self._timeline.uniform(self._rng, earliest=first, latest=last)
            for _ in range(victim_count - 1)
        )
        return [first, *later]

    def _reused_assets(self, *, first_victim: bool) -> frozenset[Asset]:
        if first_victim:
            return frozenset(Asset)
        reused = {asset for asset in Asset if self._rng.random() < self._reuse}
        return frozenset(reused or {self._rng.choice(tuple(Asset))})

    def _reuse_kit(self, infrastructure: Infrastructure, *, first_victim: bool) -> AttackKit:
        reused = self._reused_assets(first_victim=first_victim)
        network = (
            infrastructure.network
            if Asset.NETWORK in reused
            else self._network.new_hosting(self._rng.choice(CITIES))
        )
        device = (
            self._rng.choice(infrastructure.devices)
            if Asset.DEVICE in reused
            else self._ids.device()
        )
        mule = self._rng.choice(infrastructure.mules) if Asset.MULE in reused else self._ids.payee()
        keeps_playbook = first_victim or self._rng.random() < self._reuse
        takeover = (
            infrastructure.takeover if keeps_playbook else self._rng.choice(CREDENTIAL_CHANGES)
        )
        footprint = Footprint(device, network.address(self._rng), network.city)
        return AttackKit(footprint, mule, takeover)

    def _fresh_kit(self) -> AttackKit:
        network = self._network.new_hosting(self._rng.choice(CITIES))
        footprint = Footprint(self._ids.device(), network.address(self._rng), network.city)
        return AttackKit(footprint, self._ids.payee(), self._rng.choice(CREDENTIAL_CHANGES))

    def _take_over(
        self,
        campaign_id: str,
        scenario: Scenario,
        victim: Account,
        moment: datetime,
        kit: AttackKit,
    ) -> list[DraftEvent]:
        def truth(stage: KillChainStage) -> Truth:
            return Truth(scenario, campaign_id=campaign_id, stage=stage)

        cash_out = rounded(victim.balance_inr * self._rng.uniform(*CASH_OUT_SHARE), step=100)
        session = Session(victim.account_id, kit.footprint, moment)
        session.record(EventType.LOGIN, truth(KillChainStage.INITIAL_ACCESS))
        session.record(
            kit.takeover,
            truth(KillChainStage.CREDENTIAL_CHANGE),
            after=minutes(self._rng, 2, 20),
        )
        session.record(
            EventType.PAYEE_ADDED,
            truth(KillChainStage.PAYEE_SETUP),
            after=minutes(self._rng, 1, 10),
            payee_id=kit.mule,
        )
        session.record(
            EventType.TRANSFER,
            truth(KillChainStage.CASH_OUT),
            after=minutes(self._rng, 1, 6),
            payee_id=kit.mule,
            amount_inr=min(cash_out, victim.balance_inr),
        )
        return session.events

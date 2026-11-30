from __future__ import annotations

import random
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import datetime, timedelta
from enum import StrEnum

from deja.domain import (
    Account,
    EventType,
    KillChainStage,
    Scenario,
    Story,
    SupportChannel,
    SupportRequest,
)
from deja.generator.drafts import (
    Contact,
    DraftEvent,
    DraftTicket,
    Footprint,
    Session,
    TicketTruth,
    Truth,
)
from deja.generator.network import CITIES, Network, NetworkKind
from deja.generator.sampling import minutes, rounded
from deja.generator.scripts import Playbook, PriorContact
from deja.generator.world import World
from deja.support.catalogue import FIXES

FARM_DEVICES = 3
MULE_ACCOUNTS = 2
ATTACKER_SIMS = 2
CALLER_NUMBERS = 2
START_FRACTION = (0.20, 0.35)
SPAN_FRACTION = (0.40, 0.60)
LEAD_TIME = timedelta(days=7)
END_MARGIN = timedelta(hours=4)
PLANT_LEAD_DAYS = (1.0, 4.0)
PROBE_LEAD_HOURS = (2.0, 48.0)
PROBE_ATTEMPTS = (1, 3)
CALLS_FROM_REQUESTED_SIM_SHARE = 0.6
ACCESS_DELAY_MINUTES = (10, 90)
TEST_TRANSFER_INR = 1
CASH_OUT_SHARE = (0.60, 0.95)


class Asset(StrEnum):
    DEVICE = "device"
    NETWORK = "network"
    MULE = "mule"
    SIM = "sim"
    CALLER = "caller"


@dataclass(frozen=True, slots=True)
class Infrastructure:
    network: Network
    devices: tuple[str, ...]
    mules: tuple[str, ...]
    sims: tuple[str, ...]
    callers: tuple[str, ...]
    channel: SupportChannel
    playbook: Playbook


@dataclass(frozen=True, slots=True)
class AttackKit:
    footprint: Footprint
    mule: str
    sim: str
    caller: str
    channel: SupportChannel
    playbook: Playbook


@dataclass(frozen=True, slots=True)
class CampaignResult:
    campaign_id: str
    scenario: Scenario
    infrastructure: Infrastructure | None
    first_seen_at: datetime
    events: tuple[DraftEvent, ...]
    tickets: tuple[DraftTicket, ...]

    @property
    def carrier_network(self) -> Network | None:
        if self.infrastructure is None:
            return None
        if self.infrastructure.network.kind is not NetworkKind.CARRIER:
            return None
        return self.infrastructure.network


@dataclass(frozen=True, slots=True)
class Attack:
    campaign_id: str
    scenario: Scenario
    victim: Account
    change_at: datetime
    kit: AttackKit

    def truth(self, stage: KillChainStage) -> Truth:
        return Truth(self.scenario, campaign_id=self.campaign_id, stage=stage)

    def ticket_truth(
        self,
        stage: KillChainStage,
        *,
        fix_id: str | None = None,
        step_up_passes: bool | None = None,
    ) -> TicketTruth:
        return TicketTruth(
            self.scenario,
            campaign_id=self.campaign_id,
            stage=stage,
            story=self.kit.playbook.story,
            fix_id=fix_id,
            step_up_passes=step_up_passes,
        )


class CampaignRunner:
    def __init__(self, world: World, rng: random.Random) -> None:
        self._config = world.config
        self._timeline = world.timeline
        self._network = world.network
        self._ids = world.ids
        self._writer = world.writer
        self._rng = rng

    def campaign(
        self,
        campaign_id: str,
        victims: Sequence[Account],
        story: Story,
        *,
        uses_carrier_network: bool,
    ) -> CampaignResult:
        infrastructure = self._provision(story, uses_carrier_network=uses_carrier_network)
        schedule = self._schedule(len(victims))
        return self._run(
            campaign_id,
            Scenario.CAMPAIGN,
            infrastructure,
            victims=victims,
            schedule=schedule,
            kit_for=lambda position: self._reuse_kit(infrastructure, first_victim=position == 0),
        )

    def control(self, campaign_id: str, victims: Sequence[Account]) -> CampaignResult:
        schedule = self._schedule(len(victims))
        return self._run(
            campaign_id,
            Scenario.CONTROL,
            None,
            victims=victims,
            schedule=schedule,
            kit_for=lambda _: self._fresh_kit(),
        )

    def _run(
        self,
        campaign_id: str,
        scenario: Scenario,
        infrastructure: Infrastructure | None,
        *,
        victims: Sequence[Account],
        schedule: Sequence[datetime],
        kit_for: Callable[[int], AttackKit],
    ) -> CampaignResult:
        events: list[DraftEvent] = []
        tickets: list[DraftTicket] = []
        for position, (victim, change_at) in enumerate(zip(victims, schedule, strict=True)):
            attack = Attack(campaign_id, scenario, victim, change_at, kit_for(position))
            plant = self._plant(attack)
            first_contact = change_at if plant is None else plant.opened_at
            events.extend(self._probe(attack, before=first_contact))
            if plant is not None:
                tickets.append(plant)
            tickets.append(self._change_request(attack, plant))
            events.extend(self._cash_out(attack))
        return CampaignResult(
            campaign_id, scenario, infrastructure, schedule[0], tuple(events), tuple(tickets)
        )

    def _provision(self, story: Story, *, uses_carrier_network: bool) -> Infrastructure:
        rng = self._rng
        playbook = self._writer.playbook(story)
        if uses_carrier_network:
            network = self._network.claim_carrier(rng)
        else:
            network = self._network.new_hosting(rng.choice(CITIES))
        return Infrastructure(
            network=network,
            devices=tuple(self._ids.device() for _ in range(FARM_DEVICES)),
            mules=tuple(self._ids.payee() for _ in range(MULE_ACCOUNTS)),
            sims=tuple(self._ids.phone_number(playbook.dialing_plan) for _ in range(ATTACKER_SIMS)),
            callers=tuple(self._ids.phone_number() for _ in range(CALLER_NUMBERS)),
            channel=rng.choice(tuple(SupportChannel)),
            playbook=playbook,
        )

    def _schedule(self, victim_count: int) -> list[datetime]:
        timeline = self._timeline
        first = max(
            timeline.at_fraction(self._rng.uniform(*START_FRACTION)),
            timeline.start + LEAD_TIME,
        )
        span = timeline.duration * self._rng.uniform(*SPAN_FRACTION)
        last = min(first + span, timeline.end - END_MARGIN)
        later = sorted(
            timeline.uniform(self._rng, earliest=first, latest=last)
            for _ in range(victim_count - 1)
        )
        return [first, *later]

    def _reused_assets(self, *, first_victim: bool) -> frozenset[Asset]:
        if first_victim:
            return frozenset(Asset)
        reuse = self._config.infrastructure_reuse
        reused = {asset for asset in Asset if self._rng.random() < reuse}
        return frozenset(reused or {self._rng.choice(tuple(Asset))})

    def _reuse_kit(self, infrastructure: Infrastructure, *, first_victim: bool) -> AttackKit:
        rng = self._rng
        reused = self._reused_assets(first_victim=first_victim)
        playbook = infrastructure.playbook
        network = (
            infrastructure.network
            if Asset.NETWORK in reused
            else self._network.new_hosting(rng.choice(CITIES))
        )
        device = (
            rng.choice(infrastructure.devices) if Asset.DEVICE in reused else self._ids.device()
        )
        mule = rng.choice(infrastructure.mules) if Asset.MULE in reused else self._ids.payee()
        sim = (
            rng.choice(infrastructure.sims)
            if Asset.SIM in reused
            else self._ids.phone_number(playbook.dialing_plan)
        )
        caller = (
            rng.choice(infrastructure.callers)
            if Asset.CALLER in reused
            else self._ids.phone_number()
        )
        keeps_channel = first_victim or rng.random() < self._config.infrastructure_reuse
        channel = infrastructure.channel if keeps_channel else rng.choice(tuple(SupportChannel))
        footprint = Footprint(device, network.address(rng), network.city)
        return AttackKit(footprint, mule, sim, caller, channel, playbook)

    def _fresh_kit(self) -> AttackKit:
        rng = self._rng
        playbook = self._writer.playbook(rng.choice(tuple(Story)))
        network = self._network.new_hosting(rng.choice(CITIES))
        return AttackKit(
            footprint=Footprint(self._ids.device(), network.address(rng), network.city),
            mule=self._ids.payee(),
            sim=self._ids.phone_number(playbook.dialing_plan),
            caller=self._ids.phone_number(),
            channel=rng.choice(tuple(SupportChannel)),
            playbook=playbook,
        )

    def _contact(self, kit: AttackKit, channel: SupportChannel) -> Contact:
        if channel is SupportChannel.CHAT:
            return Contact.chat(kit.footprint)
        if self._rng.random() < CALLS_FROM_REQUESTED_SIM_SHARE:
            return Contact.phone(kit.sim)
        return Contact.phone(kit.caller)

    def _probe(self, attack: Attack, *, before: datetime) -> list[DraftEvent]:
        rng = self._rng
        if rng.random() >= self._config.probe_share:
            return []
        probed_at = before - timedelta(hours=rng.uniform(*PROBE_LEAD_HOURS))
        session = Session(attack.victim.account_id, attack.kit.footprint, probed_at)
        for attempt in range(rng.randint(*PROBE_ATTEMPTS)):
            delay = timedelta(0) if attempt == 0 else minutes(rng, 1, 15)
            session.record(EventType.LOGIN_FAILED, attack.truth(KillChainStage.PROBE), after=delay)
        return session.events

    def _plant(self, attack: Attack) -> DraftTicket | None:
        kit = attack.kit
        if not kit.playbook.story.is_planted:
            return None
        planted_at = attack.change_at - timedelta(days=self._rng.uniform(*PLANT_LEAD_DAYS))
        fix_id = self._rng.choice(FIXES).fix_id
        return DraftTicket(
            opened_at=planted_at,
            account_id=attack.victim.account_id,
            contact=self._contact(kit, kit.channel.other),
            request=SupportRequest.HELP,
            message=self._writer.plant(fix_id, attack.victim, kit.playbook, planted_at),
            truth=attack.ticket_truth(KillChainStage.PLANT, fix_id=fix_id),
        )

    def _change_request(self, attack: Attack, plant: DraftTicket | None) -> DraftTicket:
        kit = attack.kit
        prior = None if plant is None else PriorContact(plant.contact.channel, plant.opened_at)
        passes = self._rng.random() < self._config.attacker_step_up_pass_rate
        return DraftTicket(
            opened_at=attack.change_at,
            account_id=attack.victim.account_id,
            contact=self._contact(kit, kit.channel),
            request=SupportRequest.CHANGE_NUMBER,
            message=self._writer.change(kit.playbook, kit.sim, attack.change_at, prior),
            truth=attack.ticket_truth(KillChainStage.CREDENTIAL_CHANGE, step_up_passes=passes),
            new_number=kit.sim,
            prior=plant,
        )

    def _cash_out(self, attack: Attack) -> list[DraftEvent]:
        rng = self._rng
        victim, kit = attack.victim, attack.kit
        cash_out = rounded(victim.balance_inr * rng.uniform(*CASH_OUT_SHARE), step=100)
        accessed_at = attack.change_at + minutes(rng, *ACCESS_DELAY_MINUTES)
        session = Session(victim.account_id, kit.footprint, accessed_at)
        session.record(EventType.LOGIN, attack.truth(KillChainStage.INITIAL_ACCESS))
        session.record(
            EventType.PAYEE_ADDED,
            attack.truth(KillChainStage.PAYEE_SETUP),
            after=minutes(rng, 1, 10),
            payee_id=kit.mule,
        )
        session.record(
            EventType.TRANSFER,
            attack.truth(KillChainStage.TEST_TRANSFER),
            after=minutes(rng, 1, 5),
            payee_id=kit.mule,
            amount_inr=TEST_TRANSFER_INR,
        )
        session.record(
            EventType.TRANSFER,
            attack.truth(KillChainStage.CASH_OUT),
            after=minutes(rng, 2, 30),
            payee_id=kit.mule,
            amount_inr=min(cash_out, victim.balance_inr),
        )
        return session.events

from __future__ import annotations

import random
from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import datetime, timedelta

from deja.domain import EventType, LookalikeKind, Scenario, Story, SupportChannel, SupportRequest
from deja.generator.baseline import everyday_amount, genuine_footprint
from deja.generator.campaigns import CampaignResult
from deja.generator.drafts import (
    Contact,
    DraftEvent,
    DraftTicket,
    Footprint,
    Session,
    TicketTruth,
    Truth,
)
from deja.generator.helpdesk import genuine_contact
from deja.generator.network import CITIES, Network
from deja.generator.population import AccountPool
from deja.generator.sampling import lognormal_amount, minutes, rounded
from deja.generator.scripts import PriorContact
from deja.generator.world import World
from deja.support.catalogue import FIXES

RENT_RANGE_INR = (12_000, 45_000)
RENT_BALANCE_CAP = 0.8
TRAVEL_SPEND_MULTIPLIER = 2
SHARED_IP_DELAY = timedelta(hours=12)
CALLS_FROM_NEW_NUMBER_SHARE = 0.8
NEW_PHONE_LOGIN_DELAY_MINUTES = (30, 360)
NEW_PHONE_MARGIN = timedelta(hours=8)
RELOCATION_NOTICE_DAYS = (2.0, 10.0)
RELOCATION_MARGIN = timedelta(days=11)


@dataclass(slots=True)
class Staged:
    events: list[DraftEvent] = field(default_factory=list)
    tickets: list[DraftTicket] = field(default_factory=list)


class LookalikeStager:
    def __init__(self, world: World, rng: random.Random) -> None:
        self._config = world.config
        self._timeline = world.timeline
        self._network = world.network
        self._ids = world.ids
        self._writer = world.writer
        self._rng = rng

    def stage(self, pool: AccountPool, campaigns: Sequence[CampaignResult]) -> Staged:
        sightings = [
            (network, campaign.first_seen_at)
            for campaign in campaigns
            if (network := campaign.carrier_network) is not None
        ]
        if not sightings:
            raise ValueError("shared carrier look-alikes need at least one carrier campaign")
        staged = Staged()
        for index in range(self._config.lookalikes_per_kind):
            carrier, first_seen_at = sightings[index % len(sightings)]
            staged.events.extend(self._travel(pool))
            staged.events.extend(self._new_landlord(pool))
            staged.events.extend(self._shared_carrier_ip(pool, carrier, first_seen_at))
            new_phone = self._new_phone(pool)
            staged.events.extend(new_phone.events)
            staged.tickets.extend(new_phone.tickets)
            staged.tickets.extend(self._relocation(pool))
        return staged

    def _travel(self, pool: AccountPool) -> list[DraftEvent]:
        rng = self._rng
        account = pool.draw_one()
        truth = Truth(Scenario.LOOKALIKE, lookalike=LookalikeKind.TRAVEL)
        city = rng.choice([city for city in CITIES if city != account.home_city])
        hotel = rng.choice(self._network.broadband(city))
        merchant = self._ids.payee()
        spend = lognormal_amount(
            rng, account.typical_payment_inr * TRAVEL_SPEND_MULTIPLIER, spread=0.4, step=10
        )
        footprint = Footprint(rng.choice(account.known_devices), hotel.address(rng), city)
        session = Session(account.account_id, footprint, self._timeline.session_start(rng))
        session.record(EventType.LOGIN, truth)
        session.record(EventType.PAYEE_ADDED, truth, after=minutes(rng, 2, 15), payee_id=merchant)
        session.record(
            EventType.TRANSFER,
            truth,
            after=minutes(rng, 1, 5),
            payee_id=merchant,
            amount_inr=spend,
        )
        return session.events

    def _new_landlord(self, pool: AccountPool) -> list[DraftEvent]:
        rng = self._rng
        account = pool.draw_one()
        truth = Truth(Scenario.LOOKALIKE, lookalike=LookalikeKind.NEW_LANDLORD)
        landlord = self._ids.payee()
        rent = min(
            rounded(rng.uniform(*RENT_RANGE_INR), step=500),
            rounded(account.balance_inr * RENT_BALANCE_CAP, step=100),
        )
        footprint = genuine_footprint(account, self._network, rng)
        session = Session(account.account_id, footprint, self._timeline.session_start(rng))
        session.record(EventType.LOGIN, truth)
        session.record(EventType.PAYEE_ADDED, truth, after=minutes(rng, 2, 10), payee_id=landlord)
        session.record(
            EventType.TRANSFER,
            truth,
            after=minutes(rng, 1, 5),
            payee_id=landlord,
            amount_inr=min(rent, account.balance_inr),
        )
        return session.events

    def _shared_carrier_ip(
        self,
        pool: AccountPool,
        carrier: Network,
        first_seen_at: datetime,
    ) -> list[DraftEvent]:
        rng = self._rng
        account = pool.draw_one(prefer_city=carrier.city)
        truth = Truth(Scenario.LOOKALIKE, lookalike=LookalikeKind.SHARED_CARRIER_IP)
        footprint = Footprint(rng.choice(account.known_devices), carrier.address(rng), carrier.city)
        moment = self._timeline.session_start(rng, earliest=first_seen_at + SHARED_IP_DELAY)
        session = Session(account.account_id, footprint, moment)
        session.record(EventType.LOGIN, truth)
        session.record(
            EventType.TRANSFER,
            truth,
            after=minutes(rng, 1, 8),
            payee_id=rng.choice(account.known_payees),
            amount_inr=everyday_amount(account, rng),
        )
        return session.events

    def _new_phone(self, pool: AccountPool) -> Staged:
        rng = self._rng
        account = pool.draw_one()
        playbook = self._writer.playbook(Story.LOST_PHONE)
        new_number = self._ids.phone_number()
        caller = (
            new_number if rng.random() < CALLS_FROM_NEW_NUMBER_SHARE else self._ids.phone_number()
        )
        changed_at = self._timeline.daytime(rng, latest=self._timeline.end - NEW_PHONE_MARGIN)
        ticket = DraftTicket(
            opened_at=changed_at,
            account_id=account.account_id,
            contact=Contact.phone(caller),
            request=SupportRequest.CHANGE_NUMBER,
            message=self._writer.change(playbook, new_number, changed_at),
            truth=TicketTruth(
                Scenario.LOOKALIKE,
                lookalike=LookalikeKind.NEW_PHONE,
                story=Story.LOST_PHONE,
                step_up_passes=self._genuine_passes_step_up(),
            ),
            new_number=new_number,
        )
        truth = Truth(Scenario.LOOKALIKE, lookalike=LookalikeKind.NEW_PHONE)
        carrier = rng.choice(self._network.carrier(account.home_city))
        footprint = Footprint(self._ids.device(), carrier.address(rng), account.home_city)
        session = Session(
            account.account_id,
            footprint,
            changed_at + minutes(rng, *NEW_PHONE_LOGIN_DELAY_MINUTES),
        )
        session.record(EventType.LOGIN, truth)
        session.record(
            EventType.TRANSFER,
            truth,
            after=minutes(rng, 1, 10),
            payee_id=rng.choice(account.known_payees),
            amount_inr=everyday_amount(account, rng),
        )
        return Staged(events=session.events, tickets=[ticket])

    def _relocation(self, pool: AccountPool) -> list[DraftTicket]:
        rng = self._rng
        account = pool.draw_one()
        playbook = self._writer.playbook(Story.RELOCATION)
        noticed_at = self._timeline.daytime(rng, latest=self._timeline.end - RELOCATION_MARGIN)
        changed_at = self._timeline.daytime(
            rng,
            earliest=noticed_at + timedelta(days=RELOCATION_NOTICE_DAYS[0]),
            latest=noticed_at + timedelta(days=RELOCATION_NOTICE_DAYS[1]),
        )
        fix_id = rng.choice(FIXES).fix_id
        notice = DraftTicket(
            opened_at=noticed_at,
            account_id=account.account_id,
            contact=genuine_contact(
                account, self._network, self._ids, rng, channel=SupportChannel.CHAT
            ),
            request=SupportRequest.HELP,
            message=self._writer.plant(fix_id, account, playbook, noticed_at),
            truth=TicketTruth(
                Scenario.LOOKALIKE,
                lookalike=LookalikeKind.RELOCATION,
                story=Story.RELOCATION,
                fix_id=fix_id,
            ),
        )
        new_number = self._ids.phone_number(playbook.dialing_plan)
        change = DraftTicket(
            opened_at=changed_at,
            account_id=account.account_id,
            contact=Contact.phone(new_number),
            request=SupportRequest.CHANGE_NUMBER,
            message=self._writer.change(
                playbook,
                new_number,
                changed_at,
                PriorContact(notice.contact.channel, noticed_at),
            ),
            truth=TicketTruth(
                Scenario.LOOKALIKE,
                lookalike=LookalikeKind.RELOCATION,
                story=Story.RELOCATION,
                step_up_passes=self._genuine_passes_step_up(),
            ),
            new_number=new_number,
            prior=notice,
        )
        return [notice, change]

    def _genuine_passes_step_up(self) -> bool:
        return self._rng.random() >= self._config.genuine_step_up_fail_rate

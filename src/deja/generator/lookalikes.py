from __future__ import annotations

import random
from collections.abc import Sequence
from datetime import datetime, timedelta

from deja.domain import EventType, LookalikeKind, Scenario
from deja.generator.baseline import everyday_amount, genuine_footprint
from deja.generator.campaigns import CampaignResult
from deja.generator.config import GeneratorConfig
from deja.generator.drafts import DraftEvent, Footprint, Session, Truth
from deja.generator.identifiers import IdentifierFactory
from deja.generator.network import CITIES, Network, NetworkMap
from deja.generator.population import AccountPool
from deja.generator.sampling import lognormal_amount, minutes, rounded
from deja.generator.timeline import Timeline

RENT_RANGE_INR = (12_000, 45_000)
RENT_BALANCE_CAP = 0.8
TRAVEL_SPEND_MULTIPLIER = 2
SHARED_IP_DELAY = timedelta(hours=12)


class LookalikeStager:
    def __init__(
        self,
        timeline: Timeline,
        network: NetworkMap,
        ids: IdentifierFactory,
        rng: random.Random,
    ) -> None:
        self._timeline = timeline
        self._network = network
        self._ids = ids
        self._rng = rng

    def stage(
        self,
        config: GeneratorConfig,
        pool: AccountPool,
        campaigns: Sequence[CampaignResult],
    ) -> list[DraftEvent]:
        sightings = [
            (network, campaign.first_seen_at)
            for campaign in campaigns
            if (network := campaign.carrier_network) is not None
        ]
        if not sightings:
            raise ValueError("shared carrier look-alikes need at least one carrier campaign")
        drafts: list[DraftEvent] = []
        for index in range(config.lookalikes_per_kind):
            carrier, first_seen_at = sightings[index % len(sightings)]
            drafts.extend(self._travel(pool))
            drafts.extend(self._new_phone(pool))
            drafts.extend(self._new_landlord(pool))
            drafts.extend(self._shared_carrier_ip(pool, carrier, first_seen_at))
        return drafts

    def _travel(self, pool: AccountPool) -> list[DraftEvent]:
        account = pool.draw_one()
        truth = Truth(Scenario.LOOKALIKE, lookalike=LookalikeKind.TRAVEL)
        city = self._rng.choice([city for city in CITIES if city != account.home_city])
        hotel = self._rng.choice(self._network.broadband(city))
        device = self._rng.choice(account.known_devices)
        merchant = self._ids.payee()
        spend = lognormal_amount(
            self._rng,
            account.typical_payment_inr * TRAVEL_SPEND_MULTIPLIER,
            spread=0.4,
            step=10,
        )
        session = Session(
            account.account_id,
            Footprint(device, hotel.address(self._rng), city),
            self._timeline.daytime(self._rng),
        )
        session.record(EventType.LOGIN, truth)
        session.record(
            EventType.PAYEE_ADDED, truth, after=minutes(self._rng, 2, 15), payee_id=merchant
        )
        session.record(
            EventType.TRANSFER,
            truth,
            after=minutes(self._rng, 1, 5),
            payee_id=merchant,
            amount_inr=spend,
        )
        return session.events

    def _new_phone(self, pool: AccountPool) -> list[DraftEvent]:
        account = pool.draw_one()
        truth = Truth(Scenario.LOOKALIKE, lookalike=LookalikeKind.NEW_PHONE)
        carrier = self._rng.choice(self._network.carrier(account.home_city))
        footprint = Footprint(self._ids.device(), carrier.address(self._rng), account.home_city)
        session = Session(account.account_id, footprint, self._timeline.daytime(self._rng))
        session.record(EventType.LOGIN, truth)
        session.record(EventType.PHONE_CHANGE, truth, after=minutes(self._rng, 2, 20))
        session.record(
            EventType.TRANSFER,
            truth,
            after=minutes(self._rng, 1, 10),
            payee_id=self._rng.choice(account.known_payees),
            amount_inr=everyday_amount(account, self._rng),
        )
        return session.events

    def _new_landlord(self, pool: AccountPool) -> list[DraftEvent]:
        account = pool.draw_one()
        truth = Truth(Scenario.LOOKALIKE, lookalike=LookalikeKind.NEW_LANDLORD)
        landlord = self._ids.payee()
        rent = min(
            rounded(self._rng.uniform(*RENT_RANGE_INR), step=500),
            rounded(account.balance_inr * RENT_BALANCE_CAP, step=100),
        )
        session = Session(
            account.account_id,
            genuine_footprint(account, self._network, self._rng),
            self._timeline.daytime(self._rng),
        )
        session.record(EventType.LOGIN, truth)
        session.record(
            EventType.PAYEE_ADDED, truth, after=minutes(self._rng, 2, 10), payee_id=landlord
        )
        session.record(
            EventType.TRANSFER,
            truth,
            after=minutes(self._rng, 1, 5),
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
        account = pool.draw_one(prefer_city=carrier.city)
        truth = Truth(Scenario.LOOKALIKE, lookalike=LookalikeKind.SHARED_CARRIER_IP)
        device = self._rng.choice(account.known_devices)
        moment = self._timeline.daytime(self._rng, earliest=first_seen_at + SHARED_IP_DELAY)
        session = Session(
            account.account_id,
            Footprint(device, carrier.address(self._rng), carrier.city),
            moment,
        )
        session.record(EventType.LOGIN, truth)
        session.record(
            EventType.TRANSFER,
            truth,
            after=minutes(self._rng, 1, 8),
            payee_id=self._rng.choice(account.known_payees),
            amount_inr=everyday_amount(account, self._rng),
        )
        return session.events

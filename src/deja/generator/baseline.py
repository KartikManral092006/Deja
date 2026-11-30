from __future__ import annotations

import random
from collections.abc import Sequence
from enum import StrEnum

from deja.domain import Account, EventType
from deja.generator.drafts import BASELINE, DraftEvent, Footprint, Session
from deja.generator.network import NetworkMap
from deja.generator.sampling import lognormal_amount, minutes
from deja.generator.world import World

CARRIER_SESSION_SHARE = 0.25
TEST_TRANSFER_SHARE = 0.3
TEST_TRANSFER_INR = 1


class Activity(StrEnum):
    BROWSE = "browse"
    PAY_KNOWN_PAYEE = "pay_known_payee"
    PAY_NEW_PAYEE = "pay_new_payee"
    RESET_PASSWORD = "reset_password"
    MISTYPE_PASSWORD = "mistype_password"


ACTIVITY_WEIGHTS: dict[Activity, float] = {
    Activity.BROWSE: 0.46,
    Activity.PAY_KNOWN_PAYEE: 0.45,
    Activity.PAY_NEW_PAYEE: 0.05,
    Activity.RESET_PASSWORD: 0.01,
    Activity.MISTYPE_PASSWORD: 0.03,
}


class BaselineSimulator:
    def __init__(self, world: World, rng: random.Random) -> None:
        self._timeline = world.timeline
        self._network = world.network
        self._ids = world.ids
        self._rng = rng

    def simulate(
        self, accounts: Sequence[Account], sessions_per_account: float
    ) -> list[DraftEvent]:
        days = self._timeline.duration.days
        daily_probability = sessions_per_account / days
        drafts: list[DraftEvent] = []
        for account in accounts:
            for _ in range(self._rng.binomialvariate(days, daily_probability)):
                drafts.extend(self._session(account))
        return drafts

    def _session(self, account: Account) -> list[DraftEvent]:
        rng = self._rng
        footprint = genuine_footprint(account, self._network, rng)
        session = Session(account.account_id, footprint, self._timeline.session_start(rng))
        activity = rng.choices(tuple(ACTIVITY_WEIGHTS), weights=tuple(ACTIVITY_WEIGHTS.values()))[0]
        if activity is Activity.MISTYPE_PASSWORD:
            session.record(EventType.LOGIN_FAILED, BASELINE)
            session.record(EventType.LOGIN, BASELINE, after=minutes(rng, 0.5, 2))
        else:
            session.record(EventType.LOGIN, BASELINE)
        match activity:
            case Activity.BROWSE | Activity.MISTYPE_PASSWORD:
                pass
            case Activity.PAY_KNOWN_PAYEE:
                session.record(
                    EventType.TRANSFER,
                    BASELINE,
                    after=minutes(rng, 1, 8),
                    payee_id=rng.choice(account.known_payees),
                    amount_inr=everyday_amount(account, rng),
                )
            case Activity.PAY_NEW_PAYEE:
                self._pay_new_payee(session, account)
            case Activity.RESET_PASSWORD:
                session.record(EventType.PASSWORD_RESET, BASELINE, after=minutes(rng, 1, 5))
        return session.events

    def _pay_new_payee(self, session: Session, account: Account) -> None:
        rng = self._rng
        payee = self._ids.payee()
        session.record(
            EventType.PAYEE_ADDED,
            BASELINE,
            after=minutes(rng, 1, 6),
            payee_id=payee,
        )
        if rng.random() < TEST_TRANSFER_SHARE:
            session.record(
                EventType.TRANSFER,
                BASELINE,
                after=minutes(rng, 1, 3),
                payee_id=payee,
                amount_inr=TEST_TRANSFER_INR,
            )
        session.record(
            EventType.TRANSFER,
            BASELINE,
            after=minutes(rng, 1, 4),
            payee_id=payee,
            amount_inr=everyday_amount(account, rng),
        )


def genuine_footprint(account: Account, network: NetworkMap, rng: random.Random) -> Footprint:
    if rng.random() < CARRIER_SESSION_SHARE:
        address = rng.choice(network.carrier(account.home_city)).address(rng)
    else:
        address = f"{account.home_ip_prefix}.{rng.randint(2, 254)}"
    return Footprint(rng.choice(account.known_devices), address, account.home_city)


def everyday_amount(account: Account, rng: random.Random) -> int:
    return lognormal_amount(rng, account.typical_payment_inr, spread=0.5, step=10)

from __future__ import annotations

import random
from collections.abc import Sequence
from datetime import timedelta

from deja.domain import Account
from deja.generator.config import GeneratorConfig
from deja.generator.identifiers import IdentifierFactory
from deja.generator.network import CITIES, NetworkMap
from deja.generator.sampling import lognormal_amount

SECOND_DEVICE_SHARE = 0.3
KNOWN_PAYEES = (2, 6)
ACCOUNT_AGE_DAYS = (90, 3_650)
MEDIAN_PAYMENT_INR = 1_500
MEDIAN_BALANCE_INR = 60_000


def build_population(
    config: GeneratorConfig,
    network: NetworkMap,
    ids: IdentifierFactory,
    rng: random.Random,
) -> tuple[Account, ...]:
    return tuple(
        _build_account(number, config, network, ids, rng)
        for number in range(1, config.account_count + 1)
    )


def _build_account(
    number: int,
    config: GeneratorConfig,
    network: NetworkMap,
    ids: IdentifierFactory,
    rng: random.Random,
) -> Account:
    city = rng.choice(CITIES)
    device_count = 2 if rng.random() < SECOND_DEVICE_SHARE else 1
    return Account(
        account_id=f"acc_{number:05d}",
        home_city=city,
        home_ip_prefix=rng.choice(network.broadband(city)).prefix,
        registered_number=ids.phone_number(),
        known_devices=tuple(ids.device() for _ in range(device_count)),
        known_payees=tuple(ids.payee() for _ in range(rng.randint(*KNOWN_PAYEES))),
        typical_payment_inr=lognormal_amount(rng, MEDIAN_PAYMENT_INR, spread=0.7, step=10),
        balance_inr=lognormal_amount(rng, MEDIAN_BALANCE_INR, spread=0.8, step=100),
        opened_at=config.start - timedelta(days=rng.randint(*ACCOUNT_AGE_DAYS)),
    )


class AccountPool:
    def __init__(self, accounts: Sequence[Account], rng: random.Random) -> None:
        self._available = list(accounts)
        rng.shuffle(self._available)

    def draw(self, count: int) -> tuple[Account, ...]:
        if count > len(self._available):
            raise ValueError(f"asked for {count} accounts, only {len(self._available)} remain")
        drawn, self._available = self._available[:count], self._available[count:]
        return tuple(drawn)

    def remaining(self) -> tuple[Account, ...]:
        return tuple(self._available)

    def draw_one(self, prefer_city: str | None = None) -> Account:
        if not self._available:
            raise ValueError("no accounts remain")
        position = next(
            (
                index
                for index, account in enumerate(self._available)
                if account.home_city == prefer_city
            ),
            0,
        )
        return self._available.pop(position)

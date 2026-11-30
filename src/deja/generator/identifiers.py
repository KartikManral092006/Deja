from __future__ import annotations

import random
from collections.abc import Callable
from dataclasses import dataclass

FIRST_NAMES: tuple[str, ...] = (
    "aarav",
    "aditi",
    "ananya",
    "arjun",
    "deepak",
    "divya",
    "ishaan",
    "kavya",
    "kiran",
    "meera",
    "neha",
    "nikhil",
    "pooja",
    "priya",
    "rahul",
    "riya",
    "rohan",
    "sanjay",
    "sneha",
    "vikram",
)
LAST_NAMES: tuple[str, ...] = (
    "bisht",
    "gupta",
    "iyer",
    "joshi",
    "kapoor",
    "khan",
    "kumar",
    "mehta",
    "nair",
    "negi",
    "patel",
    "rao",
    "reddy",
    "sharma",
    "singh",
    "verma",
)
UPI_HANDLES: tuple[str, ...] = ("axl", "ibl", "okaxis", "okhdfcbank", "okicici", "oksbi", "ybl")
PUBLIC_FIRST_OCTETS: tuple[int, ...] = (14, 27, 36, 42, 49, 59, 103, 106, 117, 122, 157, 182, 223)
MAX_ATTEMPTS = 10_000


@dataclass(frozen=True, slots=True)
class DialingPlan:
    country: str
    code: str
    digits: int
    leading: str


INDIA = DialingPlan("India", "+91", 10, "6789")
FOREIGN_PLANS: tuple[DialingPlan, ...] = (
    DialingPlan("the UAE", "+971", 9, "5"),
    DialingPlan("Singapore", "+65", 8, "89"),
    DialingPlan("the UK", "+44", 10, "7"),
    DialingPlan("Canada", "+1", 10, "2345679"),
    DialingPlan("Saudi Arabia", "+966", 9, "5"),
    DialingPlan("Qatar", "+974", 8, "3567"),
)
PLANS_BY_COUNTRY: dict[str, DialingPlan] = {plan.country: plan for plan in (INDIA, *FOREIGN_PLANS)}


class IdentifierFactory:
    def __init__(self, rng: random.Random) -> None:
        self._rng = rng
        self._issued: set[str] = set()

    def device(self) -> str:
        return self._issue(self._device)

    def payee(self) -> str:
        return self._issue(self._payee)

    def ip_prefix(self) -> str:
        return self._issue(self._ip_prefix)

    def phone_number(self, plan: DialingPlan = INDIA) -> str:
        return self._issue(lambda: self._phone_number(plan))

    def _device(self) -> str:
        return f"dev-{self._rng.getrandbits(48):012x}"

    def _payee(self) -> str:
        first = self._rng.choice(FIRST_NAMES)
        last = self._rng.choice(LAST_NAMES)
        handle = self._rng.choice(UPI_HANDLES)
        return f"{first}.{last}{self._rng.randint(1, 999)}@{handle}"

    def _ip_prefix(self) -> str:
        first = self._rng.choice(PUBLIC_FIRST_OCTETS)
        return f"{first}.{self._rng.randrange(256)}.{self._rng.randrange(256)}"

    def _phone_number(self, plan: DialingPlan) -> str:
        rest = "".join(str(self._rng.randrange(10)) for _ in range(plan.digits - 1))
        return f"{plan.code}{self._rng.choice(plan.leading)}{rest}"

    def _issue(self, make: Callable[[], str]) -> str:
        for _ in range(MAX_ATTEMPTS):
            candidate = make()
            if candidate not in self._issued:
                self._issued.add(candidate)
                return candidate
        raise RuntimeError(f"no unused identifier found after {MAX_ATTEMPTS} attempts")

from __future__ import annotations

import random
from collections.abc import Callable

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

    def _issue(self, make: Callable[[], str]) -> str:
        for _ in range(MAX_ATTEMPTS):
            candidate = make()
            if candidate not in self._issued:
                self._issued.add(candidate)
                return candidate
        raise RuntimeError(f"no unused identifier found after {MAX_ATTEMPTS} attempts")

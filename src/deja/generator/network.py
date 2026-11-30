from __future__ import annotations

import random
from dataclasses import dataclass
from enum import StrEnum

from deja.generator.identifiers import IdentifierFactory

CITIES: tuple[str, ...] = (
    "Ahmedabad",
    "Bengaluru",
    "Chennai",
    "Dehradun",
    "Delhi",
    "Hyderabad",
    "Jaipur",
    "Kochi",
    "Kolkata",
    "Lucknow",
    "Mumbai",
    "Pune",
)
BROADBAND_NETWORKS_PER_CITY = 4
CARRIER_NETWORKS_PER_CITY = 2


class NetworkKind(StrEnum):
    BROADBAND = "broadband"
    CARRIER = "carrier"
    HOSTING = "hosting"


@dataclass(frozen=True, slots=True)
class Network:
    prefix: str
    city: str
    kind: NetworkKind

    def address(self, rng: random.Random) -> str:
        return f"{self.prefix}.{rng.randint(2, 254)}"


class NetworkMap:
    def __init__(self, ids: IdentifierFactory) -> None:
        self._ids = ids
        self._broadband = {
            city: self._mint(city, NetworkKind.BROADBAND, BROADBAND_NETWORKS_PER_CITY)
            for city in CITIES
        }
        self._carrier = {
            city: self._mint(city, NetworkKind.CARRIER, CARRIER_NETWORKS_PER_CITY)
            for city in CITIES
        }
        self._claimed: set[Network] = set()

    def broadband(self, city: str) -> tuple[Network, ...]:
        return self._broadband[city]

    def carrier(self, city: str) -> tuple[Network, ...]:
        return self._carrier[city]

    def claim_carrier(self, rng: random.Random) -> Network:
        unclaimed = [
            network
            for city in CITIES
            for network in self._carrier[city]
            if network not in self._claimed
        ]
        if not unclaimed:
            raise RuntimeError("every carrier network is already claimed by a campaign")
        network = rng.choice(unclaimed)
        self._claimed.add(network)
        return network

    def new_hosting(self, city: str) -> Network:
        return Network(self._ids.ip_prefix(), city, NetworkKind.HOSTING)

    def _mint(self, city: str, kind: NetworkKind, count: int) -> tuple[Network, ...]:
        return tuple(Network(self._ids.ip_prefix(), city, kind) for _ in range(count))

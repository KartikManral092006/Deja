from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class CaseReport:
    account_id: str
    source: str
    text: str
    numbers: frozenset[str]
    devices: frozenset[str]
    networks: frozenset[str]
    payees: frozenset[str]

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum

from deja.domain import SupportRequest
from deja.memory.records import MemoryHit, Pack


class Scope(StrEnum):
    ACCOUNT = "account"
    ACCOUNT_FILE = "account_file"
    GENERAL = "general"
    ANY = "any"

    def admits(self, hit: MemoryHit, account_id: str) -> bool:
        match self:
            case Scope.ACCOUNT | Scope.ACCOUNT_FILE:
                return hit.account_id == account_id
            case Scope.GENERAL:
                return hit.account_id is None
            case Scope.ANY:
                return True


Read = tuple[Pack, Scope]


@dataclass(frozen=True, slots=True)
class MemoryLayout:
    name: str
    transcripts: Pack
    claims: Pack | None
    observations: Pack
    patterns: Pack
    help_reads: tuple[Read, ...]
    change_reads: tuple[Read, ...]
    labels_trust: bool
    quotes_customers: bool

    @property
    def packs(self) -> tuple[Pack, ...]:
        named = (self.transcripts, self.claims, self.observations, self.patterns)
        return tuple(dict.fromkeys(pack for pack in named if pack is not None))

    def reads(self, request: SupportRequest) -> tuple[Read, ...]:
        return self.change_reads if request is SupportRequest.CHANGE_NUMBER else self.help_reads


NAIVE = MemoryLayout(
    name="naive",
    transcripts=Pack.SHARED,
    claims=None,
    observations=Pack.SHARED,
    patterns=Pack.SHARED,
    help_reads=((Pack.SHARED, Scope.ANY),),
    change_reads=((Pack.SHARED, Scope.ANY),),
    labels_trust=False,
    quotes_customers=True,
)

TRUST_SPLIT = MemoryLayout(
    name="trust_split",
    transcripts=Pack.TRANSCRIPTS,
    claims=Pack.INTAKE,
    observations=Pack.DESK,
    patterns=Pack.PATTERNS,
    help_reads=((Pack.DESK, Scope.GENERAL),),
    change_reads=(
        (Pack.INTAKE, Scope.ACCOUNT),
        (Pack.DESK, Scope.ACCOUNT_FILE),
        (Pack.PATTERNS, Scope.ANY),
    ),
    labels_trust=True,
    quotes_customers=False,
)

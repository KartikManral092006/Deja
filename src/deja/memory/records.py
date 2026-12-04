from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum


class Pack(StrEnum):
    SHARED = "shared"
    TRANSCRIPTS = "transcripts"
    INTAKE = "intake"
    DESK = "desk"
    PATTERNS = "patterns"


class Trust(StrEnum):
    CLAIM = "claim"
    OBSERVED = "observed"
    CONFIRMED = "confirmed"


@dataclass(frozen=True, slots=True)
class MemoryRecord:
    pack: Pack
    text: str
    trust: Trust | None = None
    account_id: str | None = None
    source: str | None = None
    case_file: str | None = None
    filed: bool = False

    @property
    def account_file(self) -> str | None:
        return self.account_id if self.filed else None

    def metadata(self) -> dict[str, str]:
        fields = {
            "trust": self.trust.value if self.trust else None,
            "account_id": self.account_id,
            "source": self.source,
            "case_file": self.case_file,
        }
        return {name: value for name, value in fields.items() if value is not None}


@dataclass(frozen=True, slots=True)
class MemoryHit:
    memory_id: str
    pack: Pack
    text: str
    score: float
    trust: Trust | None = None
    account_id: str | None = None
    case_file: str | None = None


@dataclass(frozen=True, slots=True)
class Quarantine:
    memory_ids: frozenset[str] = frozenset()
    sources: frozenset[str] = frozenset()

    def holds(self, memory_id: str, record: MemoryRecord) -> bool:
        return memory_id in self.memory_ids or (
            record.source is not None and record.source in self.sources
        )


NO_QUARANTINE = Quarantine()

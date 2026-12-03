from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from datetime import datetime
from typing import Protocol

CASE_FILE_TYPE = "application/json"


@dataclass(frozen=True, slots=True)
class CaseReport:
    account_id: str
    source: str
    text: str
    numbers: frozenset[str]
    devices: frozenset[str]
    networks: frozenset[str]
    payees: frozenset[str]
    confirmed_at: datetime | None = None
    trigger: str | None = None

    @property
    def filename(self) -> str:
        return f"case-{self.account_id}-{self.source}.json"

    def document(self) -> bytes:
        record = {
            "account_id": self.account_id,
            "source": self.source,
            "confirmed_at": self.confirmed_at.isoformat() if self.confirmed_at else None,
            "trigger": self.trigger,
            "summary": self.text,
            "indicators": {
                "numbers": sorted(self.numbers),
                "devices": sorted(self.devices),
                "networks": sorted(self.networks),
                "payees": sorted(self.payees),
            },
        }
        return (json.dumps(record, indent=2, ensure_ascii=False) + "\n").encode("utf-8")


def content_hash(document: bytes) -> str:
    return hashlib.sha256(document).hexdigest()


class Filing(Protocol):
    @property
    def filename(self) -> str: ...

    def document(self) -> bytes: ...


class CaseFiles(Protocol):
    async def file(self, filing: Filing) -> str: ...


@dataclass(slots=True)
class LocalCaseFiles:
    documents: dict[str, bytes] = field(default_factory=dict)

    async def file(self, filing: Filing) -> str:
        document = filing.document()
        digest = content_hash(document)
        self.documents[digest] = document
        return digest

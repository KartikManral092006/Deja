from __future__ import annotations

from collections import Counter
from typing import Protocol

from deja.memory.records import MemoryHit, MemoryRecord, Pack


class MemoryBackend(Protocol):
    @property
    def calls(self) -> Counter[str]: ...

    async def add(self, record: MemoryRecord) -> str | None: ...

    async def record_conversation(
        self,
        pack: Pack,
        *,
        agent_id: str,
        title: str,
        customer_text: str,
        reply: str,
        reasoning: str,
        source: str | None = None,
    ) -> None: ...

    async def search(
        self, pack: Pack, query: str, limit: int, *, account_file: str | None = None
    ) -> list[MemoryHit]: ...

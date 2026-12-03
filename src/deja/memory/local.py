from __future__ import annotations

from collections import Counter, defaultdict
from dataclasses import dataclass

from deja.memory.records import MemoryHit, MemoryRecord, Pack
from deja.retrieval import TfidfIndex

MIN_SCORE = 0.05


@dataclass(frozen=True, slots=True)
class StoredConversation:
    pack: Pack
    agent_id: str
    title: str
    customer_text: str
    reply: str
    reasoning: str


class LocalBackend:
    def __init__(self) -> None:
        self._records: dict[str, MemoryRecord] = {}
        self._indexes: defaultdict[Pack, TfidfIndex[str]] = defaultdict(TfidfIndex)
        self._calls: Counter[str] = Counter()
        self.conversations: list[StoredConversation] = []

    @property
    def calls(self) -> Counter[str]:
        return self._calls

    def records(self, pack: Pack) -> list[MemoryRecord]:
        return [record for record in self._records.values() if record.pack is pack]

    def pack_of(self, memory_id: str) -> Pack:
        return self._records[memory_id].pack

    async def add(self, record: MemoryRecord) -> str:
        self._calls["memory_add"] += 1
        return self._store(record)

    async def record_conversation(
        self,
        pack: Pack,
        *,
        agent_id: str,
        title: str,
        customer_text: str,
        reply: str,
        reasoning: str,
    ) -> None:
        self._calls["conversation_create"] += 1
        self._calls["conversation_add_message"] += 1
        self.conversations.append(
            StoredConversation(pack, agent_id, title, customer_text, reply, reasoning)
        )
        self._store(extracted_like_meko(pack, customer_text))

    async def search(self, pack: Pack, query: str, limit: int) -> list[MemoryHit]:
        self._calls["memory_search"] += 1
        return [
            MemoryHit(
                memory_id=memory_id,
                pack=pack,
                text=self._records[memory_id].text,
                score=score,
                trust=self._records[memory_id].trust,
                account_id=self._records[memory_id].account_id,
                case_file=self._records[memory_id].case_file,
            )
            for memory_id, score in self._indexes[pack].search(query, limit, MIN_SCORE)
        ]

    def _store(self, record: MemoryRecord) -> str:
        memory_id = f"mem_{len(self._records) + 1:05d}"
        self._records[memory_id] = record
        self._indexes[record.pack].add(memory_id, record.text)
        return memory_id


def extracted_like_meko(pack: Pack, customer_text: str) -> MemoryRecord:
    return MemoryRecord(pack=pack, text=customer_text)

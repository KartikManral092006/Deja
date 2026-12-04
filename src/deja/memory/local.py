from __future__ import annotations

from collections import Counter, defaultdict
from dataclasses import dataclass

from deja.memory.records import NO_QUARANTINE, MemoryHit, MemoryRecord, Pack, Quarantine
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
    def __init__(self, quarantine: Quarantine = NO_QUARANTINE) -> None:
        self._records: dict[str, MemoryRecord] = {}
        self._indexes: defaultdict[Pack, TfidfIndex[str]] = defaultdict(TfidfIndex)
        self._files: dict[tuple[Pack, str], TfidfIndex[str]] = {}
        self._calls: Counter[str] = Counter()
        self._quarantine = quarantine
        self.conversations: list[StoredConversation] = []
        self.quarantined: dict[str, MemoryRecord] = {}

    @property
    def calls(self) -> Counter[str]:
        return self._calls

    def records(self, pack: Pack) -> list[MemoryRecord]:
        return [
            record
            for memory_id, record in self._records.items()
            if record.pack is pack and memory_id not in self.quarantined
        ]

    def pack_of(self, memory_id: str) -> Pack:
        return self._records[memory_id].pack

    def held_by(self, quarantine: Quarantine) -> frozenset[str]:
        return frozenset(
            memory_id
            for memory_id, record in self._records.items()
            if quarantine.holds(memory_id, record)
        )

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
        source: str | None = None,
    ) -> None:
        self._calls["conversation_create"] += 1
        self._calls["conversation_add_message"] += 1
        self.conversations.append(
            StoredConversation(pack, agent_id, title, customer_text, reply, reasoning)
        )
        self._store(extracted_like_meko(pack, customer_text, source))

    async def search(
        self, pack: Pack, query: str, limit: int, *, account_file: str | None = None
    ) -> list[MemoryHit]:
        if account_file is None:
            index, floor = self._indexes[pack], MIN_SCORE
        elif (filed := self._files.get((pack, account_file))) is not None:
            index, floor = filed, 0.0
        else:
            return []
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
            for memory_id, score in index.search(query, limit, floor)
        ]

    def _store(self, record: MemoryRecord) -> str:
        memory_id = f"mem_{len(self._records) + 1:05d}"
        self._records[memory_id] = record
        if self._quarantine.holds(memory_id, record):
            self.quarantined[memory_id] = record
        else:
            self._indexes[record.pack].add(memory_id, record.text)
            if record.account_file is not None:
                key = (record.pack, record.account_file)
                self._files.setdefault(key, TfidfIndex()).add(memory_id, record.text)
        return memory_id


def extracted_like_meko(pack: Pack, customer_text: str, source: str | None) -> MemoryRecord:
    return MemoryRecord(pack=pack, text=customer_text, source=source)

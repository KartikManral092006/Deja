from __future__ import annotations

import json
from collections import Counter
from collections.abc import Mapping
from typing import Protocol

from pydantic import BaseModel, ConfigDict, Field, JsonValue

from deja.meko.client import Conversation
from deja.meko.retry import DEFAULT_RETRY, RetryPolicy, call_with_retry
from deja.memory.records import MemoryHit, MemoryRecord, Pack, Trust

MEMORY_AGENT_ID = "deja:memory"


class Payload(BaseModel):
    model_config = ConfigDict(frozen=True, extra="ignore")


class AddedMemory(Payload):
    id: str
    memory: str


class AddResult(Payload):
    results: list[AddedMemory] = Field(default_factory=list)


class FoundMemory(Payload):
    id: str
    memory: str
    score: float
    metadata: dict[str, JsonValue] = Field(default_factory=dict)


class SearchResult(Payload):
    results: list[FoundMemory] = Field(default_factory=list)


class MekoCalls(Protocol):
    async def call(self, tool: str, **arguments: JsonValue) -> JsonValue: ...

    async def create_conversation(
        self, agent_id: str, title: str, datapack_id: str | None = None
    ) -> Conversation: ...


class MekoBackend:
    def __init__(
        self,
        client: MekoCalls,
        datapacks: Mapping[Pack, str],
        trace_conversation_id: str,
        *,
        retry: RetryPolicy = DEFAULT_RETRY,
    ) -> None:
        self._client = client
        self._datapacks = dict(datapacks)
        self._trace = trace_conversation_id
        self._retry = retry
        self._calls: Counter[str] = Counter()
        self._files: dict[tuple[Pack, str], str] = {}

    @property
    def calls(self) -> Counter[str]:
        return self._calls

    async def add(self, record: MemoryRecord) -> str | None:
        payload = await self._call(
            "memory_add",
            text=record.text,
            conversation_id=await self._conversation_for(record),
            agent_id=MEMORY_AGENT_ID,
            datapack_id=self._datapack(record.pack),
            metadata=json.dumps(record.metadata()),
        )
        added = AddResult.model_validate(payload).results
        return added[0].id if added else None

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
        datapack_id = self._datapack(pack)
        self._calls["conversation_create"] += 1
        conversation = await self._client.create_conversation(agent_id, title, datapack_id)
        await self._call(
            "conversation_add_message",
            conversation_id=conversation.id,
            agent_id=agent_id,
            datapack_id=datapack_id,
            input=customer_text,
            output=reply,
            reasoning=reasoning,
            seed=f"{conversation.id}:{agent_id}:{source or title}",
        )

    async def search(
        self, pack: Pack, query: str, limit: int, *, account_file: str | None = None
    ) -> list[MemoryHit]:
        arguments: dict[str, JsonValue] = {
            "query": query,
            "conversation_id": self._trace,
            "agent_id": MEMORY_AGENT_ID,
            "datapack_id": self._datapack(pack),
            "limit": limit,
        }
        if account_file is not None:
            filed = self._files.get((pack, account_file))
            if filed is None:
                return []
            arguments["run_id"] = filed
        payload = await self._call("memory_search", **arguments)
        return [to_hit(pack, found) for found in SearchResult.model_validate(payload).results]

    async def _conversation_for(self, record: MemoryRecord) -> str:
        if record.account_file is None:
            return self._trace
        return await self._file(record.pack, record.account_file)

    async def _file(self, pack: Pack, account_id: str) -> str:
        key = (pack, account_id)
        if key not in self._files:
            self._calls["conversation_create"] += 1
            conversation = await self._client.create_conversation(
                MEMORY_AGENT_ID, f"{account_id} · bank observations", self._datapack(pack)
            )
            self._files[key] = conversation.id
        return self._files[key]

    async def _call(self, tool: str, **arguments: JsonValue) -> JsonValue:
        return await call_with_retry(self._client, tool, self._calls, self._retry, **arguments)

    def _datapack(self, pack: Pack) -> str:
        if pack not in self._datapacks:
            raise KeyError(f"no Meko datapack is configured for the {pack} pack")
        return self._datapacks[pack]


def to_hit(pack: Pack, found: FoundMemory) -> MemoryHit:
    trust = found.metadata.get("trust")
    return MemoryHit(
        memory_id=found.id,
        pack=pack,
        text=found.memory,
        score=found.score,
        trust=Trust(trust) if isinstance(trust, str) and trust in Trust else None,
        account_id=text_field(found.metadata, "account_id"),
        case_file=text_field(found.metadata, "case_file"),
    )


def text_field(metadata: Mapping[str, JsonValue], name: str) -> str | None:
    value = metadata.get(name)
    return value if isinstance(value, str) else None

from __future__ import annotations

import asyncio
import base64
from collections import Counter
from collections.abc import Awaitable, Callable, Mapping, Sequence
from dataclasses import dataclass
from typing import Protocol, Self

import httpx2
from pydantic import BaseModel, ConfigDict, Field, JsonValue

from deja.cases import CASE_FILE_TYPE, Filing, content_hash
from deja.meko.client import Conversation, DatapackSummary, MekoError
from deja.meko.retry import DEFAULT_RETRY, RetryPolicy, call_with_retry
from deja.support.catalogue import FIXES, Fix
from deja.support.knowledge import runbook_document

BANK_DATAPACK = "deja-bank"
BANK_AGENT_ID = "deja:bank"
RUNBOOK_MIN_SCORE = 0.01
RUNBOOK_CANDIDATES = 3
RUNBOOK_TYPE = "text/markdown"
HEAD_BYTES = 3072
INDEX_POLL_SECONDS = 2.0
INDEX_POLL_ATTEMPTS = 60
INDEXED = "completed"
NOT_INDEXED = frozenset({"failed", "abandoned", "oversized"})
UPLOAD_TIMEOUT_SECONDS = 60.0

Uploader = Callable[[str, Mapping[str, str], str, bytes, str], Awaitable[None]]


class Payload(BaseModel):
    model_config = ConfigDict(frozen=True, extra="ignore")


class UploadSlot(Payload):
    key: str
    already_uploaded: bool = False
    url: str | None = None
    fields: dict[str, str] = Field(default_factory=dict)


class DocumentStatus(Payload):
    state: str
    message: str = ""


class KnowledgeChunk(Payload):
    chunk_text: str
    document_id: str
    rerank_score: float | None = None


class KnowledgeResults(Payload):
    results: list[KnowledgeChunk] = Field(default_factory=list)


class StoredArtifact(Payload):
    content_hash: str


@dataclass(frozen=True, slots=True)
class RunbookHit:
    fix: Fix
    score: float
    document_id: str


class BankClient(Protocol):
    async def call(self, tool: str, **arguments: JsonValue) -> JsonValue: ...

    async def create_conversation(
        self, agent_id: str, title: str, datapack_id: str | None = None
    ) -> Conversation: ...

    async def list_datapacks(self, conversation_id: str) -> list[DatapackSummary]: ...

    async def create_datapack(self, name: str, conversation_id: str) -> DatapackSummary: ...


async def post_to_s3(
    url: str, fields: Mapping[str, str], filename: str, body: bytes, content_type: str
) -> None:
    async with httpx2.AsyncClient(timeout=UPLOAD_TIMEOUT_SECONDS) as http:
        response = await http.post(
            url, data=dict(fields), files={"file": (filename, body, content_type)}
        )
    if not response.is_success:
        raise MekoError(f"uploading {filename} to Meko failed with HTTP {response.status_code}")


class MekoBank:
    def __init__(
        self,
        client: BankClient,
        datapack_id: str,
        trace_conversation_id: str,
        *,
        fixes: Sequence[Fix] = FIXES,
        retry: RetryPolicy = DEFAULT_RETRY,
        min_score: float = RUNBOOK_MIN_SCORE,
    ) -> None:
        self._client = client
        self._datapack_id = datapack_id
        self._trace = trace_conversation_id
        self._retry = retry
        self._min_score = min_score
        self._documented = tuple(fix for fix in fixes if fix.runbook is not None)
        self._calls: Counter[str] = Counter()

    @classmethod
    async def open(
        cls,
        client: BankClient,
        *,
        fixes: Sequence[Fix] = FIXES,
        uploader: Uploader = post_to_s3,
        retry: RetryPolicy = DEFAULT_RETRY,
        poll_seconds: float = INDEX_POLL_SECONDS,
    ) -> Self:
        trace = await client.create_conversation(BANK_AGENT_ID, "Deja bank records")
        datapack = await bank_datapack(client, trace.id)
        bank = cls(client, datapack.datapack_id, trace.id, fixes=fixes, retry=retry)
        await bank.publish_runbooks(uploader, poll_seconds)
        return bank

    @property
    def datapack_id(self) -> str:
        return self._datapack_id

    @property
    def calls(self) -> Counter[str]:
        return self._calls

    async def publish_runbooks(
        self, uploader: Uploader = post_to_s3, poll_seconds: float = INDEX_POLL_SECONDS
    ) -> None:
        keys = [await self._publish(fix, uploader) for fix in self._documented]
        for key in keys:
            await self._wait_until_indexed(key, poll_seconds)

    async def search(self, text: str, limit: int = RUNBOOK_CANDIDATES) -> list[RunbookHit]:
        payload = await self._call(
            "knowledgebase_search",
            query=text,
            conversation_id=self._trace,
            datapack_id=self._datapack_id,
            limit=limit,
        )
        hits = [
            RunbookHit(fix, chunk.rerank_score or 0.0, chunk.document_id)
            for chunk in KnowledgeResults.model_validate(payload).results
            if (fix := self._runbook_in(chunk.chunk_text)) is not None
        ]
        return sorted(hits, key=lambda hit: hit.score, reverse=True)

    async def match(self, text: str) -> Fix | None:
        hits = await self.search(text)
        return hits[0].fix if hits and hits[0].score >= self._min_score else None

    async def file(self, filing: Filing) -> str:
        document = filing.document()
        expected = content_hash(document)
        payload = await self._call(
            "artifact_put",
            filename=filing.filename,
            content_base64=base64.b64encode(document).decode("ascii"),
            content_type=CASE_FILE_TYPE,
            conversation_id=self._trace,
            datapack_id=self._datapack_id,
        )
        stored = StoredArtifact.model_validate(payload)
        if stored.content_hash != expected:
            raise MekoError(
                f"Meko stored {filing.filename} as {stored.content_hash}, expected {expected}"
            )
        return expected

    async def _publish(self, fix: Fix, uploader: Uploader) -> str:
        document = runbook_document(fix)
        filename = f"runbook-{fix.fix_id}.md"
        payload = await self._call(
            "knowledgebase_upload_document",
            filename=filename,
            size=len(document),
            content_hash=content_hash(document),
            content_head_base64=base64.b64encode(document[:HEAD_BYTES]).decode("ascii"),
            conversation_id=self._trace,
            datapack_id=self._datapack_id,
        )
        slot = UploadSlot.model_validate(payload)
        if not slot.already_uploaded:
            if slot.url is None:
                raise MekoError(f"Meko gave no upload address for {filename}")
            await uploader(slot.url, slot.fields, filename, document, RUNBOOK_TYPE)
        return slot.key

    async def _wait_until_indexed(self, key: str, poll_seconds: float) -> None:
        for _ in range(INDEX_POLL_ATTEMPTS):
            payload = await self._call(
                "knowledgebase_document_status",
                document_key=key,
                conversation_id=self._trace,
                datapack_id=self._datapack_id,
            )
            status = DocumentStatus.model_validate(payload)
            if status.state == INDEXED:
                return
            if status.state in NOT_INDEXED:
                raise MekoError(f"Meko could not index {key}: {status.message or status.state}")
            await asyncio.sleep(poll_seconds)
        raise MekoError(f"Meko did not finish indexing {key}")

    def _runbook_in(self, chunk_text: str) -> Fix | None:
        flattened = flatten(chunk_text)
        found = [fix for fix in self._documented if flatten(fix.runbook or "") in flattened]
        return found[0] if len(found) == 1 else None

    async def _call(self, tool: str, **arguments: JsonValue) -> JsonValue:
        return await call_with_retry(self._client, tool, self._calls, self._retry, **arguments)


async def bank_datapack(client: BankClient, conversation_id: str) -> DatapackSummary:
    for datapack in await client.list_datapacks(conversation_id):
        if datapack.datapack_name == BANK_DATAPACK:
            return datapack
    return await client.create_datapack(BANK_DATAPACK, conversation_id)


def flatten(text: str) -> str:
    return " ".join(text.split())

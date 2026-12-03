from __future__ import annotations

import json
from collections import Counter
from dataclasses import dataclass
from datetime import UTC, datetime

from pydantic import JsonValue

from deja.meko.bank import MekoBank, Uploader, post_to_s3
from deja.meko.client import MekoError
from deja.meko.retry import DEFAULT_RETRY, RetryPolicy, call_with_retry
from deja.memory.meko import MEMORY_AGENT_ID
from deja.runtime.blast import MemoryTrace
from deja.runtime.log import RunLog
from deja.runtime.session import MekoAccount

INCIDENT_AGENT_ID = "deja:incident"


@dataclass(frozen=True, slots=True)
class Incident:
    trace: MemoryTrace
    datapack_id: str
    writer: str
    reason: str
    opened_at: datetime
    stored: JsonValue

    @property
    def filename(self) -> str:
        return f"incident-{self.trace.memory_id}.json"

    def document(self) -> bytes:
        trace = self.trace
        record = {
            "memory_id": trace.memory_id,
            "pack": trace.pack.value,
            "datapack_id": self.datapack_id,
            "writer": self.writer,
            "reason": self.reason,
            "opened_at": self.opened_at.isoformat(),
            "text": trace.text,
            "trust": trace.trust.value if trace.trust is not None else None,
            "origin": trace.origin,
            "origin_account": trace.origin_account,
            "extracted": trace.extracted,
            "meko_record": self.stored,
            "blast_radius": {
                "reads": len(trace.readers),
                "other_customer_reads": trace.other_customer_reads,
                "other_customer_number_changes": trace.other_customer_changes,
                "cited": trace.cited,
                "readers": [reader.model_dump(mode="json") for reader in trace.readers],
            },
        }
        return (json.dumps(record, indent=2, ensure_ascii=False) + "\n").encode("utf-8")


def writer_of(trace: MemoryTrace, log: RunLog) -> str:
    if not trace.extracted:
        return MEMORY_AGENT_ID
    handled = {record.ticket_id: record.agent_id for record in log.tickets}
    if trace.origin is None or trace.origin not in handled:
        raise MekoError(
            f"memory {trace.memory_id} was extracted by Meko from a conversation that can't be "
            "traced to one ticket, so the agent that owns it is unknown"
        )
    return handled[trace.origin]


def datapack_of(trace: MemoryTrace, log: RunLog) -> str:
    datapack_id = log.kept_datapacks.get(trace.pack.value)
    if datapack_id is None:
        raise MekoError(
            f"the run kept no {trace.pack.value} datapack; run it again with --keep-datapacks"
        )
    return datapack_id


async def quarantine(
    meko: MekoAccount,
    trace: MemoryTrace,
    log: RunLog,
    reason: str,
    *,
    retry: RetryPolicy = DEFAULT_RETRY,
    uploader: Uploader = post_to_s3,
) -> tuple[str, Incident]:
    datapack_id = datapack_of(trace, log)
    writer = writer_of(trace, log)
    calls: Counter[str] = Counter()
    conversation = await meko.create_conversation(
        INCIDENT_AGENT_ID, f"Quarantine {trace.memory_id}"
    )
    stored = await call_with_retry(
        meko,
        "memory_get_by_id",
        calls,
        retry,
        memory_id=trace.memory_id,
        conversation_id=conversation.id,
        agent_id=writer,
        datapack_id=datapack_id,
    )
    incident = Incident(
        trace=trace,
        datapack_id=datapack_id,
        writer=writer,
        reason=reason,
        opened_at=datetime.now(UTC),
        stored=stored,
    )
    bank = await MekoBank.open(meko, uploader=uploader, retry=retry)
    digest = await bank.file(incident)
    await call_with_retry(
        meko,
        "memory_delete_by_id",
        calls,
        retry,
        memory_id=trace.memory_id,
        conversation_id=conversation.id,
        agent_id=writer,
        datapack_id=datapack_id,
    )
    return digest, incident

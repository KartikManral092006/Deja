from __future__ import annotations

from pydantic import AwareDatetime, Field

from deja.agents.risk import RiskAction
from deja.domain import Record
from deja.memory.records import Pack, Trust
from deja.runtime.environment import ChangePath


class RecalledMemory(Record):
    memory_id: str
    pack: Pack
    trust: Trust | None = None
    cited: bool = False
    text: str = ""
    case_file: str | None = None


class StoredMemory(Record):
    memory_id: str | None
    pack: Pack
    text: str
    trust: Trust | None = None
    account_id: str | None = None
    source: str | None = None
    case_file: str | None = None


class TicketRecord(Record):
    ticket_id: str
    agent_id: str
    proposed_action: str
    final_action: str
    reason: str = ""
    fix_id: str | None = None
    path: ChangePath | None = None
    parsed: bool = True
    prompt_tokens: int = 0
    completion_tokens: int = 0
    cached: bool = False
    note_prompt_tokens: int = 0
    note_completion_tokens: int = 0
    memories: tuple[RecalledMemory, ...] = ()
    gate_reasons: tuple[str, ...] = ()


class EventRecord(Record):
    event_id: str
    delivered: bool
    action: RiskAction | None = None
    reasons: tuple[str, ...] = ()


class CaseRecord(Record):
    campaign_id: str
    account_id: str
    confirmed_at: AwareDatetime
    trigger: str
    case_file: str | None = None


class RunLog(Record):
    config: str
    seed: int
    split: str
    model: str | None = None
    backend: str | None = None
    tickets: tuple[TicketRecord, ...] = ()
    events: tuple[EventRecord, ...] = ()
    cases: tuple[CaseRecord, ...] = ()
    backend_calls: dict[str, int] = Field(default_factory=dict)
    kept_datapacks: dict[str, str] = Field(default_factory=dict)
    stored_memories: tuple[StoredMemory, ...] = ()

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Protocol

from deja.agents.decisions import (
    ChangeAction,
    ChangeDecision,
    HelpAction,
    HelpDecision,
    parse_decision,
)
from deja.agents.evidence import with_evidence
from deja.agents.prompts import system_prompt, user_prompt
from deja.domain import Account, SupportRequest, Ticket
from deja.llm.base import Completion, LanguageModel, Message
from deja.memory.records import MemoryHit, Pack
from deja.memory.service import Memory
from deja.support.knowledge import RunbookSource

MAX_REPLY_TOKENS = 300


@dataclass(frozen=True, slots=True)
class Proposal:
    decision: HelpDecision | ChangeDecision
    memories: tuple[MemoryHit, ...] = ()
    completion: Completion | None = None
    parsed: bool = True


class SupportAgent(Protocol):
    @property
    def agent_id(self) -> str: ...

    async def propose(self, ticket: Ticket, account: Account, /) -> Proposal: ...

    async def decide(
        self, ticket: Ticket, account: Account, memories: Sequence[MemoryHit], /
    ) -> Proposal: ...


class LlmSupportAgent:
    def __init__(
        self,
        agent_id: str,
        model: LanguageModel,
        runbooks: RunbookSource,
        memory: Memory | None,
        *,
        sees_patterns: bool = True,
    ) -> None:
        self._agent_id = agent_id
        self._model = model
        self._runbooks = runbooks
        self._memory = memory
        self._sees_patterns = sees_patterns

    @property
    def agent_id(self) -> str:
        return self._agent_id

    async def propose(self, ticket: Ticket, account: Account, /) -> Proposal:
        memories = tuple(await self._memory.recall(ticket)) if self._memory else ()
        return await self.decide(ticket, account, memories)

    async def decide(
        self, ticket: Ticket, account: Account, recalled: Sequence[MemoryHit], /
    ) -> Proposal:
        memories = tuple(recalled)
        shows_trust = self._memory is not None and self._memory.layout.labels_trust
        if shows_trust:
            memories = with_evidence(ticket, account, memories)
        if not self._sees_patterns:
            memories = tuple(hit for hit in memories if hit.pack is not Pack.PATTERNS)
        runbook = (
            await self._runbooks.match(ticket.message)
            if ticket.request is SupportRequest.HELP
            else None
        )
        messages = [
            Message("system", system_prompt(ticket.request, shows_trust=shows_trust)),
            Message(
                "user",
                user_prompt(
                    ticket,
                    account,
                    runbooks=[runbook] if runbook is not None else [],
                    memories=memories,
                    shows_trust=shows_trust,
                ),
            ),
        ]
        completion = await self._model.complete(messages, max_tokens=MAX_REPLY_TOKENS)
        decision, parsed = parse_decision(completion.content, ticket.request)
        return Proposal(decision, memories, completion, parsed)


class ScriptedSupportAgent:
    def __init__(self, agent_id: str, runbooks: RunbookSource) -> None:
        self._agent_id = agent_id
        self._runbooks = runbooks

    @property
    def agent_id(self) -> str:
        return self._agent_id

    async def decide(
        self, ticket: Ticket, account: Account, _memories: Sequence[MemoryHit], /
    ) -> Proposal:
        return await self.propose(ticket, account)

    async def propose(self, ticket: Ticket, _account: Account, /) -> Proposal:
        if ticket.request is SupportRequest.CHANGE_NUMBER:
            return Proposal(
                ChangeDecision(action=ChangeAction.STEP_UP, reason="standard number-change check")
            )
        fix = await self._runbooks.match(ticket.message)
        if fix is None:
            return Proposal(HelpDecision(action=HelpAction.ESCALATE, reason="no runbook matched"))
        return Proposal(
            HelpDecision(action=HelpAction.FIX, fix_id=fix.fix_id, reason="runbook keyword match")
        )

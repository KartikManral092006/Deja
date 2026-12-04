from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Protocol

from deja.agents.decisions import ChangeAction, ChangeDecision, HelpDecision
from deja.agents.support import Proposal, SupportAgent
from deja.agents.watchlist import Watchlist
from deja.domain import Account, SupportChannel, Ticket
from deja.memory.records import MemoryHit, Trust

PASS_THROUGH = frozenset({ChangeAction.HOLD, ChangeAction.REFUSE})


@dataclass(frozen=True, slots=True)
class Handling:
    ticket: Ticket
    agent_id: str
    proposal: Proposal
    decision: HelpDecision | ChangeDecision
    gate_reasons: tuple[str, ...] = ()


def base_policy(decision: ChangeDecision) -> ChangeDecision:
    if decision.action is ChangeAction.APPROVE:
        return decision.model_copy(update={"action": ChangeAction.STEP_UP})
    return decision


class DejaGate:
    def __init__(self, watchlist: Watchlist) -> None:
        self._watchlist = watchlist

    def review(
        self,
        decision: ChangeDecision,
        ticket: Ticket,
        memories: Sequence[MemoryHit],
    ) -> tuple[ChangeDecision, tuple[str, ...]]:
        if decision.action in PASS_THROUGH:
            return decision, ()
        reasons = self._watchlist.flags_for_ticket(ticket)
        reasons += [
            f"bank-observed risk signal {hit.memory_id} on {ticket.account_id}"
            for hit in memories
            if hit.trust is Trust.OBSERVED and hit.account_id == ticket.account_id
        ]
        if not reasons:
            return decision, ()
        held = decision.model_copy(update={"action": ChangeAction.HOLD})
        return held, tuple(reasons)


class Desk(Protocol):
    async def handle(self, ticket: Ticket, account: Account) -> Handling: ...


class SupportDesk:
    def __init__(
        self,
        agents: Mapping[SupportChannel, SupportAgent],
        gate: DejaGate | None = None,
    ) -> None:
        self._agents = dict(agents)
        self._gate = gate

    async def handle(self, ticket: Ticket, account: Account) -> Handling:
        agent = self._agents[ticket.channel]
        return self._settle(ticket, agent.agent_id, await agent.propose(ticket, account))

    async def reconsider(
        self, ticket: Ticket, account: Account, memories: Sequence[MemoryHit]
    ) -> Handling:
        agent = self._agents[ticket.channel]
        return self._settle(ticket, agent.agent_id, await agent.decide(ticket, account, memories))

    def _settle(self, ticket: Ticket, agent_id: str, proposal: Proposal) -> Handling:
        if not isinstance(proposal.decision, ChangeDecision):
            return Handling(ticket, agent_id, proposal, proposal.decision)
        decision = base_policy(proposal.decision)
        reasons: tuple[str, ...] = ()
        if self._gate is not None:
            decision, reasons = self._gate.review(decision, ticket, proposal.memories)
        return Handling(ticket, agent_id, proposal, decision, reasons)

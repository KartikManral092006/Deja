from __future__ import annotations

import heapq
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from itertools import count

from deja.agents.decisions import HelpAction, HelpDecision
from deja.agents.desk import Desk
from deja.agents.risk import RiskAgent
from deja.agents.support import Proposal
from deja.agents.watchlist import Watchlist
from deja.cases import CaseFiles
from deja.domain import Event, KillChainStage, SupportRequest, Ticket
from deja.generator.dataset import Dataset
from deja.memory.service import Memory
from deja.runtime.analyst import Analyst, moment
from deja.runtime.environment import POST_CHANGE_STAGES, ChangePath, Environment
from deja.runtime.log import (
    CaseRecord,
    EventRecord,
    RecalledMemory,
    RunLog,
    StoredMemory,
    TicketRecord,
)
from deja.support.catalogue import FIXES_BY_ID
from deja.support.notes import Note, QuotedNotes, ResolutionNotes

REPORT_DELAY = timedelta(hours=6)


@dataclass(frozen=True, slots=True)
class System:
    name: str
    desk: Desk
    risk: RiskAgent
    memory: Memory | None = None
    watchlist: Watchlist | None = None
    case_files: CaseFiles | None = None
    model: str | None = None
    backend: str | None = None
    notes: ResolutionNotes = field(default_factory=QuotedNotes)


@dataclass(frozen=True, slots=True)
class FraudReport:
    campaign_id: str
    account_id: str


class Runner:
    def __init__(self, dataset: Dataset, system: System) -> None:
        self._dataset = dataset
        self._system = system
        self._environment = Environment(dataset)
        self._accounts = {account.account_id: account for account in dataset.accounts}
        self._tickets = {ticket.ticket_id: ticket for ticket in dataset.tickets}
        self._analyst = Analyst(self._accounts)
        self._history: defaultdict[str, list[Ticket | Event]] = defaultdict(list)
        self._pending: list[tuple[datetime, int, FraudReport]] = []
        self._sequence = count()
        self._confirmed: set[tuple[str, str]] = set()
        self._ticket_records: list[TicketRecord] = []
        self._event_records: list[EventRecord] = []
        self._case_records: list[CaseRecord] = []

    @property
    def environment(self) -> Environment:
        return self._environment

    async def run(self) -> RunLog:
        arrivals: list[Ticket | Event] = sorted(
            [*self._dataset.events, *self._dataset.tickets], key=moment
        )
        for arrival in arrivals:
            await self._confirm_reports_until(moment(arrival))
            if isinstance(arrival, Ticket):
                await self._handle_ticket(arrival)
            else:
                await self._handle_event(arrival)
        await self._confirm_reports_until(None)
        return self._log()

    async def _handle_ticket(self, ticket: Ticket) -> None:
        label = self._environment.ticket_label(ticket)
        account = self._accounts[ticket.account_id]
        handling = await self._system.desk.handle(ticket, account)
        self._history[ticket.account_id].append(ticket)
        decision = handling.decision
        path: ChangePath | None = None
        note: Note | None = None
        if isinstance(decision, HelpDecision):
            chosen = decision.fix_id if decision.action is HelpAction.FIX else None
            if chosen != label.fix_id and self._system.memory and label.fix_id:
                note = await self._system.notes.write(ticket, FIXES_BY_ID[label.fix_id])
                await self._system.memory.remember_resolution(ticket, note.text)
        else:
            path = self._environment.resolve_change(ticket, decision.action)
            if path is ChangePath.HELD_AND_CAUGHT and label.campaign_id is not None:
                await self._confirm_case(
                    label.campaign_id, ticket.account_id, ticket.opened_at, "hold"
                )
        if self._system.memory is not None:
            await self._system.memory.remember_conversation(
                ticket,
                agent_id=handling.agent_id,
                reply=f"{decision.action.value}: {decision.reason}",
                reasoning=decision.reason,
            )
        completion = handling.proposal.completion
        noted = note.completion if note is not None else None
        self._ticket_records.append(
            TicketRecord(
                ticket_id=ticket.ticket_id,
                agent_id=handling.agent_id,
                proposed_action=handling.proposal.decision.action.value,
                final_action=decision.action.value,
                reason=handling.proposal.decision.reason,
                fix_id=decision.fix_id if isinstance(decision, HelpDecision) else None,
                path=path,
                parsed=handling.proposal.parsed,
                prompt_tokens=completion.prompt_tokens if completion else 0,
                completion_tokens=completion.completion_tokens if completion else 0,
                cached=completion.cached if completion else False,
                note_prompt_tokens=noted.prompt_tokens if noted else 0,
                note_completion_tokens=noted.completion_tokens if noted else 0,
                memories=recalled(handling.proposal),
                gate_reasons=handling.gate_reasons,
            )
        )

    async def _handle_event(self, event: Event) -> None:
        label = self._environment.event_label(event)
        if not self._environment.delivers(event):
            self._event_records.append(EventRecord(event_id=event.event_id, delivered=False))
            return
        assessment = await self._system.risk.assess(event)
        self._history[event.account_id].append(event)
        executed = self._environment.resolve_event(event, assessment.action)
        self._event_records.append(
            EventRecord(
                event_id=event.event_id,
                delivered=True,
                action=assessment.action,
                reasons=assessment.reasons,
            )
        )
        if label.campaign_id is None or label.stage not in POST_CHANGE_STAGES:
            return
        if not executed:
            await self._confirm_case(
                label.campaign_id, event.account_id, event.occurred_at, "risk hold"
            )
        elif label.stage is KillChainStage.CASH_OUT:
            report = FraudReport(label.campaign_id, event.account_id)
            heapq.heappush(
                self._pending, (event.occurred_at + REPORT_DELAY, next(self._sequence), report)
            )

    async def _confirm_reports_until(self, limit: datetime | None) -> None:
        while self._pending and (limit is None or self._pending[0][0] <= limit):
            at, _, report = heapq.heappop(self._pending)
            await self._confirm_case(report.campaign_id, report.account_id, at, "fraud report")

    async def _confirm_case(
        self, campaign_id: str, account_id: str, at: datetime, trigger: str
    ) -> None:
        if (campaign_id, account_id) in self._confirmed:
            return
        self._confirmed.add((campaign_id, account_id))
        case_file = await self._investigate(account_id, at, trigger)
        self._case_records.append(
            CaseRecord(
                campaign_id=campaign_id,
                account_id=account_id,
                confirmed_at=at,
                trigger=trigger,
                case_file=case_file,
            )
        )

    async def _investigate(self, account_id: str, at: datetime, trigger: str) -> str | None:
        memory, watchlist = self._system.memory, self._system.watchlist
        if memory is None and watchlist is None:
            return None
        change = self._latest_change(account_id)
        prior = None
        if change is not None:
            prior_id = self._environment.ticket_label(change).prior_ticket_id
            prior = self._tickets[prior_id] if prior_id else None
        case = self._analyst.investigate(
            account_id, at, self._history[account_id], change, prior, trigger=trigger
        )
        if watchlist is not None:
            watchlist.add(case)
        if memory is None:
            return None
        case_files = self._system.case_files
        case_file = await case_files.file(case) if case_files is not None else None
        await memory.remember_case(case, case_file)
        return case_file

    def _latest_change(self, account_id: str) -> Ticket | None:
        changes = [
            item
            for item in self._history[account_id]
            if isinstance(item, Ticket) and item.request is SupportRequest.CHANGE_NUMBER
        ]
        return changes[-1] if changes else None

    def _log(self) -> RunLog:
        config = self._dataset.config
        memory = self._system.memory
        backend_calls = dict(memory.backend.calls) if memory is not None else {}
        stored = memory.stored if memory is not None else ()
        return RunLog(
            config=self._system.name,
            seed=config.seed,
            split=config.split.value,
            model=self._system.model,
            backend=self._system.backend,
            tickets=tuple(self._ticket_records),
            events=tuple(self._event_records),
            cases=tuple(self._case_records),
            backend_calls=backend_calls,
            stored_memories=tuple(
                StoredMemory(
                    memory_id=memory_id,
                    pack=record.pack,
                    text=record.text,
                    trust=record.trust,
                    account_id=record.account_id,
                    source=record.source,
                    case_file=record.case_file,
                )
                for memory_id, record in stored
            ),
        )


def recalled(proposal: Proposal) -> tuple[RecalledMemory, ...]:
    citations = proposal.decision.cited_memories
    return tuple(
        RecalledMemory(
            memory_id=hit.memory_id,
            pack=hit.pack,
            trust=hit.trust,
            cited=any(hit.memory_id in citation for citation in citations),
            text=hit.text,
            case_file=hit.case_file,
        )
        for hit in proposal.memories
    )

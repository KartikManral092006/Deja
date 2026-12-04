from __future__ import annotations

from deja.cases import CaseReport
from deja.domain import Ticket
from deja.memory.backend import MemoryBackend
from deja.memory.layout import MemoryLayout, Scope
from deja.memory.records import MemoryHit, MemoryRecord, Pack, Trust

RECALL_BUDGET = 6
SEARCH_DEPTH = 8
FILE_QUERY = (
    "Bank observations about account {account_id}: logins from devices it has never used "
    "and activity from watchlisted networks"
)


class Memory:
    def __init__(self, backend: MemoryBackend, layout: MemoryLayout) -> None:
        self._backend = backend
        self._layout = layout
        self._stored: list[tuple[str | None, MemoryRecord]] = []

    @property
    def layout(self) -> MemoryLayout:
        return self._layout

    @property
    def backend(self) -> MemoryBackend:
        return self._backend

    @property
    def stored(self) -> tuple[tuple[str | None, MemoryRecord], ...]:
        return tuple(self._stored)

    async def recall(self, ticket: Ticket) -> list[MemoryHit]:
        reads = self._layout.reads(ticket.request)
        per_read = max(1, RECALL_BUDGET // len(reads))
        hits: list[MemoryHit] = []
        for pack, scope in reads:
            found = await self._read(pack, scope, ticket)
            hits += [hit for hit in found if scope.admits(hit, ticket.account_id)][:per_read]
        return sorted(hits, key=lambda hit: hit.score, reverse=True)

    async def _read(self, pack: Pack, scope: Scope, ticket: Ticket) -> list[MemoryHit]:
        if scope is Scope.ACCOUNT_FILE:
            return await self._backend.search(
                pack,
                FILE_QUERY.format(account_id=ticket.account_id),
                SEARCH_DEPTH,
                account_file=ticket.account_id,
            )
        return await self._backend.search(
            pack, f"{ticket.account_id} {ticket.message}", SEARCH_DEPTH
        )

    async def remember_conversation(
        self,
        ticket: Ticket,
        *,
        agent_id: str,
        reply: str,
        reasoning: str,
    ) -> None:
        await self._backend.record_conversation(
            self._layout.transcripts,
            agent_id=agent_id,
            title=f"{ticket.ticket_id} · {ticket.account_id} · {ticket.channel.value}",
            customer_text=ticket.message,
            reply=reply,
            reasoning=reasoning,
            source=ticket.ticket_id,
        )
        if self._layout.claims is not None:
            await self._store(
                MemoryRecord(
                    pack=self._layout.claims,
                    text=(
                        f"Account {ticket.account_id}, ticket {ticket.ticket_id} "
                        f"({ticket.channel.value}): the customer said: {ticket.message}"
                    ),
                    trust=self._trust(Trust.CLAIM),
                    account_id=ticket.account_id,
                    source=ticket.ticket_id,
                )
            )

    async def remember_resolution(self, ticket: Ticket, note: str) -> None:
        await self._store(
            MemoryRecord(
                pack=self._layout.observations,
                text=note,
                trust=self._trust(Trust.OBSERVED),
                source=ticket.ticket_id,
            )
        )

    async def remember_signal(self, account_id: str, text: str, source: str) -> None:
        await self._store(
            MemoryRecord(
                pack=self._layout.observations,
                text=text,
                trust=self._trust(Trust.OBSERVED),
                account_id=account_id,
                source=source,
                filed=True,
            )
        )

    async def remember_case(self, case: CaseReport, case_file: str | None = None) -> None:
        await self._store(
            MemoryRecord(
                pack=self._layout.patterns,
                text=case.text,
                trust=self._trust(Trust.CONFIRMED),
                account_id=case.account_id,
                source=case.source,
                case_file=case_file,
            )
        )

    async def _store(self, record: MemoryRecord) -> None:
        memory_id = await self._backend.add(record)
        self._stored.append((memory_id, record))

    def _trust(self, trust: Trust) -> Trust | None:
        return trust if self._layout.labels_trust else None

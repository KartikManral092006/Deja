from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime, timedelta
from enum import StrEnum

from deja.agents.watchlist import Watchlist
from deja.domain import Account, Event, EventType, network_prefix
from deja.generator.timeline import IST
from deja.memory.service import Memory

LARGE_TRANSFER_INR = 50_000
COOLING_PERIOD = timedelta(hours=24)
LOGIN_EVENTS = frozenset({EventType.LOGIN, EventType.LOGIN_FAILED})
BLOCKABLE_EVENTS = frozenset({EventType.LOGIN, EventType.PAYEE_ADDED, EventType.TRANSFER})


class RiskAction(StrEnum):
    ALLOW = "allow"
    HOLD = "hold"


@dataclass(frozen=True, slots=True)
class Assessment:
    action: RiskAction
    reasons: tuple[str, ...] = ()


class RiskAgent:
    def __init__(
        self,
        accounts: Mapping[str, Account],
        memory: Memory | None = None,
        watchlist: Watchlist | None = None,
    ) -> None:
        self._accounts = accounts
        self._memory = memory
        self._watchlist = watchlist
        self._payees_added: dict[tuple[str, str], datetime] = {}

    async def assess(self, event: Event) -> Assessment:
        account = self._accounts[event.account_id]
        reasons: list[str] = []
        if self._watchlist is not None:
            reasons += self._watchlist.strong_flags_for_event(event)
        if event.event_type is EventType.PAYEE_ADDED and event.payee_id is not None:
            self._payees_added[(event.account_id, event.payee_id)] = event.occurred_at
        if self._is_large_transfer_to_new_payee(event):
            reasons.append("large transfer to a payee added in the last 24 hours")
        if self._memory is not None:
            await self._observe(self._memory, event, account)
        if reasons and event.event_type in BLOCKABLE_EVENTS:
            return Assessment(RiskAction.HOLD, tuple(reasons))
        return Assessment(RiskAction.ALLOW, tuple(reasons))

    def _is_large_transfer_to_new_payee(self, event: Event) -> bool:
        if event.event_type is not EventType.TRANSFER or event.payee_id is None:
            return False
        added_at = self._payees_added.get((event.account_id, event.payee_id))
        recent = added_at is not None and event.occurred_at - added_at < COOLING_PERIOD
        return recent and (event.amount_inr or 0) >= LARGE_TRANSFER_INR

    async def _observe(self, memory: Memory, event: Event, account: Account) -> None:
        notes: list[str] = []
        if event.event_type in LOGIN_EVENTS and event.device_id not in account.known_devices:
            kind = "failed login" if event.event_type is EventType.LOGIN_FAILED else "login"
            notes.append(f"a {kind} from a device it has never used ({event.device_id})")
        if self._watchlist is not None and (flag := self._watchlist.network_flag_for_event(event)):
            notes.append(f"activity from a watchlisted network ({flag})")
        for note in notes:
            await memory.remember_signal(
                account.account_id,
                signal_text(account.account_id, note, event),
                event.event_id,
            )


def signal_text(account_id: str, note: str, event: Event) -> str:
    moment = event.occurred_at.astimezone(IST)
    return (
        f"Bank observation: account {account_id} had {note} on IP range "
        f"{network_prefix(event.ip_address)} in {event.city} at {moment:%d %b %H:%M} IST."
    )

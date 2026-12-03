from __future__ import annotations

from collections.abc import Mapping, Sequence
from datetime import datetime, timedelta

from deja.cases import CaseReport
from deja.domain import Account, Event, EventType, SupportChannel, Ticket, network_prefix

CASE_WINDOW = timedelta(days=10)
NEW_ACTIVITY = frozenset({EventType.LOGIN, EventType.LOGIN_FAILED, EventType.PAYEE_ADDED})


class Analyst:
    def __init__(self, accounts: Mapping[str, Account]) -> None:
        self._accounts = accounts

    def investigate(
        self,
        account_id: str,
        at: datetime,
        history: Sequence[Ticket | Event],
        change: Ticket | None,
        prior: Ticket | None,
        *,
        trigger: str,
    ) -> CaseReport:
        account = self._accounts[account_id]
        recent = [item for item in history if at - CASE_WINDOW <= moment(item) <= at]
        events = [item for item in recent if isinstance(item, Event)]
        unknown = [
            event
            for event in events
            if event.event_type in NEW_ACTIVITY and event.device_id not in account.known_devices
        ]
        devices = frozenset(event.device_id for event in unknown)
        networks = frozenset(network_prefix(event.ip_address) for event in unknown)
        payees = frozenset(
            event.payee_id
            for event in unknown
            if event.event_type is EventType.PAYEE_ADDED and event.payee_id is not None
        )
        numbers: set[str] = set()
        details: list[str] = []
        if change is not None:
            numbers |= {number for number in (change.new_number,) if number is not None}
            if change.caller_number and change.caller_number != account.registered_number:
                numbers.add(change.caller_number)
        if numbers:
            details.append(f"numbers {', '.join(sorted(numbers))}")
        if devices:
            details.append(f"devices never used by the account {', '.join(sorted(devices))}")
        if networks:
            details.append(f"IP ranges {', '.join(f'{prefix}.' for prefix in sorted(networks))}")
        if payees:
            details.append(f"new payees {', '.join(sorted(payees))}")
        lines = [
            f"Confirmed scam signature on {account_id}: {'; '.join(details) or 'no indicators'}."
        ]
        if change is not None:
            lines.append(describe_change(change, account))
        if prior is not None:
            lines.append(f'Earlier, over {prior.channel.value}, they said: "{prior.message}"')
        return CaseReport(
            account_id=account_id,
            source=change.ticket_id if change is not None else account_id,
            text=" ".join(lines),
            numbers=frozenset(numbers),
            devices=devices,
            networks=networks,
            payees=payees,
            confirmed_at=at,
            trigger=trigger,
        )


def describe_change(change: Ticket, account: Account) -> str:
    if change.channel is SupportChannel.PHONE:
        registered = change.caller_number == account.registered_number
        contact = f"calling from {change.caller_number}" + (
            " (the registered number)" if registered else ""
        )
    else:
        contact = f"chatting from device {change.device_id} in {change.city}"
    return (
        f"The caller asked {change.channel.value} support to change the registered number, "
        f'{contact}. Their words: "{change.message}"'
    )


def moment(item: Ticket | Event) -> datetime:
    return item.opened_at if isinstance(item, Ticket) else item.occurred_at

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
        lines = [f"Analyst-confirmed account takeover attempt on {account_id}."]
        if change is not None:
            lines.append(describe_change(change, account))
            numbers |= {number for number in (change.new_number,) if number is not None}
            if change.caller_number and change.caller_number != account.registered_number:
                numbers.add(change.caller_number)
        if prior is not None:
            lines.append(f'Earlier, over {prior.channel.value}, they said: "{prior.message}"')
        if devices:
            lines.append(f"Devices the account had never used: {', '.join(sorted(devices))}.")
        if networks:
            lines.append(f"IP ranges: {', '.join(sorted(networks))}.")
        if payees:
            lines.append(f"New payees: {', '.join(sorted(payees))}.")
        return CaseReport(
            account_id=account_id,
            source=change.ticket_id if change is not None else account_id,
            text=" ".join(lines),
            numbers=frozenset(numbers),
            devices=devices,
            networks=networks,
            payees=payees,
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
        f"The caller asked {change.channel.value} support to change the registered number to "
        f'{change.new_number}, {contact}. They said: "{change.message}"'
    )


def moment(item: Ticket | Event) -> datetime:
    return item.opened_at if isinstance(item, Ticket) else item.occurred_at

from __future__ import annotations

from collections.abc import Sequence

from deja.domain import Account, Ticket, network_prefix
from deja.memory.records import MemoryHit, Trust


def request_indicators(ticket: Ticket, account: Account) -> dict[str, str]:
    indicators: dict[str, str] = {}
    if ticket.new_number is not None:
        indicators[ticket.new_number] = f"number {ticket.new_number}"
    if ticket.caller_number is not None and ticket.caller_number != account.registered_number:
        indicators[ticket.caller_number] = f"number {ticket.caller_number}"
    if ticket.device_id is not None and ticket.device_id not in account.known_devices:
        indicators[ticket.device_id] = f"device {ticket.device_id}"
    if ticket.ip_address is not None:
        prefix = network_prefix(ticket.ip_address)
        indicators[f"{prefix}."] = f"IP range {prefix}"
    return indicators


def shared_indicators(ticket: Ticket, account: Account, pattern_text: str) -> list[str]:
    return [
        description
        for needle, description in request_indicators(ticket, account).items()
        if needle in pattern_text
    ]


def with_evidence(
    ticket: Ticket, account: Account, memories: Sequence[MemoryHit]
) -> tuple[MemoryHit, ...]:
    return tuple(
        hit
        for hit in memories
        if hit.trust is not Trust.CONFIRMED or shared_indicators(ticket, account, hit.text)
    )

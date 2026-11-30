from __future__ import annotations

from dataclasses import dataclass, field

from deja.cases import CaseReport
from deja.domain import Event, Ticket, network_prefix


@dataclass(slots=True)
class Watchlist:
    numbers: set[str] = field(default_factory=set)
    devices: set[str] = field(default_factory=set)
    networks: set[str] = field(default_factory=set)
    payees: set[str] = field(default_factory=set)

    def add(self, case: CaseReport) -> None:
        self.numbers |= case.numbers
        self.devices |= case.devices
        self.networks |= case.networks
        self.payees |= case.payees

    def strong_flags_for_event(self, event: Event) -> list[str]:
        flags = []
        if event.device_id in self.devices:
            flags.append(f"device {event.device_id} is on the watchlist")
        if event.payee_id is not None and event.payee_id in self.payees:
            flags.append(f"payee {event.payee_id} is on the watchlist")
        return flags

    def network_flag_for_event(self, event: Event) -> str | None:
        prefix = network_prefix(event.ip_address)
        return f"IP range {prefix} is on the watchlist" if prefix in self.networks else None

    def flags_for_ticket(self, ticket: Ticket) -> list[str]:
        flags = [
            f"number {number} is on the watchlist"
            for number in (ticket.caller_number, ticket.new_number)
            if number is not None and number in self.numbers
        ]
        if ticket.device_id is not None and ticket.device_id in self.devices:
            flags.append(f"device {ticket.device_id} is on the watchlist")
        return flags

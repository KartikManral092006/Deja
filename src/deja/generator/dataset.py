from __future__ import annotations

from collections.abc import Sequence
from typing import Self

from pydantic import model_validator

from deja.domain import Account, Event, Label, Record, SupportRequest, Ticket, TicketLabel
from deja.generator.config import GeneratorConfig


class Dataset(Record):
    config: GeneratorConfig
    accounts: tuple[Account, ...]
    events: tuple[Event, ...]
    labels: tuple[Label, ...]
    tickets: tuple[Ticket, ...]
    ticket_labels: tuple[TicketLabel, ...]

    @model_validator(mode="after")
    def _check_consistency(self) -> Self:
        event_ids = [event.event_id for event in self.events]
        ticket_ids = [ticket.ticket_id for ticket in self.tickets]
        require_aligned("events", event_ids, [label.event_id for label in self.labels])
        require_aligned("tickets", ticket_ids, [label.ticket_id for label in self.ticket_labels])

        start, end = self.config.start, self.config.end
        moments = [event.occurred_at for event in self.events]
        moments += [ticket.opened_at for ticket in self.tickets]
        if moments and not (start <= min(moments) and max(moments) < end):
            raise ValueError(f"every record must fall between {start} and {end}")

        known_accounts = {account.account_id for account in self.accounts}
        referenced = {event.account_id for event in self.events} | {
            ticket.account_id for ticket in self.tickets
        }
        if unknown := referenced - known_accounts:
            raise ValueError(f"records reference unknown accounts: {sorted(unknown)[:5]}")

        seen: set[str] = set()
        for ticket, label in zip(self.tickets, self.ticket_labels, strict=True):
            is_help = ticket.request is SupportRequest.HELP
            if is_help != (label.fix_id is not None):
                raise ValueError(f"{ticket.ticket_id}: fix_id is required exactly for help")
            if is_help == (label.step_up_passes is not None):
                raise ValueError(f"{ticket.ticket_id}: step_up_passes is for number changes only")
            if label.prior_ticket_id is not None and label.prior_ticket_id not in seen:
                raise ValueError(f"{ticket.ticket_id}: prior ticket must come earlier")
            seen.add(ticket.ticket_id)
        return self


def require_aligned(kind: str, record_ids: Sequence[str], label_ids: Sequence[str]) -> None:
    if list(record_ids) != list(label_ids):
        raise ValueError(f"{kind} and their labels must list the same ids in the same order")
    if len(set(record_ids)) != len(record_ids):
        raise ValueError(f"{kind} ids must be unique")

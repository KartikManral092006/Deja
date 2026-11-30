from __future__ import annotations

from collections.abc import Iterator

from deja.domain import Event, Label, Ticket, TicketLabel
from deja.generator import Dataset


def event_pairs(dataset: Dataset) -> Iterator[tuple[Event, Label]]:
    return zip(dataset.events, dataset.labels, strict=True)


def ticket_pairs(dataset: Dataset) -> Iterator[tuple[Ticket, TicketLabel]]:
    return zip(dataset.tickets, dataset.ticket_labels, strict=True)

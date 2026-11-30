from __future__ import annotations

from typing import Self

from pydantic import model_validator

from deja.domain import Account, Event, Label, Record
from deja.generator.config import GeneratorConfig


class Dataset(Record):
    config: GeneratorConfig
    accounts: tuple[Account, ...]
    events: tuple[Event, ...]
    labels: tuple[Label, ...]

    @model_validator(mode="after")
    def _check_alignment(self) -> Self:
        event_ids = [event.event_id for event in self.events]
        label_ids = [label.event_id for label in self.labels]
        if event_ids != label_ids:
            raise ValueError("labels must list the same event ids, in the same order, as events")
        if len(set(event_ids)) != len(event_ids):
            raise ValueError("event ids must be unique")
        known_accounts = {account.account_id for account in self.accounts}
        unknown = {event.account_id for event in self.events} - known_accounts
        if unknown:
            raise ValueError(f"events reference unknown accounts: {sorted(unknown)[:5]}")
        return self

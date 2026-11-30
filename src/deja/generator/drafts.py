from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Self

from deja.domain import Event, EventType, KillChainStage, Label, LookalikeKind, Scenario


@dataclass(frozen=True, slots=True)
class Truth:
    scenario: Scenario
    campaign_id: str | None = None
    stage: KillChainStage | None = None
    lookalike: LookalikeKind | None = None


BASELINE = Truth(Scenario.BASELINE)


@dataclass(frozen=True, slots=True)
class Footprint:
    device_id: str
    ip_address: str
    city: str


@dataclass(frozen=True, slots=True)
class DraftEvent:
    occurred_at: datetime
    account_id: str
    event_type: EventType
    footprint: Footprint
    truth: Truth
    payee_id: str | None = None
    amount_inr: int | None = None

    def to_event(self, event_id: str) -> Event:
        return Event(
            event_id=event_id,
            occurred_at=self.occurred_at,
            account_id=self.account_id,
            channel=self.event_type.channel,
            event_type=self.event_type,
            device_id=self.footprint.device_id,
            ip_address=self.footprint.ip_address,
            city=self.footprint.city,
            payee_id=self.payee_id,
            amount_inr=self.amount_inr,
        )

    def to_label(self, event_id: str) -> Label:
        return Label(
            event_id=event_id,
            is_fraud=self.truth.scenario.is_fraud,
            scenario=self.truth.scenario,
            campaign_id=self.truth.campaign_id,
            stage=self.truth.stage,
            lookalike=self.truth.lookalike,
        )


@dataclass(slots=True)
class Session:
    account_id: str
    footprint: Footprint
    clock: datetime
    events: list[DraftEvent] = field(default_factory=list)

    def record(
        self,
        event_type: EventType,
        truth: Truth,
        *,
        after: timedelta = timedelta(0),
        payee_id: str | None = None,
        amount_inr: int | None = None,
    ) -> Self:
        self.clock += after
        self.events.append(
            DraftEvent(
                occurred_at=self.clock,
                account_id=self.account_id,
                event_type=event_type,
                footprint=self.footprint,
                truth=truth,
                payee_id=payee_id,
                amount_inr=amount_inr,
            )
        )
        return self

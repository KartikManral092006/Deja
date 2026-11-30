from __future__ import annotations

from enum import StrEnum
from typing import Self

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, model_validator


class Channel(StrEnum):
    LOGIN = "login"
    ACCOUNT_CHANGE = "account_change"
    PAYMENT = "payment"


class EventType(StrEnum):
    LOGIN = "login"
    PASSWORD_RESET = "password_reset"
    PHONE_CHANGE = "phone_change"
    EMAIL_CHANGE = "email_change"
    PAYEE_ADDED = "payee_added"
    TRANSFER = "transfer"

    @property
    def channel(self) -> Channel:
        return CHANNEL_BY_EVENT_TYPE[self]

    @property
    def requires_payee(self) -> bool:
        return self in {EventType.PAYEE_ADDED, EventType.TRANSFER}

    @property
    def requires_amount(self) -> bool:
        return self is EventType.TRANSFER


CHANNEL_BY_EVENT_TYPE: dict[EventType, Channel] = {
    EventType.LOGIN: Channel.LOGIN,
    EventType.PASSWORD_RESET: Channel.ACCOUNT_CHANGE,
    EventType.PHONE_CHANGE: Channel.ACCOUNT_CHANGE,
    EventType.EMAIL_CHANGE: Channel.ACCOUNT_CHANGE,
    EventType.PAYEE_ADDED: Channel.PAYMENT,
    EventType.TRANSFER: Channel.PAYMENT,
}

CREDENTIAL_CHANGES: tuple[EventType, ...] = (
    EventType.PASSWORD_RESET,
    EventType.PHONE_CHANGE,
    EventType.EMAIL_CHANGE,
)


class Scenario(StrEnum):
    BASELINE = "baseline"
    CAMPAIGN = "campaign"
    CONTROL = "control"
    LOOKALIKE = "lookalike"

    @property
    def is_fraud(self) -> bool:
        return self in {Scenario.CAMPAIGN, Scenario.CONTROL}


class KillChainStage(StrEnum):
    INITIAL_ACCESS = "initial_access"
    CREDENTIAL_CHANGE = "credential_change"
    PAYEE_SETUP = "payee_setup"
    CASH_OUT = "cash_out"


class LookalikeKind(StrEnum):
    TRAVEL = "travel"
    NEW_PHONE = "new_phone"
    NEW_LANDLORD = "new_landlord"
    SHARED_CARRIER_IP = "shared_carrier_ip"


class Record(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class Account(Record):
    account_id: str
    home_city: str
    home_ip_prefix: str
    known_devices: tuple[str, ...] = Field(min_length=1)
    known_payees: tuple[str, ...] = Field(min_length=1)
    typical_payment_inr: int = Field(gt=0)
    balance_inr: int = Field(gt=0)
    opened_at: AwareDatetime


class Event(Record):
    event_id: str
    occurred_at: AwareDatetime
    account_id: str
    channel: Channel
    event_type: EventType
    device_id: str
    ip_address: str
    city: str
    payee_id: str | None = None
    amount_inr: int | None = Field(default=None, gt=0)

    @model_validator(mode="after")
    def _check_shape(self) -> Self:
        if self.channel is not self.event_type.channel:
            raise ValueError(f"{self.event_type} belongs to {self.event_type.channel}")
        if self.event_type.requires_payee != (self.payee_id is not None):
            raise ValueError(f"payee_id does not fit a {self.event_type} event")
        if self.event_type.requires_amount != (self.amount_inr is not None):
            raise ValueError(f"amount_inr does not fit a {self.event_type} event")
        return self


class Label(Record):
    event_id: str
    is_fraud: bool
    scenario: Scenario
    campaign_id: str | None = None
    stage: KillChainStage | None = None
    lookalike: LookalikeKind | None = None

    @model_validator(mode="after")
    def _check_scenario(self) -> Self:
        if self.is_fraud != self.scenario.is_fraud:
            raise ValueError(f"is_fraud={self.is_fraud} contradicts scenario {self.scenario}")
        is_attack = self.scenario.is_fraud
        if is_attack != (self.campaign_id is not None) or is_attack != (self.stage is not None):
            raise ValueError("campaign_id and stage are required exactly for attack events")
        if (self.scenario is Scenario.LOOKALIKE) != (self.lookalike is not None):
            raise ValueError("lookalike is required exactly for look-alike events")
        return self


def network_prefix(ip_address: str) -> str:
    return ip_address.rsplit(".", maxsplit=1)[0]

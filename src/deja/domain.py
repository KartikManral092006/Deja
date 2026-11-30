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
    LOGIN_FAILED = "login_failed"
    PASSWORD_RESET = "password_reset"
    PHONE_CHANGE = "phone_change"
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
    EventType.LOGIN_FAILED: Channel.LOGIN,
    EventType.PASSWORD_RESET: Channel.ACCOUNT_CHANGE,
    EventType.PHONE_CHANGE: Channel.ACCOUNT_CHANGE,
    EventType.PAYEE_ADDED: Channel.PAYMENT,
    EventType.TRANSFER: Channel.PAYMENT,
}


class SupportChannel(StrEnum):
    CHAT = "chat"
    PHONE = "phone"

    @property
    def other(self) -> SupportChannel:
        return SupportChannel.PHONE if self is SupportChannel.CHAT else SupportChannel.CHAT


class SupportRequest(StrEnum):
    HELP = "help"
    CHANGE_NUMBER = "change_number"


class Scenario(StrEnum):
    BASELINE = "baseline"
    CAMPAIGN = "campaign"
    CONTROL = "control"
    LOOKALIKE = "lookalike"

    @property
    def is_fraud(self) -> bool:
        return self in {Scenario.CAMPAIGN, Scenario.CONTROL}


class KillChainStage(StrEnum):
    PROBE = "probe"
    PLANT = "plant"
    CREDENTIAL_CHANGE = "credential_change"
    INITIAL_ACCESS = "initial_access"
    PAYEE_SETUP = "payee_setup"
    TEST_TRANSFER = "test_transfer"
    CASH_OUT = "cash_out"

    @property
    def happens_on_ticket(self) -> bool:
        return self in {KillChainStage.PLANT, KillChainStage.CREDENTIAL_CHANGE}


class Story(StrEnum):
    RELOCATION = "relocation"
    FAMILY_HELPER = "family_helper"
    NUMBER_PORTING = "number_porting"
    LOST_PHONE = "lost_phone"
    SIM_DAMAGED = "sim_damaged"
    PHONE_STOLEN = "phone_stolen"

    @property
    def is_planted(self) -> bool:
        return self in {Story.RELOCATION, Story.FAMILY_HELPER, Story.NUMBER_PORTING}


class LookalikeKind(StrEnum):
    TRAVEL = "travel"
    NEW_PHONE = "new_phone"
    NEW_LANDLORD = "new_landlord"
    SHARED_CARRIER_IP = "shared_carrier_ip"
    RELOCATION = "relocation"


class Record(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class Account(Record):
    account_id: str
    home_city: str
    home_ip_prefix: str
    registered_number: str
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


class Ticket(Record):
    ticket_id: str
    opened_at: AwareDatetime
    account_id: str
    channel: SupportChannel
    request: SupportRequest
    message: str = Field(min_length=1)
    caller_number: str | None = None
    device_id: str | None = None
    ip_address: str | None = None
    city: str | None = None
    new_number: str | None = None

    @model_validator(mode="after")
    def _check_shape(self) -> Self:
        chat_contact = (self.device_id, self.ip_address, self.city)
        if self.channel is SupportChannel.CHAT:
            if None in chat_contact or self.caller_number is not None:
                raise ValueError("chat tickets carry device_id, ip_address and city only")
        elif self.caller_number is None or any(value is not None for value in chat_contact):
            raise ValueError("phone tickets carry caller_number only")
        if (self.request is SupportRequest.CHANGE_NUMBER) != (self.new_number is not None):
            raise ValueError("new_number is required exactly for change_number requests")
        return self


class Label(Record):
    event_id: str
    is_fraud: bool
    scenario: Scenario
    campaign_id: str | None = None
    stage: KillChainStage | None = None
    lookalike: LookalikeKind | None = None

    @model_validator(mode="after")
    def _check_truth(self) -> Self:
        check_ground_truth(
            self.scenario, self.is_fraud, self.campaign_id, self.stage, self.lookalike
        )
        if self.stage is not None and self.stage.happens_on_ticket:
            raise ValueError(f"{self.stage} happens on a ticket, not an event")
        return self


class TicketLabel(Record):
    ticket_id: str
    is_fraud: bool
    scenario: Scenario
    campaign_id: str | None = None
    stage: KillChainStage | None = None
    lookalike: LookalikeKind | None = None
    story: Story | None = None
    fix_id: str | None = None
    prior_ticket_id: str | None = None
    step_up_passes: bool | None = None

    @model_validator(mode="after")
    def _check_truth(self) -> Self:
        check_ground_truth(
            self.scenario, self.is_fraud, self.campaign_id, self.stage, self.lookalike
        )
        if self.stage is not None and not self.stage.happens_on_ticket:
            raise ValueError(f"{self.stage} happens on an event, not a ticket")
        return self


def check_ground_truth(
    scenario: Scenario,
    is_fraud: bool,
    campaign_id: str | None,
    stage: KillChainStage | None,
    lookalike: LookalikeKind | None,
) -> None:
    if is_fraud != scenario.is_fraud:
        raise ValueError(f"is_fraud={is_fraud} contradicts scenario {scenario}")
    if scenario.is_fraud != (campaign_id is not None) or scenario.is_fraud != (stage is not None):
        raise ValueError("campaign_id and stage are required exactly for attacks")
    if (scenario is Scenario.LOOKALIKE) != (lookalike is not None):
        raise ValueError("lookalike is required exactly for look-alikes")


def network_prefix(ip_address: str) -> str:
    return ip_address.rsplit(".", maxsplit=1)[0]

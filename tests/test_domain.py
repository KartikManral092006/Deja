from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

import pytest
from pydantic import ValidationError

from deja.domain import (
    Channel,
    Event,
    EventType,
    KillChainStage,
    Label,
    LookalikeKind,
    Scenario,
    SupportChannel,
    SupportRequest,
    Ticket,
    TicketLabel,
    network_prefix,
)

MOMENT = datetime(2026, 12, 1, 9, 30, tzinfo=UTC)


def make_event(**overrides: Any) -> Event:
    fields: dict[str, Any] = {
        "event_id": "evt_000001",
        "occurred_at": MOMENT,
        "account_id": "acc_00001",
        "channel": Channel.PAYMENT,
        "event_type": EventType.TRANSFER,
        "device_id": "dev-0123456789ab",
        "ip_address": "49.36.112.10",
        "city": "Pune",
        "payee_id": "priya.sharma7@oksbi",
        "amount_inr": 2_500,
    }
    return Event(**(fields | overrides))


def make_ticket(**overrides: Any) -> Ticket:
    fields: dict[str, Any] = {
        "ticket_id": "tkt_0001",
        "opened_at": MOMENT,
        "account_id": "acc_00001",
        "channel": SupportChannel.PHONE,
        "request": SupportRequest.CHANGE_NUMBER,
        "message": "I lost my phone, please update my number.",
        "caller_number": "+919812345678",
        "new_number": "+919812345678",
    }
    return Ticket(**(fields | overrides))


def test_event_accepts_a_well_formed_transfer() -> None:
    assert make_event().amount_inr == 2_500


def test_event_rejects_a_channel_that_does_not_match_its_type() -> None:
    with pytest.raises(ValidationError, match="belongs to"):
        make_event(channel=Channel.LOGIN)


def test_event_rejects_a_transfer_without_an_amount() -> None:
    with pytest.raises(ValidationError, match="amount_inr"):
        make_event(amount_inr=None)


def test_event_rejects_a_failed_login_with_a_payee() -> None:
    with pytest.raises(ValidationError, match="payee_id"):
        make_event(channel=Channel.LOGIN, event_type=EventType.LOGIN_FAILED, amount_inr=None)


def test_event_rejects_a_naive_timestamp() -> None:
    with pytest.raises(ValidationError):
        make_event(occurred_at=MOMENT.replace(tzinfo=None))


def test_ticket_accepts_a_phone_number_change() -> None:
    assert make_ticket().new_number == "+919812345678"


def test_ticket_accepts_a_chat_help_request() -> None:
    ticket = make_ticket(
        channel=SupportChannel.CHAT,
        request=SupportRequest.HELP,
        caller_number=None,
        new_number=None,
        device_id="dev-0123456789ab",
        ip_address="49.36.112.10",
        city="Pune",
    )
    assert ticket.city == "Pune"


def test_ticket_rejects_a_chat_with_a_caller_number() -> None:
    with pytest.raises(ValidationError, match="chat tickets"):
        make_ticket(channel=SupportChannel.CHAT)


def test_ticket_rejects_a_phone_call_with_a_device() -> None:
    with pytest.raises(ValidationError, match="phone tickets"):
        make_ticket(device_id="dev-0123456789ab")


def test_ticket_rejects_a_number_change_without_the_new_number() -> None:
    with pytest.raises(ValidationError, match="new_number"):
        make_ticket(new_number=None)


def test_ticket_rejects_a_help_request_with_a_new_number() -> None:
    with pytest.raises(ValidationError, match="new_number"):
        make_ticket(request=SupportRequest.HELP)


def test_label_accepts_a_campaign_event() -> None:
    label = Label(
        event_id="evt_000001",
        is_fraud=True,
        scenario=Scenario.CAMPAIGN,
        campaign_id="cmp_01",
        stage=KillChainStage.CASH_OUT,
    )
    assert label.is_fraud


def test_label_rejects_fraud_flag_that_contradicts_the_scenario() -> None:
    with pytest.raises(ValidationError, match="contradicts"):
        Label(event_id="evt_000001", is_fraud=True, scenario=Scenario.BASELINE)


def test_label_rejects_an_attack_without_a_stage() -> None:
    with pytest.raises(ValidationError, match="stage"):
        Label(
            event_id="evt_000001",
            is_fraud=True,
            scenario=Scenario.CONTROL,
            campaign_id="ctl_01",
        )


def test_label_rejects_a_lookalike_without_its_kind() -> None:
    with pytest.raises(ValidationError, match="lookalike"):
        Label(event_id="evt_000001", is_fraud=False, scenario=Scenario.LOOKALIKE)


def test_label_rejects_a_kind_on_a_baseline_event() -> None:
    with pytest.raises(ValidationError, match="lookalike"):
        Label(
            event_id="evt_000001",
            is_fraud=False,
            scenario=Scenario.BASELINE,
            lookalike=LookalikeKind.TRAVEL,
        )


def test_event_label_rejects_a_ticket_stage() -> None:
    with pytest.raises(ValidationError, match="happens on a ticket"):
        Label(
            event_id="evt_000001",
            is_fraud=True,
            scenario=Scenario.CAMPAIGN,
            campaign_id="cmp_01",
            stage=KillChainStage.PLANT,
        )


def test_ticket_label_rejects_an_event_stage() -> None:
    with pytest.raises(ValidationError, match="happens on an event"):
        TicketLabel(
            ticket_id="tkt_0001",
            is_fraud=True,
            scenario=Scenario.CAMPAIGN,
            campaign_id="cmp_01",
            stage=KillChainStage.PROBE,
        )


def test_kill_chain_stages_are_declared_in_attack_order() -> None:
    assert list(KillChainStage) == [
        KillChainStage.PROBE,
        KillChainStage.PLANT,
        KillChainStage.CREDENTIAL_CHANGE,
        KillChainStage.INITIAL_ACCESS,
        KillChainStage.PAYEE_SETUP,
        KillChainStage.TEST_TRANSFER,
        KillChainStage.CASH_OUT,
    ]


def test_network_prefix_drops_the_host_octet() -> None:
    assert network_prefix("103.88.21.7") == "103.88.21"

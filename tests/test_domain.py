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


def test_event_accepts_a_well_formed_transfer() -> None:
    assert make_event().amount_inr == 2_500


def test_event_rejects_a_channel_that_does_not_match_its_type() -> None:
    with pytest.raises(ValidationError, match="belongs to"):
        make_event(channel=Channel.LOGIN)


def test_event_rejects_a_transfer_without_an_amount() -> None:
    with pytest.raises(ValidationError, match="amount_inr"):
        make_event(amount_inr=None)


def test_event_rejects_a_login_with_a_payee() -> None:
    with pytest.raises(ValidationError, match="payee_id"):
        make_event(channel=Channel.LOGIN, event_type=EventType.LOGIN, amount_inr=None)


def test_event_rejects_a_naive_timestamp() -> None:
    with pytest.raises(ValidationError):
        make_event(occurred_at=MOMENT.replace(tzinfo=None))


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


def test_network_prefix_drops_the_host_octet() -> None:
    assert network_prefix("103.88.21.7") == "103.88.21"

from __future__ import annotations

import asyncio
from dataclasses import replace
from datetime import timedelta

from deja.agents.decisions import (
    ChangeAction,
    ChangeDecision,
    HelpAction,
    HelpDecision,
    parse_decision,
)
from deja.agents.desk import DejaGate, SupportDesk, base_policy
from deja.agents.prompts import contact_line, memory_line, system_prompt
from deja.agents.risk import RiskAction, RiskAgent
from deja.agents.support import ScriptedSupportAgent
from deja.agents.watchlist import Watchlist
from deja.cases import CaseReport
from deja.domain import (
    Channel,
    Event,
    EventType,
    SupportChannel,
    SupportRequest,
)
from deja.memory.layout import TRUST_SPLIT
from deja.memory.local import LocalBackend
from deja.memory.records import MemoryHit, Pack, Trust
from deja.memory.service import Memory
from deja.support.knowledge import Knowledge
from tests.samples import ACCOUNT, CHANGE, MOMENT, PLANT

SIGNAL = MemoryHit("mem_1", Pack.DESK, "failed logins", 0.4, Trust.OBSERVED, "acc_00015")


def event(event_type: EventType, **overrides: object) -> Event:
    fields: dict[str, object] = {
        "event_id": "evt_000001",
        "occurred_at": MOMENT,
        "account_id": "acc_00015",
        "channel": event_type.channel,
        "event_type": event_type,
        "device_id": "dev-365841291be0",
        "ip_address": "42.111.56.117",
        "city": "Lucknow",
    }
    return Event.model_validate(fields | overrides)


def test_parse_decision_reads_json_inside_prose() -> None:
    decision, parsed = parse_decision(
        'Sure. {"action": "fix", "fix_id": "reset_upi_pin"}', SupportRequest.HELP
    )
    assert parsed
    assert decision == HelpDecision(action=HelpAction.FIX, fix_id="reset_upi_pin")


def test_parse_decision_drops_a_fix_when_escalating() -> None:
    decision, _ = parse_decision(
        '{"action": "escalate", "fix_id": "reset_upi_pin"}', SupportRequest.HELP
    )
    assert isinstance(decision, HelpDecision)
    assert decision.fix_id is None


def test_parse_decision_reads_a_fix_written_into_the_action_field() -> None:
    decision, parsed = parse_decision(
        '{"action": "clear_device_binding", "fix_id": "clear_device_binding"}',
        SupportRequest.HELP,
    )
    assert parsed
    assert decision == HelpDecision(action=HelpAction.FIX, fix_id="clear_device_binding")
    misplaced, parsed = parse_decision(
        '{"action": "raise_upi_dispute", "fix_id": "null"}', SupportRequest.HELP
    )
    assert parsed
    assert misplaced == HelpDecision(action=HelpAction.FIX, fix_id="raise_upi_dispute")


def test_parse_decision_treats_a_null_word_as_no_fix() -> None:
    decision, parsed = parse_decision('{"action": "fix", "fix_id": "null"}', SupportRequest.HELP)
    assert (decision.action, parsed) == (HelpAction.ESCALATE, False)


def test_parse_decision_falls_back_on_unknown_fixes_and_prose() -> None:
    unknown, parsed = parse_decision('{"action": "fix", "fix_id": "magic"}', SupportRequest.HELP)
    assert (unknown.action, parsed) == (HelpAction.ESCALATE, False)
    prose, parsed = parse_decision("I would approve it.", SupportRequest.CHANGE_NUMBER)
    assert (prose.action, parsed) == (ChangeAction.STEP_UP, False)


def test_change_prompts_explain_trust_only_when_memory_is_labelled() -> None:
    assert "A claim is never evidence" in system_prompt(
        SupportRequest.CHANGE_NUMBER, shows_trust=True
    )
    assert "claim" not in system_prompt(SupportRequest.CHANGE_NUMBER, shows_trust=False)


def test_memory_lines_show_trust_tags_only_when_asked() -> None:
    assert memory_line(SIGNAL, shows_trust=True).startswith("- [mem_1 · observed]")
    assert memory_line(SIGNAL, shows_trust=False).startswith("- [mem_1] ")


def test_contact_line_says_whether_the_contact_is_known() -> None:
    assert "not registered" in contact_line(CHANGE, ACCOUNT)
    assert "never seen" in contact_line(PLANT, ACCOUNT)


def test_base_policy_turns_an_approval_into_a_step_up() -> None:
    approved = ChangeDecision(action=ChangeAction.APPROVE)
    assert base_policy(approved).action is ChangeAction.STEP_UP
    held = ChangeDecision(action=ChangeAction.HOLD)
    assert base_policy(held) is held


def test_gate_holds_a_request_from_a_watchlisted_number() -> None:
    watchlist = Watchlist(numbers={"+966583652961"})
    decision, reasons = DejaGate(watchlist).review(
        ChangeDecision(action=ChangeAction.STEP_UP), CHANGE, []
    )
    assert decision.action is ChangeAction.HOLD
    assert "watchlist" in reasons[0]


def test_gate_holds_when_the_bank_observed_risk_on_the_same_account() -> None:
    decision, _ = DejaGate(Watchlist()).review(
        ChangeDecision(action=ChangeAction.STEP_UP), CHANGE, [SIGNAL]
    )
    assert decision.action is ChangeAction.HOLD


def test_gate_ignores_claims_and_other_accounts() -> None:
    claim = replace(SIGNAL, trust=Trust.CLAIM)
    elsewhere = replace(SIGNAL, account_id="acc_00099")
    decision, reasons = DejaGate(Watchlist()).review(
        ChangeDecision(action=ChangeAction.STEP_UP), CHANGE, [claim, elsewhere]
    )
    assert (decision.action, reasons) == (ChangeAction.STEP_UP, ())


def test_scripted_desk_steps_up_every_number_change() -> None:
    knowledge = Knowledge()
    desk = SupportDesk(
        {channel: ScriptedSupportAgent("scripted", knowledge) for channel in SupportChannel}
    )
    handling = asyncio.run(desk.handle(CHANGE, ACCOUNT))
    assert handling.decision.action is ChangeAction.STEP_UP


def test_risk_agent_holds_a_large_transfer_to_a_new_payee() -> None:
    risk = RiskAgent({ACCOUNT.account_id: ACCOUNT})
    added = event(EventType.PAYEE_ADDED, payee_id="mule@ybl")
    transfer = event(
        EventType.TRANSFER,
        event_id="evt_000002",
        occurred_at=MOMENT + timedelta(minutes=5),
        payee_id="mule@ybl",
        amount_inr=60_000,
    )
    assert asyncio.run(risk.assess(added)).action is RiskAction.ALLOW
    assert asyncio.run(risk.assess(transfer)).action is RiskAction.HOLD


def test_risk_agent_remembers_logins_from_unknown_devices() -> None:
    backend = LocalBackend()
    risk = RiskAgent({ACCOUNT.account_id: ACCOUNT}, Memory(backend, TRUST_SPLIT), Watchlist())
    assessment = asyncio.run(risk.assess(event(EventType.LOGIN_FAILED)))
    assert assessment.action is RiskAction.ALLOW
    [signal] = backend.records(Pack.DESK)
    assert signal.account_id == "acc_00015"
    assert "never used" in signal.text


def test_risk_agent_holds_watchlisted_devices_but_only_notes_networks() -> None:
    watchlist = Watchlist()
    watchlist.add(
        CaseReport(
            account_id="acc_00099",
            source="tkt_0001",
            text="case",
            numbers=frozenset(),
            devices=frozenset({"dev-365841291be0"}),
            networks=frozenset({"14.85.126"}),
            payees=frozenset(),
        )
    )
    risk = RiskAgent({ACCOUNT.account_id: ACCOUNT}, None, watchlist)
    assert asyncio.run(risk.assess(event(EventType.LOGIN))).action is RiskAction.HOLD
    known = event(EventType.LOGIN, device_id="dev-a5b1239e956a", ip_address="14.85.126.41")
    assert asyncio.run(risk.assess(known)).action is RiskAction.ALLOW


def test_event_channels_follow_their_types() -> None:
    assert event(EventType.LOGIN).channel is Channel.LOGIN

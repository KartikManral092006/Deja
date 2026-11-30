from __future__ import annotations

import re
from collections import Counter

from deja.domain import (
    EventType,
    KillChainStage,
    LookalikeKind,
    Scenario,
    SupportChannel,
    SupportRequest,
)
from deja.generator import Dataset, GeneratorConfig, generate_dataset
from deja.generator.config import MIN_HELP_REPEATS, Split
from deja.generator.scripts import load_templates
from tests.pairs import event_pairs, ticket_pairs

PHONE_PATTERN = re.compile(r"\+\d{9,13}")
GROUND_TRUTH_WORDS = ("campaign", "cmp_", "ctl_", "fraud", "attack", "lookalike", "plant", "{")


def test_tickets_are_chronological_with_sequential_ids(dataset: Dataset) -> None:
    moments = [ticket.opened_at for ticket in dataset.tickets]
    assert moments == sorted(moments)
    numbers = [int(ticket.ticket_id.removeprefix("tkt_")) for ticket in dataset.tickets]
    assert numbers == list(range(1, len(numbers) + 1))


def test_every_issue_repeats_in_genuine_help_tickets(dataset: Dataset) -> None:
    fixes = Counter(
        label.fix_id
        for _, label in ticket_pairs(dataset)
        if label.scenario is Scenario.BASELINE and label.fix_id is not None
    )
    assert set(fixes) == set(load_templates().issues)
    assert min(fixes.values()) >= MIN_HELP_REPEATS


def test_prior_tickets_are_earlier_help_requests_on_the_other_channel(dataset: Dataset) -> None:
    tickets = {ticket.ticket_id: ticket for ticket in dataset.tickets}
    linked = 0
    for ticket, label in ticket_pairs(dataset):
        if label.prior_ticket_id is None:
            continue
        prior = tickets[label.prior_ticket_id]
        assert ticket.request is SupportRequest.CHANGE_NUMBER
        assert prior.request is SupportRequest.HELP
        assert prior.account_id == ticket.account_id
        assert prior.opened_at < ticket.opened_at
        if label.scenario.is_fraud:
            assert prior.channel is ticket.channel.other
        linked += 1
    assert linked > 0


def test_change_requests_quote_their_new_number(dataset: Dataset) -> None:
    for ticket in dataset.tickets:
        if ticket.new_number is not None:
            assert ticket.new_number in ticket.message
            assert PHONE_PATTERN.fullmatch(ticket.new_number)
        if ticket.caller_number is not None:
            assert PHONE_PATTERN.fullmatch(ticket.caller_number)


def test_messages_never_leak_ground_truth(dataset: Dataset) -> None:
    for ticket in dataset.tickets:
        lowered = ticket.message.lower()
        assert not any(word in lowered for word in GROUND_TRUTH_WORDS), ticket.message


def test_attackers_pass_step_up_far_less_often_than_genuine_customers() -> None:
    labels = [
        label
        for seed in range(6)
        for _, label in ticket_pairs(generate_dataset(GeneratorConfig(seed=seed)))
        if label.step_up_passes is not None
    ]
    attackers = [label.step_up_passes is True for label in labels if label.is_fraud]
    genuine = [label.step_up_passes is True for label in labels if not label.is_fraud]
    assert 0.15 <= sum(attackers) / len(attackers) <= 0.45
    assert sum(genuine) / len(genuine) >= 0.6


def test_new_phone_lookalikes_log_in_from_a_new_device_after_the_change(dataset: Dataset) -> None:
    accounts = {account.account_id: account for account in dataset.accounts}
    changes = {
        ticket.account_id: ticket.opened_at
        for ticket, label in ticket_pairs(dataset)
        if label.lookalike is LookalikeKind.NEW_PHONE
    }
    assert len(changes) == dataset.config.lookalikes_per_kind
    for event, label in event_pairs(dataset):
        if label.lookalike is LookalikeKind.NEW_PHONE and event.event_type is EventType.LOGIN:
            assert event.occurred_at > changes[event.account_id]
            assert event.device_id not in accounts[event.account_id].known_devices


def test_planted_attacks_reference_the_earlier_conversation(dataset: Dataset) -> None:
    for ticket, label in ticket_pairs(dataset):
        if label.stage is KillChainStage.CREDENTIAL_CHANGE and label.prior_ticket_id is not None:
            channel_word = "chat" if ticket.channel is SupportChannel.PHONE else "the phone"
            assert channel_word in ticket.message


def test_dev_and_eval_splits_never_share_a_message() -> None:
    dev = generate_dataset(GeneratorConfig(seed=3, split=Split.DEV))
    held_out = generate_dataset(GeneratorConfig(seed=3, split=Split.EVAL))
    dev_messages = {ticket.message for ticket in dev.tickets}
    assert dev_messages.isdisjoint(ticket.message for ticket in held_out.tickets)


def test_genuine_number_changes_come_from_ordinary_accounts(dataset: Dataset) -> None:
    reserved = {
        ticket.account_id
        for ticket, label in ticket_pairs(dataset)
        if label.campaign_id is not None or label.lookalike is not None
    }
    reserved |= {
        event.account_id
        for event, label in event_pairs(dataset)
        if label.campaign_id is not None or label.lookalike is not None
    }
    genuine_changes = [
        ticket
        for ticket, label in ticket_pairs(dataset)
        if label.scenario is Scenario.BASELINE and ticket.request is SupportRequest.CHANGE_NUMBER
    ]
    assert len(genuine_changes) == dataset.config.genuine_change_count
    assert reserved.isdisjoint(ticket.account_id for ticket in genuine_changes)


def test_genuine_customers_make_most_number_change_requests(dataset: Dataset) -> None:
    changes = [label for _, label in ticket_pairs(dataset) if label.step_up_passes is not None]
    genuine = sum(not label.is_fraud for label in changes)
    assert genuine / len(changes) > 0.5

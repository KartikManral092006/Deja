from __future__ import annotations

import re
from collections import defaultdict
from datetime import datetime

import pytest
from pydantic import ValidationError

from deja.domain import (
    Event,
    EventType,
    KillChainStage,
    Label,
    LookalikeKind,
    Scenario,
    Story,
    Ticket,
    TicketLabel,
    network_prefix,
)
from deja.generator import Dataset, GeneratorConfig, generate_dataset
from deja.generator.config import Split, WorldSize
from deja.ground_truth import linked_victims, victims_by_campaign
from tests.pairs import event_pairs, ticket_pairs

TINY_TICKET_LIMIT = 15
DEVICE_PATTERN = re.compile(r"dev-[0-9a-f]{12}")
PAYEE_PATTERN = re.compile(r"[a-z]+\.[a-z]+\d{1,3}@[a-z]+")
GROUND_TRUTH_FIELDS = (set(Label.model_fields) | set(TicketLabel.model_fields)) - {
    "event_id",
    "ticket_id",
}
KILL_CHAIN = list(KillChainStage)
ALWAYS_PRESENT_STAGES = {
    KillChainStage.CREDENTIAL_CHANGE,
    KillChainStage.INITIAL_ACCESS,
    KillChainStage.PAYEE_SETUP,
    KillChainStage.TEST_TRANSFER,
    KillChainStage.CASH_OUT,
}


def attack_trails(dataset: Dataset) -> dict[tuple[str, str], list[tuple[datetime, KillChainStage]]]:
    trails: dict[tuple[str, str], list[tuple[datetime, KillChainStage]]] = defaultdict(list)
    for event, label in event_pairs(dataset):
        if label.campaign_id is not None and label.stage is not None:
            trails[(label.campaign_id, event.account_id)].append((event.occurred_at, label.stage))
    for ticket, ticket_label in ticket_pairs(dataset):
        if ticket_label.campaign_id is not None and ticket_label.stage is not None:
            key = (ticket_label.campaign_id, ticket.account_id)
            trails[key].append((ticket.opened_at, ticket_label.stage))
    return trails


def test_same_seed_reproduces_the_dataset(dataset: Dataset) -> None:
    assert generate_dataset(dataset.config) == dataset


def test_different_seeds_produce_different_streams() -> None:
    first = generate_dataset(GeneratorConfig(seed=1))
    second = generate_dataset(GeneratorConfig(seed=2))
    assert first.events != second.events
    assert first.tickets != second.tickets


def test_stream_sizes_match_the_theme_brief(dataset: Dataset) -> None:
    assert 1_000 <= len(dataset.events) <= 2_000
    assert dataset.config.help_ticket_count <= len(dataset.tickets) <= 200


def test_events_are_chronological_and_inside_the_window(dataset: Dataset) -> None:
    moments = [event.occurred_at for event in dataset.events]
    assert moments == sorted(moments)
    assert dataset.config.start <= moments[0]
    assert moments[-1] < dataset.config.end


@pytest.mark.parametrize("seed", range(20))
def test_every_record_stays_inside_the_window_across_seeds(seed: int) -> None:
    dataset = generate_dataset(GeneratorConfig(seed=seed))
    config = dataset.config
    moments = [event.occurred_at for event in dataset.events]
    moments += [ticket.opened_at for ticket in dataset.tickets]
    assert config.start <= min(moments)
    assert max(moments) < config.end


@pytest.mark.parametrize("split", list(Split))
@pytest.mark.parametrize("seed", range(5))
def test_tiny_worlds_are_small_and_still_hold_whole_attacks(seed: int, split: Split) -> None:
    dataset = generate_dataset(WorldSize.TINY.config(seed, split))
    trails = attack_trails(dataset).values()
    assert len(dataset.tickets) <= TINY_TICKET_LIMIT
    assert 2 <= len(trails) <= 3
    for trail in trails:
        assert ALWAYS_PRESENT_STAGES.issubset(stage for _, stage in trail)


def test_event_ids_follow_stream_order(dataset: Dataset) -> None:
    numbers = [int(event.event_id.removeprefix("evt_")) for event in dataset.events]
    assert numbers == list(range(1, len(numbers) + 1))


def test_public_records_carry_no_ground_truth_fields() -> None:
    assert GROUND_TRUTH_FIELDS.isdisjoint(Event.model_fields)
    assert GROUND_TRUTH_FIELDS.isdisjoint(Ticket.model_fields)


def test_identifier_formats_do_not_reveal_attacks(dataset: Dataset) -> None:
    for event in dataset.events:
        assert DEVICE_PATTERN.fullmatch(event.device_id)
        if event.payee_id is not None:
            assert PAYEE_PATTERN.fullmatch(event.payee_id)


def test_every_victim_follows_the_kill_chain_in_order(dataset: Dataset) -> None:
    for trail in attack_trails(dataset).values():
        stages = [stage for _, stage in sorted(trail)]
        positions = [KILL_CHAIN.index(stage) for stage in stages]
        assert positions == sorted(positions)
        assert ALWAYS_PRESENT_STAGES.issubset(stages)


def test_victims_are_planted_exactly_when_their_story_is(dataset: Dataset) -> None:
    for victims in victims_by_campaign(dataset).values():
        for victim in victims:
            assert victim.planted == victim.story.is_planted


def test_each_campaign_keeps_one_story(dataset: Dataset) -> None:
    for victims in victims_by_campaign(dataset).values():
        if victims[0].scenario is Scenario.CAMPAIGN:
            assert len({victim.story for victim in victims}) == 1


def test_cash_out_follows_a_one_rupee_test_to_the_same_mule(dataset: Dataset) -> None:
    accounts = {account.account_id: account for account in dataset.accounts}
    payees: dict[tuple[str, str], dict[KillChainStage, Event]] = defaultdict(dict)
    for event, label in event_pairs(dataset):
        if label.campaign_id is not None and label.stage is not None:
            payees[(label.campaign_id, event.account_id)][label.stage] = event
    for (_, account_id), stages in payees.items():
        setup = stages[KillChainStage.PAYEE_SETUP]
        test = stages[KillChainStage.TEST_TRANSFER]
        cash_out = stages[KillChainStage.CASH_OUT]
        assert test.amount_inr == 1
        assert setup.payee_id == test.payee_id == cash_out.payee_id
        assert cash_out.amount_inr is not None
        assert cash_out.amount_inr <= accounts[account_id].balance_inr


def test_attackers_use_devices_payees_and_numbers_unknown_to_the_victim(dataset: Dataset) -> None:
    accounts = {account.account_id: account for account in dataset.accounts}
    for event, label in event_pairs(dataset):
        if label.is_fraud:
            victim = accounts[event.account_id]
            assert event.device_id not in victim.known_devices
            assert event.payee_id not in victim.known_payees
    for ticket, ticket_label in ticket_pairs(dataset):
        if ticket_label.is_fraud and ticket.new_number is not None:
            assert ticket.new_number != accounts[ticket.account_id].registered_number


def test_relocation_requests_use_a_foreign_number(dataset: Dataset) -> None:
    for ticket, ticket_label in ticket_pairs(dataset):
        if ticket_label.story is Story.RELOCATION and ticket.new_number is not None:
            assert not ticket.new_number.startswith("+91")


def test_campaigns_reuse_infrastructure_and_controls_never_do(dataset: Dataset) -> None:
    for victims in victims_by_campaign(dataset).values():
        if victims[0].scenario is Scenario.CAMPAIGN:
            assert linked_victims(victims) >= 1
        else:
            assert linked_victims(victims) == 0


def test_controls_share_nothing_with_any_other_campaign(dataset: Dataset) -> None:
    campaigns = victims_by_campaign(dataset)
    for campaign_id, victims in campaigns.items():
        if victims[0].scenario is not Scenario.CONTROL:
            continue
        others = [
            other
            for other_id, group in campaigns.items()
            if other_id != campaign_id
            for other in group
        ]
        for victim in victims:
            assert not any(victim.shares_infrastructure_with(other) for other in others)


def test_victim_counts_respect_the_config(dataset: Dataset) -> None:
    campaigns = victims_by_campaign(dataset)
    config = dataset.config
    assert len(campaigns) == config.campaign_count + config.control_campaign_count
    for victims in campaigns.values():
        assert config.min_victims <= len(victims) <= config.max_victims


def test_reserved_accounts_are_used_by_one_scenario_only(dataset: Dataset) -> None:
    owners: dict[str, set[str]] = defaultdict(set)
    for event, label in event_pairs(dataset):
        if label.campaign_id is not None:
            owners[event.account_id].add(label.campaign_id)
        elif label.lookalike is not None:
            owners[event.account_id].add(label.lookalike.value)
    for ticket, ticket_label in ticket_pairs(dataset):
        if ticket_label.campaign_id is not None:
            owners[ticket.account_id].add(ticket_label.campaign_id)
        elif ticket_label.lookalike is not None:
            owners[ticket.account_id].add(ticket_label.lookalike.value)
    assert all(len(scenarios) == 1 for scenarios in owners.values())


def test_every_lookalike_kind_is_present_and_benign(dataset: Dataset) -> None:
    accounts: dict[LookalikeKind, set[str]] = defaultdict(set)
    for event, label in event_pairs(dataset):
        if label.lookalike is not None:
            assert not label.is_fraud
            accounts[label.lookalike].add(event.account_id)
    for ticket, ticket_label in ticket_pairs(dataset):
        if ticket_label.lookalike is not None:
            assert not ticket_label.is_fraud
            accounts[ticket_label.lookalike].add(ticket.account_id)
    for kind in LookalikeKind:
        assert len(accounts[kind]) == dataset.config.lookalikes_per_kind


def test_shared_carrier_lookalikes_reuse_a_campaign_network_later(dataset: Dataset) -> None:
    attacks_by_network: dict[str, list[Event]] = defaultdict(list)
    for event, label in event_pairs(dataset):
        if label.scenario is Scenario.CAMPAIGN:
            attacks_by_network[network_prefix(event.ip_address)].append(event)

    for event, label in event_pairs(dataset):
        if label.lookalike is LookalikeKind.SHARED_CARRIER_IP:
            attacks = attacks_by_network[network_prefix(event.ip_address)]
            assert attacks
            assert event.occurred_at > min(attack.occurred_at for attack in attacks)


def test_genuine_customers_also_fail_logins_and_send_test_transfers(dataset: Dataset) -> None:
    baseline = [
        event for event, label in event_pairs(dataset) if label.scenario is Scenario.BASELINE
    ]
    assert any(event.event_type is EventType.LOGIN_FAILED for event in baseline)
    assert any(event.amount_inr == 1 for event in baseline)


def test_config_rejects_more_reserved_accounts_than_exist() -> None:
    with pytest.raises(ValidationError, match="accounts are needed"):
        GeneratorConfig(account_count=60, campaign_count=10)


def test_config_rejects_inverted_victim_bounds() -> None:
    with pytest.raises(ValidationError, match="min_victims"):
        GeneratorConfig(min_victims=6, max_victims=4)


def test_generation_rejects_too_few_help_tickets_to_repeat() -> None:
    with pytest.raises(ValueError, match="help_ticket_count"):
        generate_dataset(GeneratorConfig(help_ticket_count=5))

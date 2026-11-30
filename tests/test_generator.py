from __future__ import annotations

import re
from collections import defaultdict

import pytest
from pydantic import ValidationError

from deja.domain import (
    CREDENTIAL_CHANGES,
    Event,
    EventType,
    KillChainStage,
    Label,
    LookalikeKind,
    Scenario,
    network_prefix,
)
from deja.generator import Dataset, GeneratorConfig, generate_dataset
from deja.ground_truth import linked_victims, victims_by_campaign

DEVICE_PATTERN = re.compile(r"dev-[0-9a-f]{12}")
PAYEE_PATTERN = re.compile(r"[a-z]+\.[a-z]+\d{1,3}@[a-z]+")
GROUND_TRUTH_FIELDS = set(Label.model_fields) - {"event_id"}
KILL_CHAIN = list(KillChainStage)


def pairs(dataset: Dataset) -> list[tuple[Event, Label]]:
    return list(zip(dataset.events, dataset.labels, strict=True))


def test_same_seed_reproduces_the_dataset(dataset: Dataset) -> None:
    assert generate_dataset(dataset.config) == dataset


def test_different_seeds_produce_different_streams() -> None:
    first = generate_dataset(GeneratorConfig(seed=1))
    second = generate_dataset(GeneratorConfig(seed=2))
    assert first.events != second.events


def test_stream_size_matches_the_theme_brief(dataset: Dataset) -> None:
    assert 1_000 <= len(dataset.events) <= 2_000


def test_events_are_chronological_and_inside_the_window(dataset: Dataset) -> None:
    moments = [event.occurred_at for event in dataset.events]
    assert moments == sorted(moments)
    assert dataset.config.start <= moments[0]
    assert moments[-1] < dataset.config.end


def test_event_ids_follow_stream_order(dataset: Dataset) -> None:
    numbers = [int(event.event_id.removeprefix("evt_")) for event in dataset.events]
    assert numbers == list(range(1, len(numbers) + 1))


def test_events_carry_no_ground_truth_fields() -> None:
    assert GROUND_TRUTH_FIELDS.isdisjoint(Event.model_fields)


def test_identifier_formats_do_not_reveal_attacks(dataset: Dataset) -> None:
    for event in dataset.events:
        assert DEVICE_PATTERN.fullmatch(event.device_id)
        if event.payee_id is not None:
            assert PAYEE_PATTERN.fullmatch(event.payee_id)


def test_every_victim_follows_the_full_kill_chain(dataset: Dataset) -> None:
    chains: dict[tuple[str, str], list[tuple[Event, Label]]] = defaultdict(list)
    for event, label in pairs(dataset):
        if label.campaign_id is not None:
            chains[(label.campaign_id, event.account_id)].append((event, label))

    for chain in chains.values():
        events = [event for event, _ in chain]
        login, credential_change, payee_setup, cash_out = events
        assert [label.stage for _, label in chain] == KILL_CHAIN
        assert login.event_type is EventType.LOGIN
        assert credential_change.event_type in CREDENTIAL_CHANGES
        assert payee_setup.event_type is EventType.PAYEE_ADDED
        assert cash_out.event_type is EventType.TRANSFER
        assert payee_setup.payee_id == cash_out.payee_id
        assert login.occurred_at < credential_change.occurred_at < payee_setup.occurred_at
        assert payee_setup.occurred_at < cash_out.occurred_at
        assert len({event.device_id for event in events}) == 1


def test_attackers_use_devices_and_payees_unknown_to_the_victim(dataset: Dataset) -> None:
    accounts = {account.account_id: account for account in dataset.accounts}
    for event, label in pairs(dataset):
        if label.is_fraud:
            victim = accounts[event.account_id]
            assert event.device_id not in victim.known_devices
            assert event.payee_id not in victim.known_payees


def test_cash_out_never_exceeds_the_balance(dataset: Dataset) -> None:
    accounts = {account.account_id: account for account in dataset.accounts}
    for event, label in pairs(dataset):
        if label.stage is KillChainStage.CASH_OUT:
            assert event.amount_inr is not None
            assert event.amount_inr <= accounts[event.account_id].balance_inr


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
    for event, label in pairs(dataset):
        if label.campaign_id is not None:
            owners[event.account_id].add(label.campaign_id)
        elif label.lookalike is not None:
            owners[event.account_id].add(label.lookalike.value)
    assert all(len(scenarios) == 1 for scenarios in owners.values())


def test_every_lookalike_kind_is_present_and_benign(dataset: Dataset) -> None:
    accounts: dict[LookalikeKind, set[str]] = defaultdict(set)
    for event, label in pairs(dataset):
        if label.lookalike is not None:
            assert not label.is_fraud
            accounts[label.lookalike].add(event.account_id)
    for kind in LookalikeKind:
        assert len(accounts[kind]) == dataset.config.lookalikes_per_kind


def test_shared_carrier_lookalikes_reuse_a_campaign_network_later(dataset: Dataset) -> None:
    first_use: dict[str, list[Event]] = defaultdict(list)
    for event, label in pairs(dataset):
        if label.scenario is Scenario.CAMPAIGN:
            first_use[network_prefix(event.ip_address)].append(event)

    for event, label in pairs(dataset):
        if label.lookalike is LookalikeKind.SHARED_CARRIER_IP:
            campaign_events = first_use[network_prefix(event.ip_address)]
            assert campaign_events
            assert event.occurred_at > min(attack.occurred_at for attack in campaign_events)


def test_config_rejects_more_reserved_accounts_than_exist() -> None:
    with pytest.raises(ValidationError, match="accounts are needed"):
        GeneratorConfig(account_count=40, campaign_count=10)


def test_config_rejects_inverted_victim_bounds() -> None:
    with pytest.raises(ValidationError, match="min_victims"):
        GeneratorConfig(min_victims=6, max_victims=4)

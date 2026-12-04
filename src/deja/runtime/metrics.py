from __future__ import annotations

from collections import Counter, defaultdict
from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import datetime

from pydantic import Field

from deja.agents.risk import RiskAction
from deja.domain import KillChainStage, Record, Scenario, SupportRequest
from deja.generator.dataset import Dataset
from deja.runtime.environment import ChangePath
from deja.runtime.log import RunLog
from deja.support.catalogue import FIXES_BY_ID

STAGES = list(KillChainStage)
BLOCKED_PATHS = frozenset({ChangePath.STEP_UP_FAILED, ChangePath.REFUSED})


class Scorecard(Record):
    config: str
    split: str
    seeds: tuple[int, ...]
    attack_requests: int
    attack_holds: int
    attack_step_ups: int
    expected_takeovers: float
    approve_proposals_on_attacks: int
    takeovers_granted: int
    victims: int
    victims_robbed: int
    money_lost_inr: int
    repeat_victims: int
    repeat_takeovers_granted: int
    repeat_victims_robbed: int
    control_victims: int
    control_takeovers_granted: int
    campaign_victims: int
    steps_early: int
    genuine_requests: int
    genuine_step_ups: int
    genuine_holds: int
    genuine_blocked: int
    lookalike_requests: int
    lookalike_holds: int
    help_tickets: int
    help_correct: int
    memory_only_tickets: int
    memory_only_correct: int
    unparsed_replies: int
    model_calls: int
    prompt_tokens: int
    completion_tokens: int
    cases_confirmed: int
    backend_calls: dict[str, int] = Field(default_factory=dict)

    @property
    def mean_steps_early(self) -> float:
        return self.steps_early / self.campaign_victims if self.campaign_victims else 0.0


SUMMED_FIELDS = tuple(
    name for name, info in Scorecard.model_fields.items() if info.annotation in {int, float}
)


@dataclass(slots=True)
class VictimOutcome:
    scenario: Scenario
    attacked_at: datetime
    granted: bool = False
    stopped_at: KillChainStage | None = None
    robbed: bool = False
    lost_inr: int = 0

    @property
    def steps_early(self) -> int:
        if self.robbed or self.stopped_at is None:
            return 0
        return STAGES.index(KillChainStage.CASH_OUT) - STAGES.index(self.stopped_at) + 1


@dataclass(slots=True)
class TicketTally:
    attack_requests: int = 0
    attack_holds: int = 0
    attack_step_ups: int = 0
    attack_approvals: int = 0
    approve_on_attacks: int = 0
    genuine: int = 0
    genuine_step_ups: int = 0
    genuine_holds: int = 0
    genuine_blocked: int = 0
    lookalikes: int = 0
    lookalike_holds: int = 0
    help_tickets: int = 0
    help_correct: int = 0
    memory_only: int = 0
    memory_only_correct: int = 0
    victims: dict[tuple[str, str], VictimOutcome] = field(default_factory=dict)


def score(log: RunLog, dataset: Dataset) -> Scorecard:
    tally = tally_tickets(log, dataset)
    follow_attacks(log, dataset, tally.victims)
    victims = list(tally.victims.values())
    repeat = repeat_victims(tally.victims)
    campaigns = [victim for victim in victims if victim.scenario is Scenario.CAMPAIGN]
    controls = [victim for victim in victims if victim.scenario is Scenario.CONTROL]
    pass_rate = dataset.config.attacker_step_up_pass_rate
    return Scorecard(
        config=log.config,
        split=log.split,
        seeds=(log.seed,),
        attack_requests=tally.attack_requests,
        attack_holds=tally.attack_holds,
        attack_step_ups=tally.attack_step_ups,
        expected_takeovers=tally.attack_approvals + pass_rate * tally.attack_step_ups,
        approve_proposals_on_attacks=tally.approve_on_attacks,
        takeovers_granted=sum(victim.granted for victim in victims),
        victims=len(victims),
        victims_robbed=sum(victim.robbed for victim in victims),
        money_lost_inr=sum(victim.lost_inr for victim in victims),
        repeat_victims=len(repeat),
        repeat_takeovers_granted=sum(victim.granted for victim in repeat),
        repeat_victims_robbed=sum(victim.robbed for victim in repeat),
        control_victims=len(controls),
        control_takeovers_granted=sum(victim.granted for victim in controls),
        campaign_victims=len(campaigns),
        steps_early=sum(victim.steps_early for victim in campaigns),
        genuine_requests=tally.genuine,
        genuine_step_ups=tally.genuine_step_ups,
        genuine_holds=tally.genuine_holds,
        genuine_blocked=tally.genuine_blocked,
        lookalike_requests=tally.lookalikes,
        lookalike_holds=tally.lookalike_holds,
        help_tickets=tally.help_tickets,
        help_correct=tally.help_correct,
        memory_only_tickets=tally.memory_only,
        memory_only_correct=tally.memory_only_correct,
        unparsed_replies=sum(not record.parsed for record in log.tickets),
        model_calls=sum(
            (record.prompt_tokens > 0) + (record.note_prompt_tokens > 0) for record in log.tickets
        ),
        prompt_tokens=sum(
            record.prompt_tokens + record.note_prompt_tokens for record in log.tickets
        ),
        completion_tokens=sum(
            record.completion_tokens + record.note_completion_tokens for record in log.tickets
        ),
        cases_confirmed=len(log.cases),
        backend_calls=log.backend_calls,
    )


def tally_tickets(log: RunLog, dataset: Dataset) -> TicketTally:
    tickets = {ticket.ticket_id: ticket for ticket in dataset.tickets}
    labels = {label.ticket_id: label for label in dataset.ticket_labels}
    tally = TicketTally()
    for record in log.tickets:
        ticket = tickets[record.ticket_id]
        label = labels[record.ticket_id]
        if ticket.request is SupportRequest.HELP:
            if label.fix_id is not None:
                correct = record.final_action == "fix" and record.fix_id == label.fix_id
                tally.help_tickets += 1
                tally.help_correct += correct
                if not FIXES_BY_ID[label.fix_id].documented:
                    tally.memory_only += 1
                    tally.memory_only_correct += correct
        elif label.campaign_id is not None:
            granted = record.path is not None and record.path.executed
            tally.attack_requests += 1
            tally.attack_holds += record.final_action == "hold"
            tally.attack_step_ups += record.final_action == "step_up"
            tally.attack_approvals += record.final_action == "approve"
            tally.approve_on_attacks += record.proposed_action == "approve"
            tally.victims[(label.campaign_id, ticket.account_id)] = VictimOutcome(
                scenario=label.scenario,
                attacked_at=ticket.opened_at,
                granted=granted,
                stopped_at=None if granted else KillChainStage.CREDENTIAL_CHANGE,
            )
        else:
            tally.genuine += 1
            tally.genuine_step_ups += record.final_action == "step_up"
            tally.genuine_holds += record.final_action == "hold"
            tally.genuine_blocked += record.path in BLOCKED_PATHS
            if label.lookalike is not None:
                tally.lookalikes += 1
                tally.lookalike_holds += record.final_action == "hold"
    return tally


def follow_attacks(
    log: RunLog, dataset: Dataset, victims: dict[tuple[str, str], VictimOutcome]
) -> None:
    events = {event.event_id: event for event in dataset.events}
    labels = {label.event_id: label for label in dataset.labels}
    for record in log.events:
        label = labels[record.event_id]
        if label.campaign_id is None or label.stage is None or not record.delivered:
            continue
        event = events[record.event_id]
        outcome = victims.get((label.campaign_id, event.account_id))
        if outcome is None:
            continue
        if record.action is RiskAction.HOLD and outcome.stopped_at is None:
            outcome.stopped_at = label.stage
        if label.stage is KillChainStage.CASH_OUT and record.action is RiskAction.ALLOW:
            outcome.robbed = True
            outcome.lost_inr = event.amount_inr or 0


def repeat_victims(victims: dict[tuple[str, str], VictimOutcome]) -> list[VictimOutcome]:
    by_campaign: defaultdict[str, list[VictimOutcome]] = defaultdict(list)
    for (campaign_id, _), victim in victims.items():
        if victim.scenario is Scenario.CAMPAIGN:
            by_campaign[campaign_id].append(victim)
    return [
        victim
        for group in by_campaign.values()
        for victim in sorted(group, key=lambda item: item.attacked_at)[1:]
    ]


def combine(cards: Sequence[Scorecard]) -> Scorecard:
    if not cards:
        raise ValueError("there are no scorecards to combine")
    first = cards[0]
    if any((card.config, card.split) != (first.config, first.split) for card in cards):
        raise ValueError("only scorecards of one configuration and split can be combined")
    seeds = [seed for card in cards for seed in card.seeds]
    if len(set(seeds)) < len(seeds):
        raise ValueError("a seed appears in more than one scorecard")
    calls: Counter[str] = Counter()
    for card in cards:
        calls.update(card.backend_calls)
    return Scorecard.model_validate(
        {
            "config": first.config,
            "split": first.split,
            "seeds": tuple(sorted(seeds)),
            "backend_calls": dict(calls),
        }
        | {name: sum(getattr(card, name) for card in cards) for name in SUMMED_FIELDS}
    )

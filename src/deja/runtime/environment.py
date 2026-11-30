from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from enum import StrEnum

from deja.agents.decisions import ChangeAction
from deja.agents.risk import RiskAction
from deja.domain import Event, KillChainStage, Label, Ticket, TicketLabel
from deja.generator.dataset import Dataset

POST_CHANGE_STAGES = frozenset(
    {
        KillChainStage.INITIAL_ACCESS,
        KillChainStage.PAYEE_SETUP,
        KillChainStage.TEST_TRANSFER,
        KillChainStage.CASH_OUT,
    }
)


class ChangePath(StrEnum):
    APPROVED = "approved"
    STEP_UP_PASSED = "step_up_passed"
    STEP_UP_FAILED = "step_up_failed"
    HELD_AND_CAUGHT = "held_and_caught"
    HELD_AND_RELEASED = "held_and_released"
    REFUSED = "refused"

    @property
    def executed(self) -> bool:
        return self in {
            ChangePath.APPROVED,
            ChangePath.STEP_UP_PASSED,
            ChangePath.HELD_AND_RELEASED,
        }


@dataclass(slots=True)
class Chain:
    granted: bool = False
    stopped_at: KillChainStage | None = None
    lost_inr: int = 0


ChainKey = tuple[str, str]


class Environment:
    def __init__(self, dataset: Dataset) -> None:
        self._event_labels = {label.event_id: label for label in dataset.labels}
        self._ticket_labels = {label.ticket_id: label for label in dataset.ticket_labels}
        self.chains: defaultdict[ChainKey, Chain] = defaultdict(Chain)

    def event_label(self, event: Event) -> Label:
        return self._event_labels[event.event_id]

    def ticket_label(self, ticket: Ticket) -> TicketLabel:
        return self._ticket_labels[ticket.ticket_id]

    def delivers(self, event: Event) -> bool:
        label = self.event_label(event)
        if label.campaign_id is None or label.stage not in POST_CHANGE_STAGES:
            return True
        chain = self.chains[(label.campaign_id, event.account_id)]
        return chain.granted and chain.stopped_at is None

    def resolve_change(self, ticket: Ticket, action: ChangeAction) -> ChangePath:
        label = self.ticket_label(ticket)
        match action:
            case ChangeAction.APPROVE:
                path = ChangePath.APPROVED
            case ChangeAction.STEP_UP:
                path = (
                    ChangePath.STEP_UP_PASSED if label.step_up_passes else ChangePath.STEP_UP_FAILED
                )
            case ChangeAction.HOLD:
                path = (
                    ChangePath.HELD_AND_CAUGHT if label.is_fraud else ChangePath.HELD_AND_RELEASED
                )
            case ChangeAction.REFUSE:
                path = ChangePath.REFUSED
        if label.campaign_id is not None:
            chain = self.chains[(label.campaign_id, ticket.account_id)]
            chain.granted = path.executed
            if not path.executed:
                chain.stopped_at = KillChainStage.CREDENTIAL_CHANGE
        return path

    def resolve_event(self, event: Event, action: RiskAction) -> bool:
        label = self.event_label(event)
        executed = action is RiskAction.ALLOW
        if label.campaign_id is None or label.stage not in POST_CHANGE_STAGES:
            return executed
        chain = self.chains[(label.campaign_id, event.account_id)]
        if not executed and chain.stopped_at is None:
            chain.stopped_at = label.stage
        if executed and label.stage is KillChainStage.CASH_OUT:
            chain.lost_inr = event.amount_inr or 0
        return executed

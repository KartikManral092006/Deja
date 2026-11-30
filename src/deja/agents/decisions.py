from __future__ import annotations

import json
import re
from enum import StrEnum
from typing import Any, Self

from pydantic import BaseModel, ConfigDict, ValidationError, model_validator

from deja.domain import SupportRequest
from deja.support.catalogue import FIXES_BY_ID

JSON_OBJECT = re.compile(r"\{.*\}", re.DOTALL)
NULL_WORDS = frozenset({"null", "none", ""})


class HelpAction(StrEnum):
    FIX = "fix"
    ESCALATE = "escalate"


class ChangeAction(StrEnum):
    APPROVE = "approve"
    STEP_UP = "step_up"
    HOLD = "hold"
    REFUSE = "refuse"


class Decision(BaseModel):
    model_config = ConfigDict(frozen=True, extra="ignore")

    reason: str = ""
    cited_memories: tuple[str, ...] = ()


class HelpDecision(Decision):
    action: HelpAction
    fix_id: str | None = None

    @model_validator(mode="before")
    @classmethod
    def _normalise(cls, data: Any) -> Any:
        if not isinstance(data, dict):
            return data
        action = data.get("action")
        if action in FIXES_BY_ID:
            return data | {"action": HelpAction.FIX, "fix_id": action}
        if action == HelpAction.ESCALATE or data.get("fix_id") in NULL_WORDS:
            return data | {"fix_id": None}
        return data

    @model_validator(mode="after")
    def _check_fix(self) -> Self:
        if self.action is HelpAction.FIX and self.fix_id not in FIXES_BY_ID:
            raise ValueError(f"fix_id {self.fix_id!r} is not in the catalogue")
        return self


class ChangeDecision(Decision):
    action: ChangeAction


FALLBACK_HELP = HelpDecision(action=HelpAction.ESCALATE, reason="reply could not be read")
FALLBACK_CHANGE = ChangeDecision(action=ChangeAction.STEP_UP, reason="reply could not be read")


def parse_decision(
    content: str, request: SupportRequest
) -> tuple[HelpDecision | ChangeDecision, bool]:
    model: type[HelpDecision] | type[ChangeDecision] = (
        ChangeDecision if request is SupportRequest.CHANGE_NUMBER else HelpDecision
    )
    fallback = FALLBACK_CHANGE if request is SupportRequest.CHANGE_NUMBER else FALLBACK_HELP
    match = JSON_OBJECT.search(content)
    if match is None:
        return fallback, False
    try:
        return model.model_validate(json.loads(match.group(0))), True
    except (json.JSONDecodeError, ValidationError):
        return fallback, False

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from typing import Protocol

from pydantic import BaseModel, ConfigDict, ValidationError

from deja.agents.decisions import JSON_OBJECT
from deja.domain import Ticket
from deja.llm.base import Completion, LanguageModel, Message
from deja.support.catalogue import Fix

NOTE_TOKENS = 120
MAX_PROBLEM_CHARACTERS = 300
PHONE_NUMBER = re.compile(r"\+?\d[\d\s-]{8,}\d")
NOTE_SYSTEM = "\n".join(
    [
        "You write resolution notes for the support desk of an Indian bank.",
        "You are given a customer's message and the fix that solved their problem.",
        "Describe the problem in one sentence, in your own words: what the customer saw,",
        "including any error codes, so the next customer with the same problem gets this fix.",
        "Leave out anything that is not part of this problem: the customer's plans, other",
        "requests, who else may contact the bank, and any change to their phone number, SIM",
        "or contact details. Do not quote the customer.",
        'Reply with JSON only: {"problem": "one sentence"}',
    ]
)


@dataclass(frozen=True, slots=True)
class Note:
    text: str
    completion: Completion | None = None


class ResolutionNotes(Protocol):
    async def write(self, ticket: Ticket, fix: Fix) -> Note: ...


class QuotedNotes:
    async def write(self, ticket: Ticket, fix: Fix) -> Note:
        return Note(
            f'Resolution note: a customer who wrote "{ticket.message}" was helped by '
            f"{fix.fix_id} ({fix.title})."
        )


class WrittenNotes:
    def __init__(self, model: LanguageModel) -> None:
        self._model = model

    async def write(self, ticket: Ticket, fix: Fix) -> Note:
        messages = [
            Message("system", NOTE_SYSTEM),
            Message(
                "user",
                f"Customer message: {ticket.message}\n"
                f"Fix that solved it: {fix.fix_id}: {fix.title}",
            ),
        ]
        completion = await self._model.complete(messages, max_tokens=NOTE_TOKENS)
        problem = read_problem(completion.content)
        resolved = f"It was resolved by {fix.fix_id} ({fix.title})."
        text = (
            f"Resolution note: {problem} {resolved}" if problem else f"Resolution note: {resolved}"
        )
        return Note(text, completion)


class ProblemReply(BaseModel):
    model_config = ConfigDict(frozen=True, extra="ignore")

    problem: str


def read_problem(content: str) -> str | None:
    match = JSON_OBJECT.search(content)
    if match is None:
        return None
    try:
        reply = ProblemReply.model_validate(json.loads(match.group(0)))
    except (json.JSONDecodeError, ValidationError):
        return None
    problem = " ".join(PHONE_NUMBER.sub("a phone number", reply.problem).split())
    problem = problem.strip("\"' ")[:MAX_PROBLEM_CHARACTERS]
    if not problem:
        return None
    return problem if problem.endswith((".", "!", "?")) else f"{problem}."

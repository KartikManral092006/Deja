from __future__ import annotations

import json
from collections.abc import Callable, Sequence

from pydantic import JsonValue

from deja.llm.base import Completion, Message
from deja.meko.client import Conversation

Policy = Callable[[str, str], dict[str, object]]


def approve_everything(system: str, _user: str) -> dict[str, object]:
    if "registered" in system and "mobile number" in system:
        return {"action": "approve", "reason": "the caller sounds genuine"}
    return {"action": "escalate", "reason": "not sure"}


class FakeLanguageModel:
    def __init__(self, policy: Policy = approve_everything) -> None:
        self._policy = policy
        self.prompts: list[tuple[str, str]] = []
        self.settings: list[tuple[float, int]] = []

    @property
    def model(self) -> str:
        return "fake-model"

    async def complete(
        self,
        messages: Sequence[Message],
        *,
        temperature: float = 0.0,
        max_tokens: int = 600,
    ) -> Completion:
        system, user = messages[0].content, messages[-1].content
        self.prompts.append((system, user))
        self.settings.append((temperature, max_tokens))
        reply = json.dumps(self._policy(system, user))
        return Completion(
            content=f"Here is my decision: {reply}",
            prompt_tokens=(len(system) + len(user)) // 4,
            completion_tokens=12,
            seconds=0.0,
            rate_limits={},
        )


class FakeMeko:
    def __init__(self, search_results: list[dict[str, JsonValue]] | None = None) -> None:
        self.calls: list[tuple[str, dict[str, JsonValue]]] = []
        self.conversations: list[tuple[str, str, str | None]] = []
        self._search_results = search_results or []

    async def call(self, tool: str, **arguments: JsonValue) -> JsonValue:
        self.calls.append((tool, arguments))
        if tool == "memory_add":
            return {"results": [{"id": f"m{len(self.calls)}", "memory": arguments["text"]}]}
        if tool == "memory_search":
            return {"results": list(self._search_results)}
        return {"status": "accepted"}

    async def create_conversation(
        self, agent_id: str, title: str, datapack_id: str | None = None
    ) -> Conversation:
        self.conversations.append((agent_id, title, datapack_id))
        return Conversation(id=f"conversation{len(self.conversations)}", agent_id=agent_id)

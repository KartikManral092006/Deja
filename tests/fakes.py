from __future__ import annotations

import base64
import json
from collections.abc import Callable, Mapping, Sequence

from pydantic import JsonValue

from deja.cases import content_hash
from deja.llm.base import Completion, Message
from deja.meko.client import Conversation, DatapackSummary, MekoError
from deja.meko.retry import RetryPolicy

Policy = Callable[[str, str], dict[str, object]]
NO_WAIT = RetryPolicy(transient_wait_seconds=0.0, rate_limit_wait_seconds=0.0)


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
    def __init__(
        self,
        search_results: list[dict[str, JsonValue]] | None = None,
        failures: Mapping[str, Sequence[MekoError | None]] | None = None,
        *,
        knowledge_results: list[dict[str, JsonValue]] | None = None,
        index_states: Sequence[str] = ("completed",),
        stored_hash: str | None = None,
    ) -> None:
        self.calls: list[tuple[str, dict[str, JsonValue]]] = []
        self.conversations: list[tuple[str, str, str | None]] = []
        self.datapacks: dict[str, str] = {}
        self.deleted: list[str] = []
        self.documents: dict[str, bytes] = {}
        self.artifacts: dict[str, bytes] = {}
        self._search_results = search_results or []
        self._knowledge_results = knowledge_results or []
        self._index_states = tuple(index_states)
        self._polls: dict[str, int] = {}
        self._stored_hash = stored_hash
        self._failures = {tool: list(errors) for tool, errors in (failures or {}).items()}
        self._created = 0

    def tools(self, name: str) -> list[dict[str, JsonValue]]:
        return [arguments for tool, arguments in self.calls if tool == name]

    async def call(self, tool: str, **arguments: JsonValue) -> JsonValue:
        self.calls.append((tool, arguments))
        pending = self._failures.get(tool)
        failure = pending.pop(0) if pending else None
        if failure is not None:
            raise failure
        handlers: dict[str, Callable[[Mapping[str, JsonValue]], JsonValue]] = {
            "memory_add": self._added,
            "memory_search": lambda _: {"results": list(self._search_results)},
            "knowledgebase_upload_document": self._upload_slot,
            "knowledgebase_document_status": self._document_status,
            "knowledgebase_search": lambda _: {"results": list(self._knowledge_results)},
            "artifact_put": self._stored_artifact,
        }
        handler = handlers.get(tool)
        return handler(arguments) if handler is not None else {"status": "accepted"}

    async def upload(
        self, url: str, fields: Mapping[str, str], filename: str, body: bytes, content_type: str
    ) -> None:
        self.calls.append(("s3_post", {"url": url, "filename": filename, "type": content_type}))
        self.documents[fields["key"]] = body

    def _added(self, arguments: Mapping[str, JsonValue]) -> JsonValue:
        return {"results": [{"id": f"m{len(self.calls)}", "memory": arguments["text"]}]}

    def _stored_artifact(self, arguments: Mapping[str, JsonValue]) -> JsonValue:
        content = base64.b64decode(str(arguments["content_base64"]))
        digest = self._stored_hash or content_hash(content)
        self.artifacts[digest] = content
        return {"artifact_id": f"artifact{len(self.artifacts)}", "content_hash": digest}

    def _upload_slot(self, arguments: Mapping[str, JsonValue]) -> JsonValue:
        key = f"{arguments['datapack_id']}/{arguments['content_hash']}/{arguments['filename']}"
        if key in self.documents:
            return {"key": key, "already_uploaded": True}
        return {
            "key": key,
            "already_uploaded": False,
            "url": "https://s3.test",
            "fields": {"key": key},
        }

    def _document_status(self, arguments: Mapping[str, JsonValue]) -> JsonValue:
        key = str(arguments["document_key"])
        if key not in self.documents:
            return {"state": "awaiting_upload", "message": "No bytes have arrived yet."}
        polls = self._polls.get(key, 0)
        self._polls[key] = polls + 1
        state = self._index_states[min(polls, len(self._index_states) - 1)]
        return {"state": state, "message": f"The file is {state}."}

    async def list_datapacks(self, conversation_id: str) -> list[DatapackSummary]:
        await self.call("datapack_list", conversation_id=conversation_id)
        return [
            DatapackSummary(datapack_id=datapack_id, datapack_name=name)
            for datapack_id, name in self.datapacks.items()
        ]

    async def create_conversation(
        self, agent_id: str, title: str, datapack_id: str | None = None
    ) -> Conversation:
        self.conversations.append((agent_id, title, datapack_id))
        return Conversation(id=f"conversation{len(self.conversations)}", agent_id=agent_id)

    async def create_datapack(self, name: str, conversation_id: str) -> DatapackSummary:
        await self.call("datapack_create", name=name, conversation_id=conversation_id)
        self._created += 1
        datapack_id = f"dp{self._created}"
        self.datapacks[datapack_id] = name
        return DatapackSummary(datapack_id=datapack_id, datapack_name=name)

    async def delete_datapack(self, datapack_id: str, conversation_id: str) -> None:
        await self.call("datapack_delete", datapack_id=datapack_id, conversation_id=conversation_id)
        del self.datapacks[datapack_id]
        self.deleted.append(datapack_id)

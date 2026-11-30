from __future__ import annotations

import asyncio
import json

import pytest
from pydantic import JsonValue

from deja.meko.client import DatapackSummary, MekoClient, MekoError, decode_payload


def test_decode_payload_unwraps_a_json_string_result() -> None:
    inner = {"id": "abc", "agent_id": "deja:spike"}
    assert decode_payload(json.dumps({"result": json.dumps(inner)})) == inner


def test_decode_payload_keeps_plain_json() -> None:
    assert decode_payload('[{"datapack_id": "1"}]') == [{"datapack_id": "1"}]


def test_decode_payload_keeps_a_non_string_result() -> None:
    assert decode_payload('{"result": [1, 2]}') == {"result": [1, 2]}


async def call_without_connecting() -> None:
    await MekoClient("https://example.invalid/mcp", "key").call("datapack_list")


def test_calls_require_an_open_connection() -> None:
    with pytest.raises(MekoError, match="not connected"):
        asyncio.run(call_without_connecting())


class ReplyingClient(MekoClient):
    def __init__(self, reply: JsonValue) -> None:
        super().__init__("https://example.invalid/mcp", "key")
        self._reply = reply
        self.calls: list[tuple[str, dict[str, JsonValue]]] = []

    async def call(self, tool: str, **arguments: JsonValue) -> JsonValue:
        self.calls.append((tool, arguments))
        return self._reply


@pytest.mark.parametrize(
    "reply",
    [
        {"datapack_id": "dp1", "agent_id": "meko_agent", "name": "deja-run-desk"},
        {"datapack_id": "dp1", "datapack_name": "deja-run-desk"},
    ],
)
def test_created_datapacks_need_only_their_id(reply: JsonValue) -> None:
    client = ReplyingClient(reply)
    created = asyncio.run(client.create_datapack("deja-run-desk", "trace"))
    assert created == DatapackSummary(datapack_id="dp1", datapack_name="deja-run-desk")
    assert client.calls == [
        ("datapack_create", {"name": "deja-run-desk", "conversation_id": "trace"})
    ]

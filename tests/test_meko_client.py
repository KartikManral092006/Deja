from __future__ import annotations

import asyncio
import json

import pytest

from deja.meko.client import MekoClient, MekoError, decode_payload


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

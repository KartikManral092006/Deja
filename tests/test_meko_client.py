from __future__ import annotations

import asyncio
import json
import socket

import httpx2
import pytest
from pydantic import JsonValue

from deja.meko.client import (
    DatapackSummary,
    MekoClient,
    MekoError,
    decode_payload,
    meko_http_client,
)


def test_decode_payload_unwraps_a_json_string_result() -> None:
    inner = {"id": "abc", "agent_id": "deja:spike"}
    assert decode_payload(json.dumps({"result": json.dumps(inner)})) == inner


def test_decode_payload_keeps_plain_json() -> None:
    assert decode_payload('[{"datapack_id": "1"}]') == [{"datapack_id": "1"}]


def test_decode_payload_keeps_a_non_string_result() -> None:
    assert decode_payload('{"result": [1, 2]}') == {"result": [1, 2]}


def free_port() -> int:
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        port: int = probe.getsockname()[1]
        return port


async def answer_ok(reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
    await reader.readuntil(b"\r\n\r\n")
    writer.write(b"HTTP/1.1 200 OK\r\nContent-Length: 0\r\nConnection: close\r\n\r\n")
    await writer.drain()
    writer.close()


async def reach_server_that_starts_late(connect_retries: int) -> int:
    port = free_port()

    async def listen_later() -> asyncio.Server:
        await asyncio.sleep(0.3)
        return await asyncio.start_server(answer_ok, "127.0.0.1", port)

    starting = asyncio.create_task(listen_later())
    try:
        async with meko_http_client("key", connect_retries=connect_retries) as client:
            response = await client.get(f"http://127.0.0.1:{port}/")
        return response.status_code
    finally:
        server = await starting
        server.close()
        await server.wait_closed()


def test_meko_requests_wait_for_the_network_to_come_back() -> None:
    assert asyncio.run(reach_server_that_starts_late(connect_retries=4)) == 200


def test_without_connect_retries_one_dropped_connection_ends_the_request() -> None:
    with pytest.raises(httpx2.ConnectError):
        asyncio.run(reach_server_that_starts_late(connect_retries=0))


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

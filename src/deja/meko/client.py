from __future__ import annotations

import json
from contextlib import AsyncExitStack
from types import TracebackType
from typing import Self

import httpx2
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client
from mcp_types import CallToolResult, TextContent
from pydantic import BaseModel, ConfigDict, JsonValue, TypeAdapter


class MekoError(RuntimeError):
    def __init__(self, message: str, code: str | None = None) -> None:
        super().__init__(message)
        self.code = code


class MekoRecord(BaseModel):
    model_config = ConfigDict(frozen=True, extra="ignore")


class Conversation(MekoRecord):
    id: str
    agent_id: str | None = None


class DatapackSummary(MekoRecord):
    datapack_id: str
    datapack_name: str


class CreatedDatapack(MekoRecord):
    datapack_id: str


DATAPACK_LIST = TypeAdapter(list[DatapackSummary])
REQUEST_TIMEOUT = httpx2.Timeout(30.0, read=300.0)
CONNECT_RETRIES = 10


def meko_http_client(api_key: str, *, connect_retries: int = CONNECT_RETRIES) -> httpx2.AsyncClient:
    return httpx2.AsyncClient(
        headers={"Authorization": f"Bearer {api_key}"},
        timeout=REQUEST_TIMEOUT,
        transport=httpx2.AsyncHTTPTransport(retries=connect_retries),
    )


class MekoClient:
    def __init__(self, url: str, api_key: str) -> None:
        self._url = url
        self._api_key = api_key
        self._stack = AsyncExitStack()
        self._session: ClientSession | None = None

    async def __aenter__(self) -> Self:
        http_client = await self._stack.enter_async_context(meko_http_client(self._api_key))
        read, write = await self._stack.enter_async_context(
            streamable_http_client(self._url, http_client=http_client)
        )
        self._session = await self._stack.enter_async_context(ClientSession(read, write))
        await self._session.initialize()
        return self

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        self._session = None
        await self._stack.aclose()

    async def tool_names(self) -> list[str]:
        listing = await self._require_session().list_tools()
        return [tool.name for tool in listing.tools]

    async def call(self, tool: str, **arguments: JsonValue) -> JsonValue:
        result = await self._require_session().call_tool(tool, dict(arguments))
        if not isinstance(result, CallToolResult):
            raise MekoError(f"{tool} returned an unexpected result type")
        text = "".join(block.text for block in result.content if isinstance(block, TextContent))
        if result.is_error:
            raise MekoError(f"{tool} failed: {text}")
        payload = decode_payload(text)
        if isinstance(payload, dict) and "error" in payload:
            code = payload["error"]
            raise MekoError(
                f"{tool} returned {code}: {payload.get('detail', '')}",
                code=code if isinstance(code, str) else None,
            )
        return payload

    async def create_conversation(
        self,
        agent_id: str,
        title: str,
        datapack_id: str | None = None,
    ) -> Conversation:
        payload = await self.call(
            "conversation_create", agent_id=agent_id, title=title, datapack_id=datapack_id
        )
        return Conversation.model_validate(payload)

    async def list_datapacks(self, conversation_id: str) -> list[DatapackSummary]:
        payload = await self.call("datapack_list", conversation_id=conversation_id)
        return DATAPACK_LIST.validate_python(payload)

    async def create_datapack(self, name: str, conversation_id: str) -> DatapackSummary:
        payload = await self.call("datapack_create", name=name, conversation_id=conversation_id)
        created = CreatedDatapack.model_validate(payload)
        return DatapackSummary(datapack_id=created.datapack_id, datapack_name=name)

    async def delete_datapack(self, datapack_id: str, conversation_id: str) -> None:
        await self.call("datapack_delete", datapack_id=datapack_id, conversation_id=conversation_id)

    def _require_session(self) -> ClientSession:
        if self._session is None:
            raise MekoError("MekoClient is not connected; use it with 'async with'")
        return self._session


def decode_payload(text: str) -> JsonValue:
    payload: JsonValue = json.loads(text)
    while isinstance(payload, dict) and set(payload) == {"result"}:
        inner = payload["result"]
        if not isinstance(inner, str):
            break
        payload = json.loads(inner)
    return payload

from __future__ import annotations

import asyncio
from collections import Counter
from dataclasses import dataclass
from typing import Protocol

from pydantic import JsonValue

from deja.meko.client import MekoError

QUOTA_REACHED = "free_tier_limit_reached"
RATE_LIMITED = "PAT_RATE_LIMITED"
NOT_TRANSIENT = frozenset({QUOTA_REACHED, RATE_LIMITED})
RETRYABLE_TOOLS = frozenset(
    {
        "artifact_put",
        "conversation_add_message",
        "knowledgebase_document_status",
        "knowledgebase_search",
        "memory_add",
        "memory_get_by_id",
        "memory_search",
    }
)


@dataclass(frozen=True, slots=True)
class RetryPolicy:
    transient_wait_seconds: float = 3.0
    rate_limit_wait_seconds: float = 60.0
    rate_limit_attempts: int = 3


DEFAULT_RETRY = RetryPolicy()


class ToolCaller(Protocol):
    async def call(self, tool: str, **arguments: JsonValue) -> JsonValue: ...


async def call_with_retry(
    client: ToolCaller,
    tool: str,
    calls: Counter[str],
    retry: RetryPolicy,
    **arguments: JsonValue,
) -> JsonValue:
    rate_limited = 0
    retried = False
    while True:
        calls[tool] += 1
        try:
            return await client.call(tool, **arguments)
        except MekoError as error:
            if error.code == RATE_LIMITED and rate_limited < retry.rate_limit_attempts:
                rate_limited += 1
                await asyncio.sleep(retry.rate_limit_wait_seconds)
            elif error.code not in NOT_TRANSIENT and tool in RETRYABLE_TOOLS and not retried:
                retried = True
                await asyncio.sleep(retry.transient_wait_seconds)
            else:
                raise

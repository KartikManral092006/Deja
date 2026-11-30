from __future__ import annotations

import asyncio
import time
from collections.abc import Sequence
from types import TracebackType
from typing import Self

import httpx2

from deja.llm.base import Completion, LlmError, Message
from deja.settings import Endpoint

MAX_ATTEMPTS = 5
DEFAULT_RETRY_SECONDS = 5.0
MAX_RETRY_SECONDS = 90.0
RATE_LIMIT_HEADERS = (
    "x-ratelimit-limit-requests",
    "x-ratelimit-limit-tokens",
    "x-ratelimit-remaining-requests",
    "x-ratelimit-remaining-tokens",
)


class ChatClient:
    def __init__(
        self,
        base_url: str,
        api_key: str,
        model: str,
        timeout: float = 60.0,
        pause_seconds: float = 0.0,
    ) -> None:
        self._model = model
        self._pause = pause_seconds
        self._http = httpx2.AsyncClient(
            base_url=base_url,
            headers={"Authorization": f"Bearer {api_key}"},
            timeout=timeout,
        )

    @classmethod
    def for_endpoint(cls, endpoint: Endpoint) -> ChatClient:
        return cls(
            endpoint.base_url,
            endpoint.api_key,
            endpoint.model,
            endpoint.timeout,
            endpoint.pause_seconds,
        )

    @property
    def model(self) -> str:
        return self._model

    async def __aenter__(self) -> Self:
        return self

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        await self._http.aclose()

    async def available_models(self) -> list[str]:
        response = await self._http.get("/models")
        listing = response.raise_for_status().json()
        return sorted(model["id"] for model in listing["data"])

    async def complete(
        self,
        messages: Sequence[Message],
        *,
        temperature: float = 0.0,
        max_tokens: int = 600,
    ) -> Completion:
        payload = {
            "model": self._model,
            "temperature": temperature,
            "max_tokens": max_tokens,
            "messages": [
                {"role": message.role, "content": message.content} for message in messages
            ],
        }
        for _ in range(MAX_ATTEMPTS):
            started = time.perf_counter()
            response = await self._http.post("/chat/completions", json=payload)
            if response.status_code == httpx2.codes.TOO_MANY_REQUESTS:
                delay = retry_delay(response.headers.get("retry-after"))
                if delay > MAX_RETRY_SECONDS:
                    raise LlmError(
                        f"the provider asked to wait {delay:.0f} seconds, so its quota is "
                        "spent for now; cached answers let a rerun resume"
                    )
                await asyncio.sleep(delay)
                continue
            response.raise_for_status()
            body = response.json()
            elapsed = time.perf_counter() - started
            if self._pause:
                await asyncio.sleep(self._pause)
            return Completion(
                content=body["choices"][0]["message"]["content"] or "",
                prompt_tokens=body["usage"]["prompt_tokens"],
                completion_tokens=body["usage"]["completion_tokens"],
                seconds=elapsed,
                rate_limits={name: response.headers.get(name, "?") for name in RATE_LIMIT_HEADERS},
            )
        raise LlmError(f"the provider kept rate-limiting after {MAX_ATTEMPTS} attempts")


def retry_delay(header: str | None) -> float:
    try:
        return max(float(header), 0.0) if header is not None else DEFAULT_RETRY_SECONDS
    except ValueError:
        return DEFAULT_RETRY_SECONDS

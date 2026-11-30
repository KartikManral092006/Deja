from __future__ import annotations

import time
from collections.abc import Sequence
from dataclasses import dataclass
from types import TracebackType
from typing import Literal, Self

import httpx2

MAX_ATTEMPTS = 5
DEFAULT_RETRY_SECONDS = 5.0
RATE_LIMIT_HEADERS = (
    "x-ratelimit-limit-requests",
    "x-ratelimit-limit-tokens",
    "x-ratelimit-remaining-requests",
    "x-ratelimit-remaining-tokens",
)

Role = Literal["system", "user", "assistant"]


class LlmError(RuntimeError):
    pass


@dataclass(frozen=True, slots=True)
class Message:
    role: Role
    content: str


@dataclass(frozen=True, slots=True)
class Completion:
    content: str
    prompt_tokens: int
    completion_tokens: int
    seconds: float
    rate_limits: dict[str, str]

    @property
    def total_tokens(self) -> int:
        return self.prompt_tokens + self.completion_tokens


class GroqClient:
    def __init__(self, base_url: str, api_key: str, model: str, timeout: float = 60.0) -> None:
        self.model = model
        self._http = httpx2.Client(
            base_url=base_url,
            headers={"Authorization": f"Bearer {api_key}"},
            timeout=timeout,
        )

    def __enter__(self) -> Self:
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        self._http.close()

    def available_models(self) -> list[str]:
        listing = self._http.get("/models").raise_for_status().json()
        return sorted(model["id"] for model in listing["data"])

    def complete(
        self,
        messages: Sequence[Message],
        *,
        temperature: float = 0.0,
        max_tokens: int = 600,
    ) -> Completion:
        payload = {
            "model": self.model,
            "temperature": temperature,
            "max_tokens": max_tokens,
            "messages": [
                {"role": message.role, "content": message.content} for message in messages
            ],
        }
        for _ in range(MAX_ATTEMPTS):
            started = time.perf_counter()
            response = self._http.post("/chat/completions", json=payload)
            if response.status_code == httpx2.codes.TOO_MANY_REQUESTS:
                time.sleep(retry_delay(response.headers.get("retry-after")))
                continue
            response.raise_for_status()
            body = response.json()
            return Completion(
                content=body["choices"][0]["message"]["content"] or "",
                prompt_tokens=body["usage"]["prompt_tokens"],
                completion_tokens=body["usage"]["completion_tokens"],
                seconds=time.perf_counter() - started,
                rate_limits={name: response.headers.get(name, "?") for name in RATE_LIMIT_HEADERS},
            )
        raise LlmError(f"Groq kept rate-limiting after {MAX_ATTEMPTS} attempts")


def retry_delay(header: str | None) -> float:
    try:
        return max(float(header), 0.0) if header is not None else DEFAULT_RETRY_SECONDS
    except ValueError:
        return DEFAULT_RETRY_SECONDS

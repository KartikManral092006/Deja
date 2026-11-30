from __future__ import annotations

import hashlib
import json
from collections.abc import Sequence
from dataclasses import asdict, replace
from pathlib import Path

from deja.llm.base import Completion, LanguageModel, Message


class CachedLanguageModel:
    def __init__(self, inner: LanguageModel, directory: Path) -> None:
        self._inner = inner
        self._directory = directory
        self.hits = 0
        self.misses = 0

    @property
    def model(self) -> str:
        return self._inner.model

    async def complete(
        self,
        messages: Sequence[Message],
        *,
        temperature: float = 0.0,
        max_tokens: int = 600,
    ) -> Completion:
        path = self._directory / f"{self._key(messages, temperature, max_tokens)}.json"
        if path.is_file():
            self.hits += 1
            return replace(Completion(**json.loads(path.read_text())), cached=True)
        completion = await self._inner.complete(
            messages, temperature=temperature, max_tokens=max_tokens
        )
        self.misses += 1
        self._directory.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(asdict(completion)))
        return completion

    def _key(self, messages: Sequence[Message], temperature: float, max_tokens: int) -> str:
        request = {
            "model": self._inner.model,
            "temperature": temperature,
            "max_tokens": max_tokens,
            "messages": [asdict(message) for message in messages],
        }
        return hashlib.sha256(json.dumps(request, sort_keys=True).encode()).hexdigest()

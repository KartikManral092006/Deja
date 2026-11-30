from __future__ import annotations

import re
from pathlib import Path

from deja.configs import ConfigName, build_system
from deja.generator.config import Split
from deja.generator.dataset import Dataset
from deja.llm.cache import CachedLanguageModel
from deja.llm.chat import ChatClient
from deja.memory.local import LocalBackend
from deja.runtime.log import RunLog
from deja.runtime.runner import Runner
from deja.settings import Provider, Settings

TOKENS_PER_CALL_ESTIMATE = 650
CACHE_DIRECTORY = Path(".cache/llm")
SCRIPTED_DIRECTORY = "scripted"


def estimated_tokens(dataset: Dataset) -> int:
    return len(dataset.tickets) * TOKENS_PER_CALL_ESTIMATE


def run_path(directory: Path, config: ConfigName, split: Split, seed: int, model: str) -> Path:
    folder = model_slug(model) if config.uses_model else SCRIPTED_DIRECTORY
    return directory / folder / f"{config.value}-{split.value}-seed-{seed}.json"


def model_slug(model: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", model.casefold()).strip("-")


async def execute(
    config: ConfigName,
    dataset: Dataset,
    settings: Settings,
    provider: Provider | None = None,
    cache_directory: Path = CACHE_DIRECTORY,
) -> RunLog:
    if not config.uses_model:
        return await Runner(dataset, build_system(config, dataset)).run()
    async with ChatClient.for_endpoint(settings.endpoint(provider)) as client:
        model = CachedLanguageModel(client, cache_directory)
        backend = LocalBackend() if config.uses_memory else None
        system = build_system(
            config,
            dataset,
            model=model,
            backend=backend,
            backend_name="local" if backend is not None else None,
        )
        return await Runner(dataset, system).run()

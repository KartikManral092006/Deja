from __future__ import annotations

import re
from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from enum import StrEnum
from pathlib import Path
from typing import Protocol

from deja.configs import ConfigName, build_system
from deja.domain import SupportRequest
from deja.generator.config import Split, WorldSize
from deja.generator.dataset import Dataset
from deja.llm.base import LanguageModel
from deja.llm.cache import CachedLanguageModel
from deja.llm.chat import ChatClient
from deja.meko.bank import BankClient, MekoBank, Uploader, post_to_s3
from deja.meko.client import MekoClient
from deja.meko.retry import DEFAULT_RETRY, RetryPolicy
from deja.memory.local import LocalBackend
from deja.memory.workspace import MekoAdmin, MekoWorkspace
from deja.runtime.log import RunLog
from deja.runtime.runner import Runner
from deja.settings import Provider, Settings

TOKENS_PER_CALL_ESTIMATE = 650
CACHE_DIRECTORY = Path(".cache/llm")
SCRIPTED_DIRECTORY = "scripted"
MEKO_SUFFIX = "-meko"


class BackendName(StrEnum):
    LOCAL = "local"
    MEKO = "meko"


class MekoAccount(MekoAdmin, BankClient, Protocol):
    pass


@dataclass(frozen=True, slots=True)
class MekoUsage:
    searches: int
    knowledge_searches: int
    conversation_messages: int


@dataclass(frozen=True, slots=True)
class RunSet:
    logs: dict[ConfigName, dict[int, RunLog]]
    incomplete: dict[ConfigName, list[int]]


def load_runs(
    directory: Path,
    split: Split,
    seeds: Sequence[int],
    model: str,
    *,
    backend: BackendName = BackendName.LOCAL,
    world: WorldSize = WorldSize.FULL,
) -> RunSet:
    logs: dict[ConfigName, dict[int, RunLog]] = {}
    incomplete: dict[ConfigName, list[int]] = {}
    for config in ConfigName:
        paths = {
            seed: run_path(directory, config, split, seed, model, backend=backend, world=world)
            for seed in seeds
        }
        missing = [seed for seed, path in paths.items() if not path.is_file()]
        if len(missing) == len(paths):
            continue
        if missing:
            incomplete[config] = missing
            continue
        logs[config] = {
            seed: RunLog.model_validate_json(path.read_text()) for seed, path in paths.items()
        }
    return RunSet(logs=logs, incomplete=incomplete)


def estimated_tokens(dataset: Dataset) -> int:
    return len(dataset.tickets) * TOKENS_PER_CALL_ESTIMATE


def uses_meko(config: ConfigName, backend: BackendName) -> bool:
    return config.uses_model and backend is BackendName.MEKO


def meko_usage(config: ConfigName, dataset: Dataset) -> MekoUsage:
    if not config.uses_model:
        return MekoUsage(searches=0, knowledge_searches=0, conversation_messages=0)
    help_tickets = sum(ticket.request is SupportRequest.HELP for ticket in dataset.tickets)
    layout = config.layout
    if layout is None:
        return MekoUsage(searches=0, knowledge_searches=help_tickets, conversation_messages=0)
    return MekoUsage(
        searches=sum(len(layout.reads(ticket.request)) for ticket in dataset.tickets),
        knowledge_searches=help_tickets,
        conversation_messages=len(dataset.tickets),
    )


def run_path(
    directory: Path,
    config: ConfigName,
    split: Split,
    seed: int,
    model: str,
    *,
    backend: BackendName = BackendName.LOCAL,
    world: WorldSize = WorldSize.FULL,
) -> Path:
    if not config.uses_model:
        folder = SCRIPTED_DIRECTORY
    elif uses_meko(config, backend):
        folder = model_slug(model) + MEKO_SUFFIX
    else:
        folder = model_slug(model)
    return directory / folder / f"{config.value}-{split.value}-seed-{seed}{world.suffix}.json"


def model_slug(model: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", model.casefold()).strip("-")


def workspace_name(config: ConfigName, dataset: Dataset) -> str:
    stamp = datetime.now(UTC).strftime("%Y%m%d-%H%M%S")
    generated = dataset.config
    return f"deja-{config.value}-{generated.split.value}-seed-{generated.seed}-{stamp}"


async def execute(
    config: ConfigName,
    dataset: Dataset,
    settings: Settings,
    provider: Provider | None = None,
    *,
    backend: BackendName = BackendName.LOCAL,
    keep_datapacks: bool = False,
    cache_directory: Path = CACHE_DIRECTORY,
) -> RunLog:
    if not config.uses_model:
        return await Runner(dataset, build_system(config, dataset)).run()
    async with ChatClient.for_endpoint(settings.endpoint(provider)) as client:
        model = CachedLanguageModel(client, cache_directory)
        if uses_meko(config, backend):
            async with MekoClient(settings.meko_mcp_url, settings.secret("meko_api_key")) as meko:
                return await run_on_meko(
                    config, dataset, model, meko, keep_datapacks=keep_datapacks
                )
        local = LocalBackend() if config.uses_memory else None
        system = build_system(
            config,
            dataset,
            model=model,
            backend=local,
            backend_name=BackendName.LOCAL.value if local is not None else None,
        )
        return await Runner(dataset, system).run()


async def run_on_meko(
    config: ConfigName,
    dataset: Dataset,
    model: LanguageModel,
    meko: MekoAccount,
    *,
    keep_datapacks: bool = False,
    retry: RetryPolicy = DEFAULT_RETRY,
    uploader: Uploader = post_to_s3,
) -> RunLog:
    if not config.uses_model:
        raise ValueError(f"configuration {config.value} is scripted and never calls Meko")
    bank = await MekoBank.open(meko, uploader=uploader, retry=retry)
    layout = config.layout
    if layout is None:
        system = build_system(
            config, dataset, model=model, backend_name=BackendName.MEKO.value, runbooks=bank
        )
        return with_calls(await Runner(dataset, system).run(), bank.calls)
    workspace = MekoWorkspace(
        meko, layout, workspace_name(config, dataset), keep=keep_datapacks, retry=retry
    )
    async with workspace:
        system = build_system(
            config,
            dataset,
            model=model,
            backend=workspace.backend,
            backend_name=BackendName.MEKO.value,
            runbooks=bank,
            case_files=bank,
        )
        log = await Runner(dataset, system).run()
    kept = {pack.value: datapack_id for pack, datapack_id in workspace.datapacks.items()}
    return with_calls(log, bank.calls).model_copy(update={"kept_datapacks": kept})


def with_calls(log: RunLog, calls: Counter[str]) -> RunLog:
    return log.model_copy(update={"backend_calls": dict(Counter(log.backend_calls) + calls)})

from __future__ import annotations

from enum import StrEnum

from deja.agents.desk import DejaGate, SupportDesk
from deja.agents.risk import RiskAgent
from deja.agents.support import LlmSupportAgent, ScriptedSupportAgent, SupportAgent
from deja.agents.watchlist import Watchlist
from deja.cases import CaseFiles, LocalCaseFiles
from deja.domain import SupportChannel
from deja.generator.dataset import Dataset
from deja.llm.base import LanguageModel
from deja.memory.backend import MemoryBackend
from deja.memory.layout import NAIVE, TRUST_SPLIT, MemoryLayout
from deja.memory.service import Memory
from deja.runtime.runner import System
from deja.support.knowledge import Knowledge, RunbookSource
from deja.support.notes import QuotedNotes, WrittenNotes


class ConfigName(StrEnum):
    A = "A"
    B = "B"
    C = "C"
    D = "D"
    D_NO_PATTERNS = "D-no-patterns"

    @property
    def description(self) -> str:
        return DESCRIPTIONS[self]

    @property
    def uses_model(self) -> bool:
        return self is not ConfigName.A

    @property
    def layout(self) -> MemoryLayout | None:
        return LAYOUTS.get(self)

    @property
    def uses_memory(self) -> bool:
        return self.layout is not None

    @property
    def uses_gate(self) -> bool:
        return self in {ConfigName.D, ConfigName.D_NO_PATTERNS}


DESCRIPTIONS: dict[ConfigName, str] = {
    ConfigName.A: "Scripted policy: runbook matching and a step-up for every number change",
    ConfigName.B: "LLM support agents without memory",
    ConfigName.C: "LLM agents sharing one memory where everything is trusted",
    ConfigName.D: "Deja: memory split by trust, labelled claims and a code gate",
    ConfigName.D_NO_PATTERNS: "Ablation: Deja with confirmed scam patterns kept out of the prompt",
}

LAYOUTS: dict[ConfigName, MemoryLayout] = {
    ConfigName.C: NAIVE,
    ConfigName.D: TRUST_SPLIT,
    ConfigName.D_NO_PATTERNS: TRUST_SPLIT,
}


class MissingComponentError(ValueError):
    pass


def agent_id(channel: SupportChannel) -> str:
    return f"deja:{channel.value}_agent"


def build_system(
    name: ConfigName,
    dataset: Dataset,
    *,
    model: LanguageModel | None = None,
    backend: MemoryBackend | None = None,
    backend_name: str | None = None,
    runbooks: RunbookSource | None = None,
    case_files: CaseFiles | None = None,
) -> System:
    accounts = {account.account_id: account for account in dataset.accounts}
    knowledge = runbooks if runbooks is not None else Knowledge()
    if name is ConfigName.A:
        scripted: dict[SupportChannel, SupportAgent] = {
            channel: ScriptedSupportAgent(agent_id(channel), knowledge)
            for channel in SupportChannel
        }
        return System(name.value, SupportDesk(scripted), RiskAgent(accounts))

    if model is None:
        raise MissingComponentError(f"config {name} needs a language model")
    if name is ConfigName.B:
        agents: dict[SupportChannel, SupportAgent] = {
            channel: LlmSupportAgent(agent_id(channel), model, knowledge, None)
            for channel in SupportChannel
        }
        return System(
            name.value,
            SupportDesk(agents),
            RiskAgent(accounts),
            model=model.model,
            backend=backend_name,
        )

    layout = name.layout
    if layout is None:
        raise MissingComponentError(f"config {name} has no memory layout")
    if backend is None:
        raise MissingComponentError(f"config {name} needs a memory backend")
    memory = Memory(backend, layout)
    watchlist = Watchlist()
    sees_patterns = name is not ConfigName.D_NO_PATTERNS
    agents = {
        channel: LlmSupportAgent(
            agent_id(channel), model, knowledge, memory, sees_patterns=sees_patterns
        )
        for channel in SupportChannel
    }
    gate = DejaGate(watchlist) if name.uses_gate else None
    return System(
        name.value,
        SupportDesk(agents, gate),
        RiskAgent(accounts, memory, watchlist),
        memory=memory,
        watchlist=watchlist,
        case_files=case_files if case_files is not None else LocalCaseFiles(),
        model=model.model,
        backend=backend_name,
        notes=QuotedNotes() if layout.quotes_customers else WrittenNotes(model),
    )

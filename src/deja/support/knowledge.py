from __future__ import annotations

from collections.abc import Sequence
from typing import Protocol

from deja.retrieval import TfidfIndex
from deja.support.catalogue import FIXES, Fix

KNOWLEDGE_MIN_SCORE = 0.12


class RunbookSource(Protocol):
    async def match(self, text: str) -> Fix | None: ...


class Knowledge:
    def __init__(self, fixes: Sequence[Fix] = FIXES) -> None:
        self._fixes = {fix.fix_id: fix for fix in fixes}
        self._index: TfidfIndex[str] = TfidfIndex()
        for fix in fixes:
            if fix.runbook is not None:
                self._index.add(fix.fix_id, f"{fix.title}. {fix.runbook}")

    async def match(self, text: str) -> Fix | None:
        found = self._index.search(text, 1, KNOWLEDGE_MIN_SCORE)
        return self._fixes[found[0][0]] if found else None


def runbook_document(fix: Fix) -> bytes:
    if fix.runbook is None:
        raise ValueError(f"fix {fix.fix_id} has no runbook to publish")
    return f"# {fix.title}\n\n{fix.runbook}\n".encode()

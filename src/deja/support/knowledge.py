from __future__ import annotations

from collections.abc import Sequence

from deja.retrieval import TfidfIndex
from deja.support.catalogue import FIXES, Fix

KNOWLEDGE_MIN_SCORE = 0.12


class Knowledge:
    def __init__(self, fixes: Sequence[Fix] = FIXES) -> None:
        self._fixes = {fix.fix_id: fix for fix in fixes}
        self._index: TfidfIndex[str] = TfidfIndex()
        for fix in fixes:
            if fix.runbook is not None:
                self._index.add(fix.fix_id, f"{fix.title}. {fix.runbook}")

    def lookup(self, text: str, limit: int = 1) -> list[tuple[Fix, float]]:
        return [
            (self._fixes[fix_id], score)
            for fix_id, score in self._index.search(text, limit, KNOWLEDGE_MIN_SCORE)
        ]

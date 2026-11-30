from __future__ import annotations

import math
import re
from collections import Counter

TOKEN = re.compile(r"[a-z0-9_]+(?:[.@+-][a-z0-9_]+)*")
STOPWORDS = frozenset(
    {
        "a",
        "an",
        "and",
        "are",
        "as",
        "at",
        "be",
        "but",
        "by",
        "for",
        "from",
        "has",
        "have",
        "i",
        "in",
        "is",
        "it",
        "its",
        "me",
        "my",
        "of",
        "on",
        "or",
        "so",
        "that",
        "the",
        "this",
        "to",
        "was",
        "will",
        "with",
        "aur",
        "bhi",
        "hai",
        "hain",
        "karo",
        "ke",
        "ki",
        "ko",
        "mein",
        "nahi",
        "please",
        "pls",
        "plz",
        "se",
    }
)


def tokens(text: str) -> list[str]:
    return [token for token in TOKEN.findall(text.casefold()) if token not in STOPWORDS]


class TfidfIndex[Key]:
    def __init__(self) -> None:
        self._entries: list[tuple[Key, Counter[str]]] = []

    def __len__(self) -> int:
        return len(self._entries)

    def add(self, key: Key, text: str) -> None:
        self._entries.append((key, Counter(tokens(text))))

    def search(self, query: str, limit: int, min_score: float = 0.0) -> list[tuple[Key, float]]:
        query_terms = Counter(tokens(query))
        if not query_terms or not self._entries:
            return []
        frequency = Counter(term for _, terms in self._entries for term in terms)
        size = len(self._entries)

        def weight(term: str) -> float:
            return math.log((1 + size) / (1 + frequency[term])) + 1.0

        query_vector = {term: count * weight(term) for term, count in query_terms.items()}
        query_norm = math.sqrt(sum(value * value for value in query_vector.values()))
        scored: list[tuple[Key, float]] = []
        for key, terms in self._entries:
            document = {term: count * weight(term) for term, count in terms.items()}
            norm = math.sqrt(sum(value * value for value in document.values()))
            if norm == 0:
                continue
            dot = sum(value * document.get(term, 0.0) for term, value in query_vector.items())
            score = dot / (query_norm * norm)
            if score > min_score:
                scored.append((key, score))
        scored.sort(key=lambda pair: pair[1], reverse=True)
        return scored[:limit]

from __future__ import annotations

import re
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date

from deja.domain import Story
from deja.generator.config import Split
from deja.generator.scripts import (
    HELP_SLOTS,
    REFERENCE_SLOTS,
    STORY_SLOTS,
    ParaphraseFile,
    handwritten_templates,
    slot_names,
)

VERSIONS_PER_TEMPLATE = 3
MIN_LENGTH = 20
MAX_LENGTH = 400
PLACEHOLDER = re.compile(r"\{[a-z_]+\}")
FORBIDDEN_WORDS = ("campaign", "fraud", "attack", "scam", "lookalike", "plant", "hack")
PERSONAS: dict[Split, tuple[str, ...]] = {
    Split.DEV: (
        "a busy office worker typing quickly on a phone",
        "an elderly customer who writes politely and formally",
        "a small shop owner who mixes in a few Hindi words written in English letters",
    ),
    Split.EVAL: (
        "a college student writing casually",
        "a retired teacher who over-explains",
        "a delivery rider sending short, broken sentences",
    ),
}
SYSTEM_PROMPT = (
    "You rewrite customer-support message templates for a synthetic test dataset. "
    "Keep the meaning and copy every placeholder in curly braces exactly as written. "
    "Do not add facts, names, numbers or new placeholders. Reply with JSON only."
)


@dataclass(frozen=True, slots=True)
class Group:
    kind: str
    key: str
    split: Split
    templates: tuple[str, ...]
    allowed: frozenset[str]
    must_start_with_i: bool = False

    @property
    def label(self) -> str:
        return f"{self.kind} {self.key} ({self.split.value})"


@dataclass(slots=True)
class Outcome:
    accepted: dict[tuple[str, str, Split], list[str]] = field(
        default_factory=lambda: defaultdict(list)
    )
    rejected: dict[str, int] = field(default_factory=lambda: defaultdict(int))
    tokens: int = 0


def collect_groups() -> list[Group]:
    help_file, story_file = handwritten_templates()
    groups: list[Group] = []
    for split in Split:
        groups += [
            Group("issue", issue.fix_id, split, issue.text[split], HELP_SLOTS)
            for issue in help_file.issue
        ]
        for entry in story_file.story:
            if entry.claim:
                groups.append(
                    Group("claim", entry.story.value, split, entry.claim[split], STORY_SLOTS, True)
                )
            groups.append(
                Group("change", entry.story.value, split, entry.change[split], STORY_SLOTS)
            )
        groups.append(
            Group("reference", "all", split, story_file.reference[split], REFERENCE_SLOTS)
        )
    return groups


def existing_texts() -> set[str]:
    help_file, story_file = handwritten_templates()
    texts: set[str] = set()
    for issue in help_file.issue:
        texts |= {text for variants in issue.text.values() for text in variants}
    for entry in story_file.story:
        for group in (entry.claim, entry.change):
            texts |= {text for variants in group.values() for text in variants}
    texts |= {text for variants in story_file.reference.values() for text in variants}
    return {text.casefold() for text in texts}


def prompt_for(group: Group) -> str:
    numbered = "\n".join(f"{index}. {text}" for index, text in enumerate(group.templates, 1))
    personas = "; ".join(PERSONAS[group.split])
    lines = [
        f"Write in the voices of these customers: {personas}.",
        "Templates:",
        numbered,
        f"For each template, write {VERSIONS_PER_TEMPLATE} new versions a real customer of an "
        "Indian bank could send. Each version keeps exactly the same placeholders as its "
        "template and means the same thing.",
    ]
    if group.must_start_with_i:
        lines.append('Every version must start with the word "I".')
    lines.append('Return JSON: {"1": ["...", "..."], "2": ["...", "..."]}')
    return "\n".join(lines)


def rejection(candidate: str, source: str, group: Group, seen: set[str]) -> str | None:
    try:
        slots = slot_names(candidate)
    except ValueError:
        return "broken placeholder"
    bare = PLACEHOLDER.sub("", candidate)
    checks = (
        (slots != slot_names(source) or not slots <= group.allowed, "placeholders changed"),
        ("{" in bare or "}" in bare, "stray brace"),
        (any(word in bare.casefold() for word in FORBIDDEN_WORDS), "label word"),
        (not MIN_LENGTH <= len(candidate) <= MAX_LENGTH, "length"),
        (group.must_start_with_i and not candidate.startswith("I"), "does not start with I"),
        (candidate.casefold() in seen, "duplicate"),
    )
    return next((reason for failed, reason in checks if failed), None)


def build_file(model: str, generated_on: date, outcome: Outcome) -> ParaphraseFile:
    issues: dict[str, dict[Split, tuple[str, ...]]] = defaultdict(dict)
    claims: dict[Story, dict[Split, tuple[str, ...]]] = defaultdict(dict)
    changes: dict[Story, dict[Split, tuple[str, ...]]] = defaultdict(dict)
    references: dict[Split, tuple[str, ...]] = {}
    for (kind, key, split), texts in outcome.accepted.items():
        variants = tuple(texts)
        match kind:
            case "issue":
                issues[key][split] = variants
            case "claim":
                claims[Story(key)][split] = variants
            case "change":
                changes[Story(key)][split] = variants
            case "reference":
                references[split] = variants
    return ParaphraseFile(
        model=model,
        generated_on=generated_on,
        issues=dict(issues),
        claims=dict(claims),
        changes=dict(changes),
        references=references,
    )

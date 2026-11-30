from __future__ import annotations

import pytest

from deja.domain import Story
from deja.generator.config import Split
from deja.generator.scripts import (
    HELP_SLOTS,
    REFERENCE_SLOTS,
    STORY_SLOTS,
    check_texts,
    load_templates,
    render,
    slot_names,
)
from deja.support.catalogue import FIXES_BY_ID

SAMPLE_SLOTS = {slot: f"<{slot}>" for slot in HELP_SLOTS | STORY_SLOTS | REFERENCE_SLOTS}


def all_texts() -> list[tuple[str, dict[Split, tuple[str, ...]]]]:
    bank = load_templates()
    groups: list[tuple[str, dict[Split, tuple[str, ...]]]] = [("references", bank.references)]
    groups += [(f"issue {fix_id}", issue.text) for fix_id, issue in bank.issues.items()]
    for story, entry in bank.stories.items():
        groups.append((f"{story} change", entry.change))
        if entry.claim:
            groups.append((f"{story} claim", entry.claim))
    return groups


def test_templates_cover_every_story() -> None:
    assert set(load_templates().stories) == set(Story)


def test_issues_resolve_with_catalogue_fixes_and_leave_decoys() -> None:
    issues = set(load_templates().issues)
    assert issues < set(FIXES_BY_ID)
    assert all(not FIXES_BY_ID[fix_id].documented for fix_id in set(FIXES_BY_ID) - issues)


def test_some_issues_have_no_runbook() -> None:
    documented = [FIXES_BY_ID[fix_id].documented for fix_id in load_templates().issues]
    assert any(documented)
    assert not all(documented)


def test_only_planted_stories_have_claims() -> None:
    for story, entry in load_templates().stories.items():
        assert bool(entry.claim) == story.is_planted


@pytest.mark.parametrize(("owner", "texts"), all_texts(), ids=[owner for owner, _ in all_texts()])
def test_dev_and_eval_wordings_are_distinct(
    owner: str, texts: dict[Split, tuple[str, ...]]
) -> None:
    assert set(texts[Split.DEV]).isdisjoint(texts[Split.EVAL]), owner


@pytest.mark.parametrize(("owner", "texts"), all_texts(), ids=[owner for owner, _ in all_texts()])
def test_every_template_renders(owner: str, texts: dict[Split, tuple[str, ...]]) -> None:
    for variants in texts.values():
        for text in variants:
            rendered = render(text, SAMPLE_SLOTS)
            assert "{" not in rendered, owner


def test_check_texts_rejects_an_unknown_slot() -> None:
    texts = {Split.DEV: ("Hello {name}",), Split.EVAL: ("Hi",)}
    with pytest.raises(ValueError, match="unknown slots"):
        check_texts(texts, frozenset({"amount"}), "test")


def test_check_texts_rejects_a_missing_split() -> None:
    with pytest.raises(ValueError, match="every split"):
        check_texts({Split.DEV: ("Hi",)}, frozenset(), "test")


def test_render_rejects_a_missing_slot() -> None:
    with pytest.raises(ValueError, match="missing slots"):
        render("Pay {amount} to {payee}", {"amount": "10"})


def test_slot_names_reads_format_fields() -> None:
    assert slot_names("Pay ₹{amount} to {payee}.") == {"amount", "payee"}

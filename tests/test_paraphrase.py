from __future__ import annotations

from datetime import date

from deja.domain import Story
from deja.generator.config import Split
from deja.generator.paraphrase import (
    Group,
    Outcome,
    build_file,
    collect_groups,
    existing_texts,
    prompt_for,
    rejection,
)
from deja.generator.scripts import HELP_SLOTS, STORY_SLOTS, merged

SOURCE = "I paid ₹{amount} to {payee} on {day} but it never arrived."
ISSUE = Group("issue", "raise_upi_dispute", Split.DEV, (SOURCE,), HELP_SLOTS)
CLAIM = Group("claim", "relocation", Split.DEV, ("I'm moving to {country}.",), STORY_SLOTS, True)


def test_collect_groups_covers_every_template_group_in_both_splits() -> None:
    groups = collect_groups()
    assert len(groups) == 2 * (8 + 3 + 6 + 1)
    assert {group.split for group in groups} == set(Split)


def test_a_faithful_rewording_is_accepted() -> None:
    candidate = "Sent ₹{amount} to {payee} on {day}, money gone but they got nothing."
    assert rejection(candidate, SOURCE, ISSUE, set()) is None


def test_rewordings_that_change_placeholders_are_rejected() -> None:
    assert rejection("Sent ₹{amount} on {day}, nothing arrived.", SOURCE, ISSUE, set()) == (
        "placeholders changed"
    )


def test_rewordings_with_label_words_are_rejected() -> None:
    candidate = "This looks like fraud: ₹{amount} to {payee} on {day} vanished."
    assert rejection(candidate, SOURCE, ISSUE, set()) == "label word"


def test_rewordings_with_stray_braces_are_rejected() -> None:
    candidate = "Paid ₹{amount} to {payee} on {day} } and it is lost."
    assert rejection(candidate, SOURCE, ISSUE, set()) in {"stray brace", "broken placeholder"}


def test_claims_must_start_with_i() -> None:
    assert rejection(
        "Moving to {country} soon, my friend.", "I'm moving to {country}.", CLAIM, set()
    ) == ("does not start with I")


def test_known_texts_are_rejected_as_duplicates() -> None:
    seen = {SOURCE.casefold()}
    assert rejection(SOURCE, SOURCE, ISSUE, seen) == "duplicate"


def test_existing_texts_include_handwritten_templates() -> None:
    assert len(existing_texts()) >= 2 * len(collect_groups())


def test_prompts_use_split_specific_personas() -> None:
    dev = prompt_for(ISSUE)
    held_out = prompt_for(Group("issue", "raise_upi_dispute", Split.EVAL, (SOURCE,), HELP_SLOTS))
    assert dev != held_out
    assert 'start with the word "I"' in prompt_for(CLAIM)


def test_build_file_groups_accepted_texts_by_kind() -> None:
    outcome = Outcome()
    outcome.accepted[("issue", "raise_upi_dispute", Split.DEV)].append(SOURCE)
    outcome.accepted[("claim", "relocation", Split.EVAL)].append("I'm moving to {country}.")
    built = build_file("test-model", date(2026, 11, 30), outcome)
    assert built.issues["raise_upi_dispute"][Split.DEV] == (SOURCE,)
    assert built.claims[Story.RELOCATION][Split.EVAL] == ("I'm moving to {country}.",)


def test_merged_appends_new_texts_without_duplicates() -> None:
    base: dict[Split, tuple[str, ...]] = {Split.DEV: ("a",), Split.EVAL: ("b",)}
    assert merged(base, {Split.DEV: ["a", "c"]}) == {Split.DEV: ("a", "c"), Split.EVAL: ("b",)}
    assert merged(base, None) == base

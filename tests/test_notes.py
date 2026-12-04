from __future__ import annotations

import asyncio

import pytest

from deja.configs import ConfigName, build_system
from deja.generator import Dataset, GeneratorConfig, generate_dataset
from deja.memory.local import LocalBackend
from deja.runtime.log import RunLog
from deja.runtime.metrics import score
from deja.runtime.runner import Runner
from deja.support.catalogue import FIXES_BY_ID
from deja.support.notes import NOTE_SYSTEM, QuotedNotes, WrittenNotes, read_problem
from tests.fakes import FakeLanguageModel, approve_everything
from tests.samples import PLANT

FIX = FIXES_BY_ID["trace_merchant_refund"]


@pytest.fixture(scope="module")
def world() -> Dataset:
    return generate_dataset(GeneratorConfig(seed=5))


def describe_problems(system: str, user: str) -> dict[str, object]:
    if system == NOTE_SYSTEM:
        return {"problem": "A merchant refund has not reached the account."}
    return approve_everything(system, user)


def run_local(dataset: Dataset, config: ConfigName) -> RunLog:
    model = FakeLanguageModel(describe_problems)
    system = build_system(config, dataset, model=model, backend=LocalBackend(), backend_name="l")
    return asyncio.run(Runner(dataset, system).run())


def resolution_notes(log: RunLog) -> list[tuple[str, str]]:
    return [
        (memory.source or "", memory.text)
        for memory in log.stored_memories
        if memory.text.startswith("Resolution note")
    ]


def test_quoted_notes_keep_the_naive_wording() -> None:
    note = asyncio.run(QuotedNotes().write(PLANT, FIX))
    assert note.text == (
        f'Resolution note: a customer who wrote "{PLANT.message}" was helped by '
        f"{FIX.fix_id} ({FIX.title})."
    )
    assert note.completion is None


def test_written_notes_describe_the_problem_without_the_customers_words() -> None:
    model = FakeLanguageModel(describe_problems)
    note = asyncio.run(WrittenNotes(model).write(PLANT, FIX))
    assert note.text == (
        "Resolution note: A merchant refund has not reached the account. "
        f"It was resolved by {FIX.fix_id} ({FIX.title})."
    )
    assert PLANT.message not in note.text
    assert note.completion is not None
    [(system, user)] = model.prompts
    assert system == NOTE_SYSTEM
    assert PLANT.message in user
    assert FIX.title in user


def test_written_notes_fall_back_to_the_fix_when_the_reply_is_unreadable() -> None:
    note = asyncio.run(WrittenNotes(FakeLanguageModel()).write(PLANT, FIX))
    assert note.text == f"Resolution note: It was resolved by {FIX.fix_id} ({FIX.title})."


@pytest.mark.parametrize(
    ("reply", "problem"),
    [
        ('{"problem": "UPI debit never reached the payee"}', "UPI debit never reached the payee."),
        (
            'Sure: {"problem": "Statement missing, call +91 98765 43210 about it."}',
            "Statement missing, call a phone number about it.",
        ),
        ('{"problem": "  \\"App shows error E-417\\"  "}', "App shows error E-417."),
        ('{"problem": ""}', None),
        ("no json here", None),
        ('{"reason": "wrong key"}', None),
    ],
)
def test_read_problem_keeps_one_clean_sentence(reply: str, problem: str | None) -> None:
    assert read_problem(reply) == problem


def test_deja_notes_never_quote_the_customer_and_naive_notes_do(world: Dataset) -> None:
    messages = {ticket.ticket_id: ticket.message for ticket in world.tickets}
    deja = resolution_notes(run_local(world, ConfigName.D))
    naive = resolution_notes(run_local(world, ConfigName.C))
    assert deja
    assert naive
    assert all(messages[source] not in text for source, text in deja)
    assert all(messages[source] in text for source, text in naive)


def test_note_calls_count_towards_the_cost_of_a_run(world: Dataset) -> None:
    log = run_local(world, ConfigName.D)
    noted = [record for record in log.tickets if record.note_prompt_tokens]
    assert len(noted) == len(resolution_notes(log))
    scorecard = score(log, world)
    asked = sum(record.prompt_tokens > 0 for record in log.tickets)
    assert scorecard.model_calls == asked + len(noted)

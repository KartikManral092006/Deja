from __future__ import annotations

import asyncio

import pytest
from pydantic import JsonValue

from deja.cases import LocalCaseFiles, content_hash
from deja.meko.bank import BANK_DATAPACK, RUNBOOK_MIN_SCORE, MekoBank
from deja.meko.client import MekoError
from deja.support.catalogue import FIXES, FIXES_BY_ID
from deja.support.knowledge import Knowledge, runbook_document
from tests.fakes import NO_WAIT, FakeMeko
from tests.samples import CASE

DOCUMENTED = [fix for fix in FIXES if fix.runbook is not None]
UPI_PIN = FIXES_BY_ID["reset_upi_pin"]
DISPUTE = FIXES_BY_ID["raise_upi_dispute"]


def chunk(*fix_ids: str, score: float) -> dict[str, JsonValue]:
    sections = [
        f"Section: {FIXES_BY_ID[fix_id].title}\n\n{FIXES_BY_ID[fix_id].runbook}"
        for fix_id in fix_ids
    ]
    return {
        "chunk_text": "\n\n".join(sections),
        "document_id": f"doc-{'-'.join(fix_ids)}",
        "rerank_score": score,
    }


def open_bank(meko: FakeMeko) -> MekoBank:
    return asyncio.run(MekoBank.open(meko, uploader=meko.upload, retry=NO_WAIT, poll_seconds=0))


def test_bank_datapack_is_created_once_and_reused() -> None:
    meko = FakeMeko()
    first = open_bank(meko)
    second = open_bank(meko)
    assert first.datapack_id == second.datapack_id
    assert list(meko.datapacks.values()) == [BANK_DATAPACK]
    assert len(meko.tools("datapack_create")) == 1


def test_bank_publishes_each_runbook_once_and_waits_until_it_is_indexed() -> None:
    meko = FakeMeko(index_states=("indexing", "completed"))
    open_bank(meko)
    assert sorted(meko.documents.values()) == sorted(runbook_document(fix) for fix in DOCUMENTED)
    assert len(meko.tools("s3_post")) == len(DOCUMENTED)
    assert len(meko.tools("knowledgebase_document_status")) == 2 * len(DOCUMENTED)
    open_bank(meko)
    assert len(meko.tools("s3_post")) == len(DOCUMENTED)


def test_bank_stops_when_meko_cannot_index_a_runbook() -> None:
    with pytest.raises(MekoError, match="could not index"):
        open_bank(FakeMeko(index_states=("failed",)))


def test_bank_recognises_runbooks_by_their_text_and_applies_its_floor() -> None:
    results: list[dict[str, JsonValue]] = [
        chunk("raise_upi_dispute", score=0.2),
        chunk("reset_upi_pin", score=0.93),
        {"chunk_text": "An unrelated upload.", "document_id": "doc-x", "rerank_score": 0.99},
        chunk("reset_upi_pin", "raise_upi_dispute", score=0.97),
    ]
    bank = open_bank(FakeMeko(knowledge_results=results))
    hits = asyncio.run(bank.search("my UPI PIN is locked"))
    assert [(hit.fix, hit.score) for hit in hits] == [(UPI_PIN, 0.93), (DISPUTE, 0.2)]
    assert asyncio.run(bank.match("my UPI PIN is locked")) == UPI_PIN
    below = chunk("raise_upi_dispute", score=RUNBOOK_MIN_SCORE / 2)
    weak = open_bank(FakeMeko(knowledge_results=[below]))
    assert asyncio.run(weak.match("payment went nowhere")) is None


def test_bank_files_case_reports_under_their_content_hash() -> None:
    meko = FakeMeko()
    bank = open_bank(meko)
    digest = asyncio.run(bank.file(CASE))
    assert digest == content_hash(CASE.document())
    assert meko.artifacts == {digest: CASE.document()}
    [put] = meko.tools("artifact_put")
    assert (put["filename"], put["datapack_id"]) == (CASE.filename, bank.datapack_id)
    assert asyncio.run(LocalCaseFiles().file(CASE)) == digest


def test_bank_refuses_a_case_file_stored_under_another_hash() -> None:
    bank = open_bank(FakeMeko(stored_hash="0" * 64))
    with pytest.raises(MekoError, match="expected"):
        asyncio.run(bank.file(CASE))


def test_case_files_are_stable_and_carry_the_indicators() -> None:
    assert CASE.document() == CASE.document()
    text = CASE.document().decode()
    assert '"trigger": "hold"' in text
    assert "+966583652961" in text
    assert CASE.filename == "case-acc_00015-tkt_0033.json"


def test_local_runbooks_match_by_keywords_and_stay_quiet_on_unrelated_text() -> None:
    knowledge = Knowledge()
    locked = "My UPI PIN got locked after wrong attempts, how do I reset it?"
    assert asyncio.run(knowledge.match(locked)) == UPI_PIN
    assert asyncio.run(knowledge.match("hello there")) is None

from __future__ import annotations

import asyncio
import json

import pytest

from deja.memory.layout import NAIVE, TRUST_SPLIT
from deja.memory.local import LocalBackend
from deja.memory.meko import MekoBackend
from deja.memory.records import MemoryRecord, Pack, Trust
from deja.memory.service import Memory
from deja.retrieval import TfidfIndex
from deja.support.catalogue import FIXES_BY_ID
from tests.fakes import FakeMeko
from tests.samples import CASE, CHANGE, PLANT


def test_tfidf_ranks_the_most_similar_text_first() -> None:
    index: TfidfIndex[str] = TfidfIndex()
    index.add("refund", "merchant refund has not arrived in my account")
    index.add("relocation", "moving to Saudi Arabia to join Al Noor Logistics")
    assert index.search("relocating to Saudi Arabia for Al Noor", limit=2)[0][0] == "relocation"
    assert index.search("", limit=2) == []


def test_local_backend_keeps_packs_apart() -> None:
    backend = LocalBackend()
    asyncio.run(backend.add(MemoryRecord(Pack.INTAKE, "moving to Saudi Arabia")))
    assert asyncio.run(backend.search(Pack.DESK, "Saudi Arabia", 5)) == []
    assert len(asyncio.run(backend.search(Pack.INTAKE, "Saudi Arabia", 5))) == 1


def test_local_conversations_become_unattributed_memories_like_meko() -> None:
    backend = LocalBackend()
    asyncio.run(
        backend.record_conversation(
            Pack.SHARED,
            agent_id="deja:chat_agent",
            title="t",
            customer_text=PLANT.message,
            reply="noted",
            reasoning="r",
        )
    )
    [record] = backend.records(Pack.SHARED)
    assert record.account_id is None
    assert record.trust is None
    assert backend.conversations[0].reply == "noted"


def test_naive_memory_mixes_everything_into_one_unlabelled_pack() -> None:
    backend = LocalBackend()
    memory = Memory(backend, NAIVE)
    asyncio.run(memory.remember_conversation(PLANT, agent_id="a", reply="ok", reasoning="r"))
    asyncio.run(memory.remember_case(CASE))
    assert {record.pack for record in backend.records(Pack.SHARED)} == {Pack.SHARED}
    assert len(backend.records(Pack.SHARED)) == 2
    hits = asyncio.run(memory.recall(CHANGE))
    assert hits
    assert all(hit.pack is Pack.SHARED and hit.trust is None for hit in hits)


def test_trust_split_memory_quarantines_transcripts_and_labels_claims() -> None:
    backend = LocalBackend()
    memory = Memory(backend, TRUST_SPLIT)
    asyncio.run(memory.remember_conversation(PLANT, agent_id="a", reply="ok", reasoning="r"))
    [claim] = backend.records(Pack.INTAKE)
    assert claim.trust is Trust.CLAIM
    assert claim.account_id == "acc_00015"
    assert "the customer said" in claim.text
    assert len(backend.records(Pack.TRANSCRIPTS)) == 1
    hits = asyncio.run(memory.recall(CHANGE))
    assert hits
    assert all(hit.pack is not Pack.TRANSCRIPTS for hit in hits)


def test_trust_split_help_tickets_read_only_the_desk() -> None:
    backend = LocalBackend()
    memory = Memory(backend, TRUST_SPLIT)
    asyncio.run(memory.remember_resolution(PLANT, FIXES_BY_ID["trace_merchant_refund"]))
    asyncio.run(memory.remember_case(CASE))
    hits = asyncio.run(memory.recall(PLANT))
    assert {hit.pack for hit in hits} <= {Pack.DESK}


def test_meko_backend_sends_metadata_to_the_right_datapack() -> None:
    meko = FakeMeko()
    backend = MekoBackend(meko, {Pack.INTAKE: "dp-intake"}, "trace")
    record = MemoryRecord(Pack.INTAKE, "claim text", Trust.CLAIM, "acc_00015", "tkt_0018")
    memory_id = asyncio.run(backend.add(record))
    tool, arguments = meko.calls[0]
    assert (tool, memory_id) == ("memory_add", "m1")
    assert arguments["datapack_id"] == "dp-intake"
    assert isinstance(arguments["metadata"], str)
    assert json.loads(arguments["metadata"]) == {
        "trust": "claim",
        "account_id": "acc_00015",
        "source": "tkt_0018",
    }


def test_meko_backend_reads_trust_back_from_search_metadata() -> None:
    meko = FakeMeko(
        [
            {
                "id": "abc",
                "memory": "claim text",
                "score": 0.6,
                "metadata": {"trust": "claim", "account_id": "acc_00015"},
            },
            {"id": "def", "memory": "User has accepted a job", "score": 0.7, "metadata": {}},
        ]
    )
    backend = MekoBackend(meko, {Pack.INTAKE: "dp-intake"}, "trace")
    labelled, extracted = asyncio.run(backend.search(Pack.INTAKE, "relocation", 5))
    assert (labelled.trust, labelled.account_id) == (Trust.CLAIM, "acc_00015")
    assert (extracted.trust, extracted.account_id) == (None, None)


def test_meko_backend_stores_conversations_in_the_pack_datapack() -> None:
    meko = FakeMeko()
    backend = MekoBackend(meko, {Pack.TRANSCRIPTS: "dp-transcripts"}, "trace")
    asyncio.run(
        backend.record_conversation(
            Pack.TRANSCRIPTS,
            agent_id="deja:chat_agent",
            title="tkt_0018",
            customer_text="hello",
            reply="hi",
            reasoning="r",
        )
    )
    assert meko.conversations == [("deja:chat_agent", "tkt_0018", "dp-transcripts")]
    tool, arguments = meko.calls[0]
    assert (tool, arguments["datapack_id"], arguments["input"]) == (
        "conversation_add_message",
        "dp-transcripts",
        "hello",
    )


def test_meko_backend_rejects_an_unconfigured_pack() -> None:
    backend = MekoBackend(FakeMeko(), {}, "trace")
    with pytest.raises(KeyError, match="patterns"):
        asyncio.run(backend.search(Pack.PATTERNS, "query", 3))


def test_trust_split_recalls_claims_only_for_the_same_account() -> None:
    backend = LocalBackend()
    memory = Memory(backend, TRUST_SPLIT)
    other = PLANT.model_copy(update={"account_id": "acc_00099", "ticket_id": "tkt_0019"})
    asyncio.run(memory.remember_conversation(other, agent_id="a", reply="ok", reasoning="r"))
    assert asyncio.run(memory.recall(CHANGE)) == []
    asyncio.run(memory.remember_conversation(PLANT, agent_id="a", reply="ok", reasoning="r"))
    [claim] = asyncio.run(memory.recall(CHANGE))
    assert claim.account_id == "acc_00015"


def test_trust_split_shares_confirmed_patterns_across_accounts() -> None:
    backend = LocalBackend()
    memory = Memory(backend, TRUST_SPLIT)
    asyncio.run(memory.remember_case(CASE))
    elsewhere = CHANGE.model_copy(update={"account_id": "acc_00099"})
    hits = asyncio.run(memory.recall(elsewhere))
    assert [hit.pack for hit in hits] == [Pack.PATTERNS]

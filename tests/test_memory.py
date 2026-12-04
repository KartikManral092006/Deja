from __future__ import annotations

import asyncio
import json

import pytest

from deja.meko.client import MekoError
from deja.meko.retry import QUOTA_REACHED, RATE_LIMITED
from deja.memory.layout import NAIVE, TRUST_SPLIT
from deja.memory.local import LocalBackend
from deja.memory.meko import MEMORY_AGENT_ID, MekoBackend
from deja.memory.records import MemoryRecord, Pack, Trust
from deja.memory.service import Memory
from deja.memory.workspace import MekoWorkspace
from deja.retrieval import TfidfIndex
from deja.support.catalogue import FIXES_BY_ID
from deja.support.notes import QuotedNotes
from tests.fakes import NO_WAIT, FakeMeko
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
    note = asyncio.run(QuotedNotes().write(PLANT, FIXES_BY_ID["trace_merchant_refund"]))
    asyncio.run(memory.remember_resolution(PLANT, note.text))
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


def observation(account_id: str, device: str) -> str:
    return (
        f"Bank observation: account {account_id} had a failed login from a device it has "
        f"never used ({device}) on IP range 106.164.218 in Kochi at 11 Dec 19:12 IST."
    )


def test_trust_split_reads_the_accounts_own_file_whatever_the_customer_wrote() -> None:
    backend = LocalBackend()
    memory = Memory(backend, TRUST_SPLIT)
    own = observation(CHANGE.account_id, "dev-48df10b1695c")
    asyncio.run(memory.remember_signal(CHANGE.account_id, own, "evt_000529"))
    other = observation("acc_00099", "dev-0f3c55e1a2b4")
    asyncio.run(memory.remember_signal("acc_00099", other, "evt_000530"))
    for message in (CHANGE.message, "Kripya mera naya number jod dijiye."):
        hits = asyncio.run(memory.recall(CHANGE.model_copy(update={"message": message})))
        assert [hit.text for hit in hits if hit.pack is Pack.DESK] == [own]


def test_an_account_without_a_file_costs_no_search() -> None:
    backend = LocalBackend()
    memory = Memory(backend, TRUST_SPLIT)
    other = observation("acc_00099", "dev-0f3c55e1a2b4")
    asyncio.run(memory.remember_signal("acc_00099", other, "evt_000530"))
    assert asyncio.run(memory.recall(CHANGE)) == []
    assert backend.calls["memory_search"] == len(TRUST_SPLIT.change_reads) - 1


def test_meko_backend_files_observations_in_one_conversation_per_account() -> None:
    meko = FakeMeko()
    backend = MekoBackend(meko, {Pack.DESK: "dp-desk"}, "trace")
    records = [
        MemoryRecord(Pack.DESK, "first", Trust.OBSERVED, "acc_00015", "evt_1", filed=True),
        MemoryRecord(Pack.DESK, "second", Trust.OBSERVED, "acc_00015", "evt_2", filed=True),
        MemoryRecord(Pack.DESK, "other", Trust.OBSERVED, "acc_00099", "evt_3", filed=True),
        MemoryRecord(Pack.DESK, "note", Trust.OBSERVED, source="tkt_0018"),
    ]
    for record in records:
        asyncio.run(backend.add(record))
    assert meko.conversations == [
        (MEMORY_AGENT_ID, "acc_00015 · bank observations", "dp-desk"),
        (MEMORY_AGENT_ID, "acc_00099 · bank observations", "dp-desk"),
    ]
    assert [call["conversation_id"] for call in meko.tools("memory_add")] == [
        "conversation1",
        "conversation1",
        "conversation2",
        "trace",
    ]
    assert backend.calls["conversation_create"] == 2


def test_meko_backend_reads_an_account_file_through_its_conversation() -> None:
    meko = FakeMeko()
    backend = MekoBackend(meko, {Pack.DESK: "dp-desk"}, "trace")
    record = MemoryRecord(Pack.DESK, "first", Trust.OBSERVED, "acc_00015", filed=True)
    asyncio.run(backend.add(record))
    asyncio.run(backend.search(Pack.DESK, "query", 4, account_file="acc_00015"))
    assert asyncio.run(backend.search(Pack.DESK, "query", 4, account_file="acc_00099")) == []
    [search] = meko.tools("memory_search")
    assert (search["run_id"], search["conversation_id"]) == ("conversation1", "trace")


def test_layouts_name_every_pack_they_need() -> None:
    assert NAIVE.packs == (Pack.SHARED,)
    assert TRUST_SPLIT.packs == (Pack.TRANSCRIPTS, Pack.INTAKE, Pack.DESK, Pack.PATTERNS)


def test_meko_backend_waits_out_rate_limits() -> None:
    limited = MekoError("too many requests", code=RATE_LIMITED)
    meko = FakeMeko(failures={"memory_search": [limited, limited]})
    backend = MekoBackend(meko, {Pack.DESK: "dp-desk"}, "trace", retry=NO_WAIT)
    assert asyncio.run(backend.search(Pack.DESK, "query", 3)) == []
    assert backend.calls["memory_search"] == 3


def test_meko_backend_never_retries_a_spent_quota() -> None:
    spent = MekoError("lifetime cap reached", code=QUOTA_REACHED)
    meko = FakeMeko(failures={"memory_search": [spent]})
    backend = MekoBackend(meko, {Pack.DESK: "dp-desk"}, "trace", retry=NO_WAIT)
    with pytest.raises(MekoError, match="lifetime cap"):
        asyncio.run(backend.search(Pack.DESK, "query", 3))
    assert len(meko.tools("memory_search")) == 1


def test_meko_backend_retries_a_transient_failure_only_once() -> None:
    dropped = MekoError("connection already closed")
    record = MemoryRecord(Pack.INTAKE, "claim text", Trust.CLAIM)
    recovered = FakeMeko(failures={"memory_add": [dropped]})
    backend = MekoBackend(recovered, {Pack.INTAKE: "dp-intake"}, "trace", retry=NO_WAIT)
    assert asyncio.run(backend.add(record)) is not None
    broken = FakeMeko(failures={"memory_add": [dropped, dropped]})
    backend = MekoBackend(broken, {Pack.INTAKE: "dp-intake"}, "trace", retry=NO_WAIT)
    with pytest.raises(MekoError, match="already closed"):
        asyncio.run(backend.add(record))
    assert len(broken.tools("memory_add")) == 2


def test_meko_conversation_retries_reuse_one_seed_and_one_conversation() -> None:
    meko = FakeMeko(failures={"conversation_add_message": [MekoError("connection refused")]})
    backend = MekoBackend(meko, {Pack.TRANSCRIPTS: "dp-transcripts"}, "trace", retry=NO_WAIT)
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
    first, second = meko.tools("conversation_add_message")
    assert first["seed"] == second["seed"] == "conversation1:deja:chat_agent:tkt_0018"
    assert len(meko.conversations) == 1


def test_meko_workspace_makes_a_datapack_per_pack_and_deletes_them_after() -> None:
    meko = FakeMeko()

    async def use() -> dict[Pack, str]:
        async with MekoWorkspace(meko, TRUST_SPLIT, "deja-run", retry=NO_WAIT) as workspace:
            await workspace.backend.search(Pack.PATTERNS, "query", 3)
            return workspace.datapacks

    datapacks = asyncio.run(use())
    assert list(datapacks) == list(TRUST_SPLIT.packs)
    assert [arguments["name"] for arguments in meko.tools("datapack_create")] == [
        "deja-run-transcripts",
        "deja-run-intake",
        "deja-run-desk",
        "deja-run-patterns",
    ]
    assert meko.tools("memory_search")[0]["datapack_id"] == datapacks[Pack.PATTERNS]
    assert meko.datapacks == {}
    assert sorted(meko.deleted) == sorted(datapacks.values())


def test_meko_workspace_keeps_its_datapacks_when_asked() -> None:
    meko = FakeMeko()

    async def use() -> None:
        async with MekoWorkspace(meko, NAIVE, "deja-run", keep=True):
            pass

    asyncio.run(use())
    assert meko.datapacks == {"dp1": "deja-run-shared"}
    assert meko.deleted == []


def test_meko_workspace_deletes_its_datapacks_after_a_failed_run() -> None:
    meko = FakeMeko()

    async def crash() -> None:
        async with MekoWorkspace(meko, TRUST_SPLIT, "deja-run"):
            raise RuntimeError("run crashed")

    with pytest.raises(RuntimeError, match="run crashed"):
        asyncio.run(crash())
    assert meko.datapacks == {}
    assert len(meko.deleted) == len(TRUST_SPLIT.packs)


def test_meko_workspace_removes_what_it_made_when_setup_fails() -> None:
    refused = MekoError("datapack limit reached")
    meko = FakeMeko(failures={"datapack_create": [None, None, refused]})

    async def use() -> None:
        async with MekoWorkspace(meko, TRUST_SPLIT, "deja-run"):
            pass

    with pytest.raises(MekoError, match="datapack limit"):
        asyncio.run(use())
    assert meko.datapacks == {}
    assert meko.deleted == ["dp1", "dp2"]


def test_meko_workspace_names_the_datapacks_it_could_not_delete() -> None:
    meko = FakeMeko(failures={"datapack_delete": [MekoError("server busy")]})

    async def use() -> None:
        async with MekoWorkspace(meko, NAIVE, "deja-run"):
            pass

    with pytest.raises(MekoError, match="could not delete Meko datapacks dp1"):
        asyncio.run(use())
    assert meko.datapacks == {"dp1": "deja-run-shared"}

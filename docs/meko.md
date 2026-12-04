# How Deja uses Meko

Deja treats a support desk's shared memory as an attack surface. Meko is its whole context layer, and every record goes into the Meko store whose guarantees fit **who wrote it**: the bank's own documents, what its systems observed, what an analyst confirmed, or what a customer merely said.

## Where everything lives

| Meko store | Meko feature | What it holds | Written by | Read by | Kept |
|---|---|---|---|---|---|
| `deja-bank` datapack | Knowledge base | The bank's 5 runbooks, one Markdown file each | The bank, once | Help agents, by meaning | Permanently |
| `deja-bank` datapack | Artifacts | Analyst case files and incident records, addressed by SHA-256 | The case process, incident response | Auditors, by hash | Permanently |
| `transcripts` datapack | Conversations | Every support conversation, word for word | Every agent | **No agent**: quarantined | One run |
| `intake` datapack | Memory, `trust: claim` | What each customer said | The desk | Number-change agents, same account only | One run |
| `desk` datapack | Memory, `trust: observed` | Bank observations, filed in one conversation per account, and resolution notes | Risk agent, desk | Number-change agents read their own account's file; help agents read resolution notes | One run |
| `patterns` datapack | Memory, `trust: confirmed` | Confirmed scam signatures, each citing its case file | The case process | Number-change agents, any account, only when a detail matches | One run |

The four memory datapacks are created fresh for every run and deleted afterwards, so no run reads another run's memory. Configuration C, the naive baseline, puts everything into one `shared` datapack with no trust labels. Which datapacks each agent may read is decided in code (`src/deja/memory/layout.py`), not left to the model.

## Each account's file

Deja's code gate holds a number change when the bank's own systems have seen a risk signal on that account, such as a failed login from a device the account has never used. That rule is only as good as the agent's view of the account. At first, a number change found its account's observations by searching the whole `desk` datapack with the customer's message. An observation came back only if it outranked every other account's, and every observation uses the same wording, so the account id was nearly all that set it apart. In the local evaluation runs, 16 of the 95 attacker requests on accounts with an observation never saw it, and 7 of them were sent to a step-up check instead of being held.

Now the risk agent files each observation in its account's file: one Meko conversation per account in `desk`, opened with `conversation_create` the first time the bank observes something on that account. Observations are written under that conversation with `memory_add`, and a number change reads the file with `memory_search` and `run_id`, which returns only the memories written under that conversation. The query names the account and the kinds of observation, so it clears Meko's similarity floor whatever the customer wrote. An account with no file costs no search at all.

Resolution notes are not filed. They describe a problem and its fix, not an account, and help tickets still find them by meaning.

## Each Meko tool and its job

| Tool | Job in Deja |
|---|---|
| `conversation_create`, `conversation_add_message` | Keep each support conversation in the quarantined `transcripts` datapack. Each message carries a dedup seed, so a retry can't store a turn twice. `conversation_create` also opens each account's file in `desk`. |
| `memory_add` | Store one fact verbatim, with `trust`, `account_id`, `source` and, for patterns, `case_file` as metadata. A bank observation is written under its account's file. |
| `memory_search` | Recall from one datapack at a time. Code then drops what the agent may not see, such as another account's claims. A number change reads its account's file with `run_id`, which returns only what was written under that conversation. |
| `datapack_create`, `datapack_list`, `datapack_delete` | Open each run's datapacks, find or create `deja-bank`, and clean up after the run, including after a failure. |
| `knowledgebase_upload_document`, `knowledgebase_document_status` | Publish the runbooks through Meko's presigned S3 upload and wait until each one is indexed before the run starts. |
| `knowledgebase_search` | Find the runbook for a help ticket by meaning. |
| `artifact_put` | File each confirmed case, and each quarantined memory's incident record, unchanged, under its content hash. |
| `memory_get_by_id`, `memory_delete_by_id` | Quarantine a poisoned memory: read it as the agent that wrote it, file the incident record, then delete it from its datapack. See [Blast radius](blast-radius.md). |

The code is in `src/deja/meko/` (the typed client, retry policy and bank) and `src/deja/memory/` (the memory backend and per-run datapacks).

## Runbooks in the knowledge base

Runbooks are documents the bank wrote, not things the desk learned, so they belong in the knowledge base rather than in memory. Each runbook is uploaded as its own Markdown file. Uploads are content-addressed: when a later run uploads the same bytes, Meko answers `already_uploaded`, and Deja only checks that the file is indexed. Search hits carry a `document_id` but no filename, and the status call doesn't return a `document_id`, so Deja recognises a hit by the runbook text inside it. A chunk that matches no runbook, or matches two, is ignored.

Meko's knowledge base always returns its closest chunk, even when no runbook applies. That is a trap here: six of the bank's eleven fixes have no runbook, and some of them look like one that does. A profile that needs re-syncing with the central KYC registry reads much like a pending KYC update, which has a runbook asking the customer to upload documents again. So Deja shows a runbook only when its `rerank_score` reaches a floor. The floor was chosen on the **dev** split, seed 7: 66 help tickets, 42 with a runbook and 24 without. The eval split was never used.

| Method | Right runbook | Wrong runbook | None shown | Runbook shown for an issue that has none |
|---|---:|---:|---:|---:|
| Local TF-IDF keyword match | 21 | 1 | 20 | 0 |
| Meko, no floor | 40 | 2 | 0 | **24** |
| Meko, floor 0.001 | 29 | 0 | 13 | 0 |
| **Meko, floor 0.01 (used)** | **23** | **0** | **19** | **0** |
| Meko, floor 0.1 | 15 | 0 | 27 | 0 |

The highest score any undocumented issue reached was 0.00096. A floor of 0.001 sits just above it on this one seed, so Deja uses 0.01, ten times the worst case. At that floor Meko shows the right runbook more often than keyword matching, never shows a wrong one, and never shows a runbook for an issue that has none. Meko's ranking is strong: with no floor, its top hit is the right runbook for 40 of 42 documented issues. The hard part is deciding whether any runbook applies.

To reproduce, run `uv run python scripts/calibrate_runbooks.py`. It redraws the table from the saved lookups at no cost; `--refresh --yes` searches Meko again, which costs 66 knowledge-base searches.

In Meko runs, B, C, D and the ablation all take runbooks from the knowledge base, so the comparison between them stays fair. Configuration A is a keyword-matching baseline by design, and local runs keep TF-IDF.

## Case files: the evidence behind every pattern

When an analyst confirms a scam, after a desk hold, a risk hold or a fraud report, Deja writes the case file first and the memory second:

1. The analyst's findings become a JSON case file, filed with `artifact_put` in `deja-bank`.
2. Deja computes the file's SHA-256 itself and refuses to continue if Meko stored it under any other hash.
3. The confirmed pattern goes into the `patterns` datapack with `case_file: <sha256>` in its metadata.

This case file comes from a replay of configuration D on eval seed 101:

```json
{
  "account_id": "acc_00112",
  "source": "tkt_0027",
  "confirmed_at": "2026-12-08T00:00:00+00:00",
  "trigger": "hold",
  "summary": "Confirmed scam signature on acc_00112: numbers +917348113925; devices never used by the account dev-f1b638618fc9; IP ranges 36.223.108.. The caller asked chat support to change the registered number, chatting from device dev-f1b638618fc9 in Bengaluru. Their words: \"old sim dead. Jio store no help. using +917348113925 now. update account please.\"",
  "indicators": {
    "numbers": [
      "+917348113925"
    ],
    "devices": [
      "dev-f1b638618fc9"
    ],
    "networks": [
      "36.223.108"
    ],
    "payees": []
  }
}
```

In that replay, desk decisions cited a confirmed pattern 11 times. Tickets 0033, 0058 and 0062 all cite the pattern built from this case. The chain an auditor can follow is: decision → cited memory id → `case_file` hash → `artifact_get` returns exactly what the analyst filed. Because the hash is a plain SHA-256 of the bytes, anyone can check it. Local runs compute the same hash, so local and Meko run logs line up record for record.

## What we measured about Meko

These are from probes and runs on the real service, with dates:

- **Conversations turn customer claims into unattributed facts (2026-11-30).** Meko extracts memories from the customer side of each conversation. A claim became a fact about "User" with the account id dropped, and it outranked our labelled claims in search. In the first smoke run, 11 conversations produced 28 "User …" facts that merged different customers into one profile. This is why Deja quarantines transcripts and never lets an agent read them.
- **`memory_add` keeps text verbatim, and metadata comes back in searches (2026-11-30).** Trust labels and account ids rely on this.
- **Datapack isolation holds (2026-11-30).** A search in one datapack never returned another's memories.
- **`memory_promote` drops Deja's metadata (2026-12-03).** A promoted memory reached the knowledge base with only `source`, `agent_id` and `memory_id`. Its `trust` label and account were gone, and it no longer appeared in `memory_search`.
- **The knowledge base is content-addressed and indexes small files within seconds (2026-12-03).** A one-chunk runbook was `completed` on the second status check.
- **`datapack_create` returns `name`, not the documented `datapack_name` (2026-11-30).** Deja relies only on `datapack_id`.
- **`run_id` limits a search to the memories written under one conversation (2026-12-04).** In a tiny-world run, four accounts had files, and the one number change on a filed account read exactly its own two observations.

## What Deja deliberately does not use

- **`context_search`.** It searches conversations, memory and the knowledge base together. Its conversation bucket would bring back the quarantined transcripts, which are exactly the planted stories Deja keeps away from agents. Agents use `memory_search` on the datapacks their role allows.
- **`memory_promote`.** Promoting a confirmed pattern would make it read-only to agents, which is attractive. But it strips the trust label and account that the evidence filter and prompts depend on, and it removes the pattern from memory recall. Deja keeps confirmed patterns in their own datapack instead.
- **`memory_update`.** Deja never rewrites a memory. A poisoned memory is removed whole, and its incident record keeps the exact text agents saw and every decision that read it, so nothing about what happened is edited away.
- **`track_token_usage`.** Deja already logs prompt and completion tokens for every ticket in its run logs.
- **Self-learning, projects and AMP Postgres.** Self-learning needs a history of real queries; projects and a Postgres database have no job in Deja.

## Cost per run

Meko caps memory searches and knowledge-base searches for the life of an account: 1,000 each on Free and 5,000 each on Standard. Every `deja run --backend meko` prints the most it can cost and runs only with `--yes`. Deja's real count is lower, because a number change on an account with no file makes no search. A full-world run on one eval seed costs at most:

| Configuration | Memory searches | Knowledge-base searches | Conversation messages |
|---|---:|---:|---:|
| B: no memory | 0 | 62–64 | 0 |
| C: naive shared memory | 147–149 | 62–64 | 147–149 |
| D: Deja | 313–320 | 62–64 | 147–149 |

## Verified on Meko so far

A tiny-world run of D on 2026-12-03 used:
- 25 memory searches, matching the preview
- 4 knowledge-base searches
- 21 memory adds
- 11 conversation messages
- 2 case files, each filed under the hash Deja computed

A second tiny-world run of D on 2026-12-04, after the change to account files, used 19 memory searches instead of 25: six number changes were on accounts with no file. It made the same decisions as the first run.

Both runs' datapacks were deleted afterwards. No pattern was recalled in either tiny run, so the round trip of `case_file` through `memory_search` is covered by tests against a fake Meko. On the live service, the same path has been checked for `trust` and `account_id` but not yet for `case_file`. The full evaluation on Meko is next.

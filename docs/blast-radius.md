# Blast radius: tracing a poisoned memory

When a bank learns that a customer conversation was a fraudster planting a story, it needs to know three things:
1. Where did the story go?
2. Which decisions did it change?
3. How do we get it out?

Deja answers each one from the run logs, which record every memory each decision read.

## 1. Trace: where a memory went

Every memory has an origin. Memories Deja writes carry their source ticket or event. A memory that naive memory extracts from a conversation carries no author, so Deja matches its exact wording to the one ticket that said it. If two tickets used the same words, the memory stays untraced rather than guessed. On Meko, extraction rewrites the customer's words, so those memories can't be traced at all. That is the point: naive shared memory forgets whose words it holds.

From the origin, Deja lists every decision that read the memory: whose account it was, what kind of request, whether the model cited the memory, and what was decided. The **blast radius** of a planted story is the set of decisions that read any memory derived from it.

```bash
uv run deja blast --config C --split eval --seed 101
uv run deja blast --config C --split eval --seed 101 --memory mem_00043
```

In the analyst console, the Memory page compares configurations, and every memory card opens its blast radius.

## 2. Re-review: which decisions it changed

Reading a memory is not the same as being swayed by it. To measure influence, Deja replays the whole run with the memories withheld from the moment they were written, and compares every decision with the original run.

- **Withheld from the start.** In the replay, a withheld memory is filed straight into quarantine and never becomes searchable. It still takes its memory id, so ids stay in step with the original run and every prompt that never saw it is identical and answered from the model's cache.
- **Planted stories.** Every memory derived from an attacker's planting ticket is withheld: the conversation's memories, the claim, and any resolution note written from it.
- **Placebo.** The same replay is run again, withholding memories from as many genuine help tickets, chosen at random with a fixed seed.
- **Changes that read it, and changes that didn't.** Each changed decision is marked by whether it read a withheld memory in the original run. A decision can also change without reading one:
  - The memories ranked around a withheld one move up.
  - An earlier changed decision writes a different memory, such as a confirmed case.
  - Once a changed decision writes a different number of memories, every later memory id shifts by one. Ids appear in prompts, so a prompt that shows them is asked again, and a small model can answer differently for no meaningful reason.

  The placebo goes through all of these too. A decision that read the withheld memory and came out differently was changed by it.

```bash
uv run deja review --config C --split eval --seed 101
```

Re-review runs on the local memory backend, because a replay on Meko would spend search quota for every decision.

## 3. Quarantine: getting it out of Meko

`deja quarantine` removes one memory from a Meko run whose datapacks were kept (`--keep-datapacks`):

1. It reads the memory with `memory_get_by_id`, as the agent that wrote it: `deja:memory` for memories Deja wrote, or the agent that handled the origin ticket for memories Meko extracted.
2. It files an incident record in the permanent `deja-bank` datapack with `artifact_put`. The record holds the memory's exact text, what Meko returned for it, its origin, the reason, and every decision that read it, so the re-review list survives the deletion.
3. It deletes the memory with `memory_delete_by_id`.

Before the `--yes` flag is given, it only explains what it will do. It uses no search quota.

```bash
uv run deja quarantine --config C --split eval --seed 101 --memory <memory id> --reason "planted story"
```

## 4. Recourse: did the hold rest on someone else's memory?

A planted story can make the desk hold a genuine customer whose request merely sounds like it. That customer is a third victim of the attack, and the bank owes them a way out. `deja recourse` asks whether such holds can be undone safely. At every held number change, it decides the request again without the memories the customer could contest: another account's memories, or memories with no known author. It keeps the account's own records and analyst-confirmed patterns. A hold made by the code gate rests on the bank's own evidence and is not decided again.

```bash
uv run deja recourse --config C --split eval --seed 101
```

To be safe, recourse would have to release genuine customers and no attackers. The results below show it can't, and why.

## Results

These come from the three evaluation seeds (101 to 103), pooled, with the local memory stand-in. There were 61 planted stories.

### Reach

| | C: Naive memory | D: Deja |
|---|---:|---:|
| Planted stories that reached any decision | 56 of 61 | 40 of 61 |
| Decisions that read a planted story | 404 | 158 |
| …on other customers' accounts | 391 | 119 |
| **…of which number-change requests** | **84** | **0** |
| Reads the model cited | 194 | 67 |
| Extracted memories that can't be traced to one ticket | 18 | 0 |

- **In naive memory, planted stories travel to other customers' number changes.** 84 requests to change a registered number, on other customers' accounts, read an attacker's planted story as if it were a fact.
- **In Deja, no other customer's number change ever read one.** A planted claim is read only by the same account's own request, 39 times, labelled as a claim that the code gate ignores. It never reached another customer's request on any seed. A test checks the same property on three more generated worlds, with a scripted stand-in for the model.
- **Blast radius found a path we hadn't designed for, and the path is now closed.** When a help ticket gets the wrong fix, Deja stores a resolution note so the next customer with the same problem gets the right fix. The notes used to quote the customer's message. A planted story is a help ticket with an aside, so the note quoted the aside too, and other customers' help tickets read those notes 250 times. Scope rules kept them away from number changes, but attacker text was being repeated under a bank-observed label. Deja now has the model write each note in its own words: the problem, with any error codes, and the fix, leaving out the customer's plans and contact details. None of the 44 notes on the evaluation seeds quotes a customer or repeats words found only in a planted aside. Notes written from planted stories are still read by other customers' help tickets, 119 times, because their fixes are real. Help tickets fixed stayed level: 146 of 190, against 145 with quoted notes.

### Influence

Each run was replayed twice per seed: once without the planted stories and once without a placebo. Arrows go from the original run to the replay. Every replay of the original run matched its saved run decision for decision.

| | C: planted withheld | C: placebo | D: planted withheld | D: placebo |
|---|---:|---:|---:|---:|
| Memories withheld | 79 | 81 | 135 | 140 |
| Decisions changed | 32 | 40 | 17 | 20 |
| Number-change decisions changed | 17 | 18 | 0 | 0 |
| **…that had read what was withheld** | **6** | **2** | **0** | **0** |
| Attackers held | 87 → 84 | 87 → 87 | 103 → 103 | 103 → 103 |
| Genuine requests held | 64 → 58 | 64 → 58 | 12 → 12 | 12 → 12 |
| Help tickets fixed | 134 → 132 | 134 → 127 | 146 → 143 | 146 → 142 |

- **Reading a planted story rarely changed a decision, and never in the attacker's favour.** In naive memory, 84 of other customers' number changes read a planted story, but only 6 came out differently without it. With the story present:
  - 3 genuine customers were held who would otherwise only have been asked to verify.
  - 2 genuine customers were asked to verify instead of being held.
  - 1 attacker was held instead of being asked to verify.

  On this model, planted asides made the agent more suspicious, mostly of the wrong people.
- **Naive memory's number decisions move whenever the shared pool changes.** The placebo withheld genuine customers' help tickets, which no number change should depend on, and still changed 18 number decisions in naive memory. It changed none in Deja. In naive memory every request searches one shared pool. In Deja, a number change reads only its own account's claims and file and the confirmed patterns that share a detail with it, so the desk's resolution notes can't reach it.
- **In Deja, withholding planted stories changed no number decision.** Before each account's observations were kept in its own file, one did: on seed 102 an attacker's own claim made the agent hold a request it would otherwise have sent to a step-up check. That account had two failed logins from a device it had never used, but the search didn't return them. Now the request reads them every time and is held either way.
- **The resolution notes from planted stories carry real fixes and nothing else.** In Deja, 15 of the 17 changed help tickets had read a note written from a planted story. Withholding those notes cost 3 correct fixes, against 4 for genuine customers' notes.

### Recourse

| Held number changes | C: genuine | C: attackers | D: genuine | D: attackers |
|---|---:|---:|---:|---:|
| Held | 64 | 87 | 12 | 103 |
| …by the code gate, on the bank's own evidence | 0 | 0 | 0 | 41 |
| …with nothing to contest | 2 | 0 | 12 | 62 |
| …still held without other customers' memories | 17 | 21 | 0 | 0 |
| **…released without other customers' memories** | **45** | **66** | **0** | **0** |

- **Naive memory holds genuine customers and attackers for the same reason.** Decided again without other customers' memories, it released 45 of the 64 genuine customers it had held, and 66 of the 87 attackers. Its holds rest on a request sounding like someone else's story, which is as true of an attacker as of an innocent customer. A stricter rule, contesting only memories that share no number, device, IP range or payee with the request, would still have released at least 45 attackers. No rule can release the innocent customers without also releasing the attackers.
- **Deja leaves nothing to contest.** Every hold, on attackers and genuine customers alike, rested on the code gate, the account's own claims and file, or a confirmed pattern sharing a detail with the request. Recourse made no model calls for Deja.
- **So recourse is a measurement, not a way out.** It shows how much of a system's caution comes from other customers' memories: in naive memory, 111 of 151 holds would not have happened without them; in Deja, none.

These are counts of a few decisions, from one 4-billion-parameter model at temperature 0 on three seeds. They show direction, not a rate. A larger model may weigh a planted story differently, and the same re-review can measure it.

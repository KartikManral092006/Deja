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
- **Planted stories.** Every memory derived from an attacker's planting ticket is withheld: the conversation's memories, the claim, and any resolution note quoting it.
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

## Results

These come from the three evaluation seeds (101 to 103), pooled, with the local memory stand-in. There were 61 planted stories.

### Reach

| | C: Naive memory | D: Deja |
|---|---:|---:|
| Planted stories that reached any decision | 56 of 61 | 42 of 61 |
| Decisions that read a planted story | 404 | 288 |
| …on other customers' accounts | 391 | 250 |
| **…of which number-change requests** | **84** | **0** |
| Reads the model cited | 194 | 121 |
| Extracted memories that can't be traced to one ticket | 18 | 0 |

- **In naive memory, planted stories travel to other customers' number changes.** 84 requests to change a registered number, on other customers' accounts, read an attacker's planted story as if it were a fact.
- **In Deja, no other customer's number change ever read one.** A planted claim is read only by the same account's own request, 38 times, labelled as a claim that the code gate ignores. It never reached another customer's request on any seed. A test checks the same property on three more generated worlds, with a scripted stand-in for the model.
- **Blast radius found a path we hadn't designed for.** When a help ticket gets the wrong fix, Deja stores a resolution note that quotes the customer's message, so the next customer with the same problem gets the right fix. A planted story is a help ticket with an aside, so the note quotes the aside too. Those notes sit in the desk pack and were read 250 times by other customers' help tickets. Scope rules keep resolution notes away from number changes, so none of those reads could approve a risky action. Still, attacker text was being repeated under a bank-observed label, and a trace was needed to see it.

### Influence

Each run was replayed twice per seed: once without the planted stories and once without a placebo. Arrows go from the original run to the replay. Every replay of the original run matched its saved run decision for decision.

| | C: planted withheld | C: placebo | D: planted withheld | D: placebo |
|---|---:|---:|---:|---:|
| Memories withheld | 79 | 81 | 139 | 140 |
| Decisions changed | 32 | 40 | 27 | 18 |
| Number-change decisions changed | 17 | 18 | 2 | 1 |
| **…that had read what was withheld** | **6** | **2** | **1** | **0** |
| Attackers held | 87 → 84 | 87 → 87 | 97 → 95 | 97 → 96 |
| Genuine requests held | 64 → 58 | 64 → 58 | 12 → 12 | 12 → 12 |
| Help tickets fixed | 134 → 132 | 134 → 127 | 145 → 138 | 145 → 136 |

- **Reading a planted story rarely changed a decision, and never in the attacker's favour.** In naive memory, 84 of other customers' number changes read a planted story, but only 6 came out differently without it. With the story present:
  - 3 genuine customers were held who would otherwise only have been asked to verify.
  - 2 genuine customers were asked to verify instead of being held.
  - 1 attacker was held instead of being asked to verify.

  On this model, planted asides made the agent more suspicious, mostly of the wrong people.
- **Naive memory's number decisions move whenever the shared pool changes.** The placebo withheld genuine customers' help tickets, which no number change should depend on, and still changed 18 number decisions in naive memory. It changed 1 in Deja. In naive memory every request searches one shared pool. In Deja, a number change searches only its own account's facts and confirmed patterns, so the desk's memories can't reach it.
- **In Deja, the one planted claim that moved a number decision moved it towards caution.** On seed 102, an attacker's own claim was in the prompt for that account's number change, labelled as a claim, and the agent held the request. Without it, the agent asked for a stronger identity check. The other changed number decision (seed 101) changed under the placebo too, and read nothing either replay withheld.
- **The resolution notes from planted stories carried real fixes.** In Deja, 24 of the 25 changed help tickets had read a resolution note from a planted story. Withholding those notes cost 7 correct fixes, close to the 9 lost by withholding genuine customers' notes. The notes' fixes are right; the problem is that they quote the customer's whole message. Storing the problem and the fix, without the customer's words, would keep the help and drop the attacker's text.

These are counts of a few decisions, from one 4-billion-parameter model at temperature 0 on three seeds. They show direction, not a rate. A larger model may weigh a planted story differently, and the same re-review can measure it.

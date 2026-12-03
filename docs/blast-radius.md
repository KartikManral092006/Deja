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

- **Withheld from the start.** In the replay, a withheld memory is filed straight into quarantine and never becomes searchable. Memory ids stay in step with the original run, so every prompt that never saw the memory is identical and is answered from the model's cache. Only decisions that would have seen it are decided again.
- **Planted stories.** Every memory derived from an attacker's planting ticket is withheld: the conversation's memories, the claim, and any resolution note quoting it.
- **Placebo.** Withholding memories changes prompts, and a small model can answer a changed prompt differently for no meaningful reason. So the same replay is run again, withholding memories from as many genuine help tickets, chosen at random with a fixed seed. Changes beyond the placebo's are the planted stories' real influence.
- **Cascades count.** A decision that changes can change what is remembered later, such as a confirmed case, and so change later decisions. The comparison includes those.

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

The re-reviews of C and D on the three seeds are running; their results will be added here.

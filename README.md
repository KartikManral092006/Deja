# Deja

A bank support desk whose shared memory can't be turned against it.

AI agents increasingly run support desks, and shared memory makes them faster: what one agent learns, every agent can reuse. It also opens a new attack path. A support desk can change a customer's registered phone number, and one-time passwords follow that number. An attacker can plant a story with one agent ("I'm moving abroad, my number will change next week") and cash it in with another agent days later, because shared memory remembered the story as a fact.

Deja runs the support, risk and case agents on one [Meko](https://mekodata.ai) memory, split by trust:
- what customers *say* is kept apart from what the bank has *verified*;
- a customer's claim can never approve a risky action;
- scams an analyst confirms become shared patterns, so every agent recognises them even when the wording changes.

Built for **ContextCon: Remember Everything**, Theme 3 (fraud detection), borrowing from Theme 2 (support), Theme 7 (auditability) and Theme 8 (token efficiency).

> **Status:** Phase 4 of 7. The synthetic world, the agents, both memory backends and the evaluation harness are built and tested. Real model runs, the analyst console and the final evaluation come next.

## Setup

Requires Python 3.12+ and [uv](https://docs.astral.sh/uv/).

```bash
uv sync
make check
```

`make check` runs the formatter check, the linter, strict type checking and the test suite.

Generating datasets needs no keys. The agents call a language model: by default a local model through [Ollama](https://ollama.com), which has no quota.

```bash
ollama pull qwen3:4b-instruct
```

To use Groq or Meko instead, copy `.env.example` to `.env` and add your own `GROQ_API_KEY` and `MEKO_API_KEY`.

## Generate a dataset

```bash
uv run deja generate --seed 7
uv run deja describe data/dev-seed-7
```

The same seed always produces the same dataset. `--split eval` writes every message from a separate set of wordings, kept for final results, so the system is never scored on text it was built against.

Each dataset directory contains:

| File | Contents | Who may read it |
|---|---|---|
| `accounts.jsonl` | What the bank knows about each customer: home city, registered number, devices, saved payees, typical spend | Agents, evaluator |
| `events.jsonl` | The event stream: logins, failed logins, password resets, new payees, transfers | Agents, evaluator |
| `tickets.jsonl` | Support tickets on chat and phone: the customer's message, contact details and any requested new number | Agents, evaluator |
| `ground_truth/event_labels.jsonl` | Fraud label, scenario, campaign and attack stage for every event | **Evaluator only** |
| `ground_truth/ticket_labels.jsonl` | The same for tickets, plus the correct fix, the story and the pre-drawn step-up result | **Evaluator only** |
| `manifest.json` | Generator settings and record counts | Everyone |

Labels sit in their own folder so the detection system can never read the answers.

## Run the comparison

```bash
uv run deja run --config A --seed 7
uv run deja run --config D --seed 7 --yes
uv run deja compare --seed 7
```

| Config | What it is |
|---|---|
| A | Scripted policy: runbook keyword matching and a step-up check for every number change |
| B | LLM support agents without memory |
| C | LLM agents sharing one memory. Conversations are stored the default way, so customer statements become unattributed memories |
| D | Deja: memory split by trust (transcripts quarantined, claims labelled with their account, bank observations, confirmed scam signatures), recall scoped by account, each confirmed signature shown with the exact numbers, devices, IP ranges or payees it shares with the request, and a code gate |
| D-no-patterns | Ablation: D with confirmed scam signatures kept out of the prompt. Everything else, including the gate and the watchlist, stays the same, so the difference from D is what the shared signatures contribute |

In B, C and D the model can never approve a number change directly: an approval becomes a step-up check. The configurations differ in when they send a request to the fraud team.

Configurations B to D use the local model unless you pass `--provider groq`. Because Groq has a quota, it also needs `--yes`. Answers are cached per model in `.cache/llm`, so a rerun costs nothing.

To pool several seeds, repeat `--seed`, for example on the evaluation seeds:

```bash
uv run deja compare --split eval --seed 101 --seed 102 --seed 103
```

A configuration is left out unless it has a run for every seed. Takeovers depend on which attackers happen to pass a step-up check, so the scorecard also reports two measures that don't: attackers held at the desk, and expected takeovers at the step-up pass rate.

### Run on Meko

C, D and the ablation keep their memory in a local stand-in by default. Add `--backend meko` to keep it in Meko instead (`MEKO_API_KEY` must be set in `.env`):

```bash
uv run deja run --config D --world tiny --seed 0 --backend meko --yes
uv run deja run --config D --seed 7 --backend meko --yes
uv run deja compare --seed 7 --backend meko
```

Try a **tiny world** first. `--world tiny` (on `generate`, `run` and `compare`) builds 14 days with one campaign of 2–3 victims, two genuine number changes and one look-alike of each kind: 7–11 tickets, so a D run on Meko costs about 25 searches instead of about 310. Tiny-world logs end in `-tiny.json` and are never mixed with full-world results.

- **Fresh datapacks for each run.** Every run creates its own datapacks, one per memory pack (four for D, one for C), so no run reads another's memory. They are deleted when the run ends, even if it fails. Pass `--keep-datapacks` to keep them for inspection in the Meko UI; their ids are printed and saved in the run log.
- **Lifetime quota.** Meko's Free tier allows 1,000 memory searches and 1,000 conversation messages per account, ever. One D run on one seed uses about 310 searches and 150 conversation messages. The command shows the exact counts and only runs with `--yes`.
- **Failures follow Meko's guidance.** A rate limit waits 60 seconds and tries again, up to three times. Other failures of a search, memory write or conversation message are retried once; conversation messages carry a dedup seed so a retry can't store a turn twice. A spent quota is never retried: the run stops with Meko's error.
- **Separate logs.** Meko runs are logged under `runs/<model>-meko/`, apart from local runs.

## Analyst console

`deja console` turns saved runs into a static web page. Open `site/index.html` in any browser; there is no server and nothing to install.

```bash
uv run deja console --split eval --seed 101 --seed 102 --seed 103
open site/index.html
```

- **Results:** the pooled scorecard, the four headline measures as charts, and what confirmed patterns add.
- **Tickets:** every ticket, with each configuration's decision checked against ground truth. Open one to see the model's stated reason, the code gate's reasons, and every memory it recalled, with its datapack, its trust label and whether the model cited it.
- **Attacks:** every victim, how each configuration's run ended for them (held at the desk, failed the step-up, taken over, or robbed), and their timeline from probe to cash-out.
- **Memory:** what each datapack holds and how often it was recalled. With naive memory, the most recalled memories are customers' own stories with no author; Deja stores the transcripts and never reads them.

A link can open one view directly: `site/index.html#tickets/103/tkt_0028` shows an attack that the code gate held while B and C lost ₹8,200. The command takes the same `--world`, `--backend` and `--provider` options as `compare`.

## What the generator simulates

With default settings: 200 accounts over 30 days, about 1,450–1,570 events and 140–155 support tickets.

**The attack path.** Every attack goes through the support desk:

```
probe (failed logins) → plant a story (some campaigns) → ask support to change the number
  → log in from a new device → add a mule payee → ₹1 test transfer → cash-out
```

| Scenario | What happens | Why it is there |
|---|---|---|
| Baseline | Customers log in from their own devices and pay known payees. Some mistype passwords, send ₹1 test transfers to new payees, raise help tickets (8 recurring issues) or change their number for ordinary reasons. | Normal traffic, including harmless noise that looks like attack signals |
| Campaign | Five campaigns of 4–7 victims, each using one story: a relocation abroad, a family member who will call, a number being ported, a lost phone, a damaged SIM, or a stolen phone. Three of these are *planted*: the attacker mentions the story in a harmless ticket, then cites it days later on the other channel. Victims share the campaign's cover-story details (employer, country, helper's name, place) and reuse some of its devices, IP ranges, mule accounts and phone numbers. | The case where shared memory should help |
| Control | Two campaigns with the same attack path, but each victim gets a different story, fresh details and fresh infrastructure. | Memory should **not** help here. If it does, something is leaking. |
| Look-alike | Genuine customers who look like attacks: travelling, a lost phone followed by a new-device login, a new landlord paid a large rent, a customer on a mobile IP range an attacker used earlier, and a real relocation announced in advance. | Measures false alarms, including stale memory |

**Help issues.** Five of the eight recurring issues have a written runbook, which will go into the knowledge base. The other three have misleading symptoms: each one points to a plausible fix in the 11-fix catalogue that is wrong, and the real fix is only known from how an earlier ticket was resolved. In a check with Groq, an agent without memory chose the wrong fix every time.

**Step-up checks are imperfect.** Each number-change request carries a pre-drawn result: attackers pass a step-up check 30% of the time (SIM swap, phished OTP), and genuine customers fail 15% of the time (a lost phone). Every system configuration therefore faces the same coin flips.

Every identifier uses the same format whether it belongs to an attacker or a customer, and no message contains a word that reveals its label.

**Known limitations**
- 12–16% of events and about 45% of number-change requests are attacks, far above real-world rates. This keeps a small stream measurable. Results are reported per class (attacks stopped, genuine customers blocked), which does not depend on the mix.
- Messages come from 72 hand-written templates plus 188 rewordings by an LLM (Groq, `qwen/qwen3.8-27b`). Every rewording was checked automatically (same placeholders, no label words, no duplicates) and read by hand; 10 that changed the meaning were removed. Dev and eval rewordings use different customer personas.

## Project layout

```
src/deja/
├── domain.py          Accounts, events, tickets, labels and their validation rules
├── ground_truth.py    Victim grouping for the evaluator
├── cli.py             The deja command
├── configs.py         Configurations A to D and the ablation
├── settings.py        Settings loaded from .env
├── agents/            Support, risk and gate logic, prompts, evidence filter, watchlist
├── console/           The analyst console: run data export and the static web page
├── memory/            Memory layouts, the local stand-in, the Meko backend and per-run
│                      Meko datapacks
├── runtime/           Run loop, environment, analyst, run logs and scorecards
├── support/           The bank's fix catalogue and runbooks
├── meko/              Typed client for the Meko MCP server
├── llm/               Chat client for the local model and Groq, with an answer cache
├── generator/         Seeded synthetic world: population, baseline, help desk, campaigns,
│   │                  look-alikes
│   └── templates/     Message templates and reviewed rewordings, separate dev and eval sets
└── storage/           JSONL dataset files
docs/                  The demo video script
scripts/               Meko and Groq checks, and the template rewording tool
tests/                 Invariant tests run across several seeds
```

# Deja

A bank support desk whose shared memory can't be turned against it.

AI agents increasingly run support desks, and shared memory makes them faster: what one agent learns, every agent can reuse. It also opens a new attack path. A support desk can change a customer's registered phone number, and one-time passwords follow that number. An attacker can plant a story with one agent ("I'm moving abroad, my number will change next week") and cash it in with another agent days later, because shared memory remembered the story as a fact.

Deja runs the support, risk and case agents on one [Meko](https://mekodata.ai) memory, split by trust:
- what customers *say* is kept apart from what the bank has *verified*;
- a customer's claim can never approve a risky action;
- scams an analyst confirms become shared patterns, so every agent recognises them even when the wording changes.

**[Open the analyst console](https://kartikmanral092006.github.io/Deja/)**. It starts with a short story for bankers: how a takeover works, what naive shared memory does with a planted story, and how Deja files memory by who said it. Then you can check every decision on the three evaluation seeds yourself. It runs in the browser with nothing to install.

Built for **ContextCon: Remember Everything**, Theme 3 (fraud detection), borrowing from Theme 2 (support), Theme 7 (auditability) and Theme 8 (token efficiency).

> **Status:** the synthetic world, the agents, both memory backends, the evaluation harness and the analyst console are built and tested. The results below use the local memory stand-in. On Meko, a tiny-world smoke run of Deja has passed; full evaluation runs on Meko come next.

## Results

Three evaluation seeds (101 to 103), pooled: 116 attacker requests to change a number, 138 genuine ones and 190 help tickets. The agents use `qwen3:4b-instruct` locally at temperature 0, and memory is the local stand-in.

| Measure | A: Scripted | B: No memory | C: Naive memory | D: Deja |
|---|---|---|---|---|
| Attackers held at the desk (higher is better) | 0 of 116 (0%) | 17 of 116 (15%) | 87 of 116 (75%) | **103 of 116 (89%)** |
| Genuine customers held (lower is better) | 0 of 138 (0%) | 19 of 138 (14%) | 64 of 138 (46%) | **12 of 138 (9%)** |
| Expected takeovers (lower is better) | 34.8 | 29.7 | 8.7 | **3.9** |
| Help tickets fixed | 48 of 190 (25%) | 109 of 190 (57%) | 134 of 190 (71%) | **146 of 190 (77%)** |
| Help issues only memory can fix | 0 of 62 | 0 of 62 | 21 of 62 | **33 of 62** |
| Model tokens | 0 | 202,245 | 416,705 | 284,819 |

- **Naive memory stops attackers by holding many genuine customers too.** C holds 75% of attackers but also 46% of genuine customers. Its memory keeps every customer's story with no author or trust label, so the model can't tell a verified fact from another customer's claim.
- **Deja holds more attackers than C (103 against 87) and far fewer genuine customers (12 against 64).** The code gate added 41 of Deja's 103 attacker holds and never held a genuine customer. Deja's strongest signal is a bank observation on the same account, and every attacker request with one was held (95 of 95). The bank keeps each account's observations in that account's own file, so a number change reads them however the request is worded. When observations were found by searching instead, 16 of these 95 requests never saw theirs.
- **Confirmed scam patterns add a small, consistent layer.** With patterns kept out of the prompt (`D-no-patterns`), 100 attackers are held instead of 103 and expected takeovers rise from 3.9 to 4.8. Genuine customers are unaffected: no genuine request was ever shown a pattern.
- **Planted stories never got an attacker approved.** No model proposed approving an attack in any configuration. In this world, naive memory's harm is false holds, not takeovers.
- **Naive memory's holds rest on resemblance, Deja's on evidence.** Each held number change was decided again without other customers' memories. Naive memory then released 45 of its 64 held genuine customers, and 66 of its 87 held attackers: it holds both for the same reason, that the request sounds like someone else's story. In Deja there was nothing to take away. Every hold rested on the code gate, the account's own records or a confirmed pattern sharing a detail with the request.
- **Memory costs tokens, Deja's less than naive memory's.** C uses 2.1 times B's tokens and Deja 1.41 times, including the calls that write its resolution notes, so Deja uses 32% fewer tokens than C.
- **Expected takeovers** count attackers approved outright plus 30% of those sent to a step-up check, the rate at which attackers pass one. Money lost depends on which attackers happened to pass their pre-drawn check, so it isn't used to compare configurations.

**Limits:** one small local model, synthetic data, three seeds and no confidence intervals. These numbers come from the local memory stand-in; the same comparison on Meko is the next step.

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
| D | Deja: memory split by trust (transcripts quarantined, claims labelled with their account, bank observations filed by account, confirmed scam signatures), recall scoped by account, each confirmed signature shown with the exact numbers, devices, IP ranges or payees it shares with the request, resolution notes written in the desk's own words, and a code gate |
| D-no-patterns | Ablation: D with confirmed scam signatures kept out of the prompt. Everything else, including the gate and the watchlist, stays the same, so the difference from D is what the shared signatures contribute |

In B, C and D the model can never approve a number change directly: an approval becomes a step-up check. The configurations differ in when they send a request to the fraud team.

Configurations B to D use the local model unless you pass `--provider groq`. Because Groq has a quota, it also needs `--yes`. Answers are cached per model in `.cache/llm`, so a rerun costs nothing.

To pool several seeds, repeat `--seed`, for example on the evaluation seeds:

```bash
uv run deja compare --split eval --seed 101 --seed 102 --seed 103
```

A configuration is left out unless it has a run for every seed. Takeovers depend on which attackers happen to pass a step-up check, so the scorecard also reports two measures that don't: attackers held at the desk, and expected takeovers at the step-up pass rate.

### Run on Meko

By default, runs use local stand-ins for Meko. Add `--backend meko` to make Meko the whole context layer for B, C, D and the ablation (`MEKO_API_KEY` must be set in `.env`):

```bash
uv run deja run --config D --world tiny --seed 0 --backend meko --yes
uv run deja run --config D --seed 7 --backend meko --yes
uv run deja compare --seed 7 --backend meko
```

Try a **tiny world** first. `--world tiny` (on `generate`, `run` and `compare`) builds 14 days with one campaign of 2–3 victims, two genuine number changes and one look-alike of each kind: 7–11 tickets, so a D run on Meko costs at most 25 memory searches instead of about 320. Tiny-world logs end in `-tiny.json` and are never mixed with full-world results.

- **The bank's permanent records.** A `deja-bank` datapack holds the runbooks in Meko's knowledge base and every analyst case file as an artifact. Each run finds or creates it, and publishes any runbook that isn't already indexed. Help agents find runbooks with `knowledgebase_search`, using a score floor calibrated on the dev split.
- **Fresh memory for each run.** Every run creates its own memory datapacks, one per memory pack (four for D, one for C), so no run reads another's memory. They are deleted when the run ends, even if it fails. Pass `--keep-datapacks` to keep them for inspection in the Meko UI; their ids are printed and saved in the run log.
- **Every pattern cites its evidence.** When an analyst confirms a scam, the case file is filed under its SHA-256, and the confirmed pattern carries that hash in its metadata.
- **Lifetime quota.** Meko caps memory searches and knowledge-base searches per account, ever: 1,000 each on Free, 5,000 each on Standard. One D run on one eval seed uses at most about 320 memory searches, 64 knowledge-base searches and 150 conversation messages. The command shows these upper bounds and only runs with `--yes`.
- **Failures follow Meko's guidance.** A rate limit waits 60 seconds and tries again, up to three times. Other failures of a search, memory write, artifact or conversation message are retried once; conversation messages carry a dedup seed so a retry can't store a turn twice. A spent quota is never retried: the run stops with Meko's error.
- **Separate logs.** Meko runs are logged under `runs/<model>-meko/`, apart from local runs. The scripted baseline A never calls Meko.

[How Deja uses Meko](docs/meko.md) covers each Meko tool and its job, the runbook floor calibration, the evidence chain, what we measured about Meko and what Deja deliberately leaves unused.

## Blast radius

When a conversation turns out to be a fraudster planting a story, Deja can show where the story went, which decisions it changed, and take it out of Meko:

```bash
uv run deja blast --config C --split eval --seed 101                       # where each planted story went
uv run deja blast --config C --split eval --seed 101 --memory mem_00043    # every decision one memory reached
uv run deja review --config C --split eval --seed 101                      # replay without them, against a placebo
uv run deja recourse --config C --split eval --seed 101                    # decide each hold again without other customers' memories
uv run deja quarantine --config C --split eval --seed 101 --memory <id> --reason "planted story"   # on a kept Meko run
```

Across the three evaluation seeds, planted stories reached **84 number-change requests on other customers' accounts in naive memory, and none in Deja**.

Reaching a decision is not the same as changing it. Replaying the runs without the planted stories changed 6 of those 84 decisions, and none in the attacker's favour: in 3 of them, the story had made the agent hold a genuine customer who would otherwise only have been asked to verify. A placebo was more telling. Withholding genuine customers' help tickets moved 18 number decisions in naive memory, and none in Deja, whose number changes read only their own account's records and the confirmed patterns that share a detail with them.

Tracing also found a path we hadn't designed for. Deja's resolution notes used to quote the customer's message, so planted asides reached 250 other customers' help tickets, though never a number change. The notes are now written in the desk's own words, the problem and the fix: none of the 44 notes on the evaluation seeds quotes a customer or repeats a planted aside, and help tickets fixed stayed level.

Recourse asks whether a customer held because of someone else's memory could be released safely. In naive memory it would release 45 of 64 held genuine customers, but also 66 of 87 held attackers, so it can't. In Deja no hold rests on another customer's memory.

[Blast radius](docs/blast-radius.md) explains the trace, the replay and its placebo, recourse, and the quarantine.

## Analyst console

The console is a static web page built from saved runs. The evaluation seeds are [published online](https://kartikmanral092006.github.io/Deja/).

- **Overview:** a landing page for people who work in banks. It opens on an interactive 3D rosette: drag the rings, or point at one to read what it holds. A real attack runs sideways step by step, a planted story goes into naive memory and comes back with no author, and Deja's design is laid out card by card. It ends with where every request ended up and one request answered four ways.
- **Results:** the pooled scorecard, the headline measures as charts, a flow of where every attacker and every genuine customer ended up, and what the code gate and confirmed patterns each add.
- **Tickets:** every ticket, with each configuration's decision checked against ground truth. Open one to see the model's stated reason, the code gate's reasons, and every memory it recalled, with its datapack, its trust label and whether the model cited it.
- **Attacks:** every victim, how each configuration's run ended for them (held at the desk, failed the step-up, taken over, or robbed), and their timeline from probe to cash-out.
- **Memory:** what each datapack holds and how often it was recalled. With naive memory, the most recalled memories are customers' own stories with no author; Deja stores the transcripts and never reads them. It also compares where planted stories went in each configuration, and every memory opens its blast radius: each decision that read it, on whose account, and what was decided ([`#memory/101/C/mem_00043`](https://kartikmanral092006.github.io/Deja/#memory/101/C/mem_00043)).

Every term a banker might not know (step-up check, datapack, code gate, look-alike and so on) is explained where it appears and in a glossary. The page follows the system's light or dark setting (black and gold, or ivory and gold). With reduced motion turned on, page transitions, pinned scenes and every animation are replaced by their final state.

A link can open one view directly: [`#tickets/103/tkt_0028`](https://kartikmanral092006.github.io/Deja/#tickets/103/tkt_0028) shows an attack that the code gate held while B and C lost ₹8,200.

**Build it locally.** The page lives in `web/` (React, TypeScript, Vite, three.js, GSAP and Lenis) and needs Node 22 or later. `deja console` exports saved runs as `data.js`, which the page reads.

```bash
make web-install
make site       # builds the page into site/ and exports the evaluation seeds next to it
make serve      # then open http://127.0.0.1:8000
```

A built page has to be served over HTTP. Browsers won't run its scripts from a `file://` address. To export other runs, `deja console` takes the same `--seed`, `--world`, `--backend` and `--provider` options as `compare`. For development, export into `web/public` and start the dev server:

```bash
uv run deja console --split eval --seed 101 --seed 102 --seed 103 --out web/public
npm --prefix web run dev
```

`make web-check` runs the page's type check, lint and tests. Its TypeScript types are generated from the Python data model: `make web-types` regenerates them, and a Python test fails if they fall out of step. Charts use [Apache ECharts](https://echarts.apache.org), including its Sankey diagram and an [echarts-gl](https://github.com/ecomfe/echarts-gl) 3D overview that loads only when needed. The animated number, odometer, split-text, spotlight-card and contour-landscape components come from [React Bits](https://reactbits.dev) (MIT + Commons Clause), copied into `web/src/vendor` and type-checked as their own TypeScript project. The social preview image (`web/public/og.png`) shows the evaluation numbers and should be regenerated if they change.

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
├── console/           Run data export for the analyst console
├── memory/            Memory layouts, the local stand-in, the Meko backend and per-run
│                      Meko datapacks
├── runtime/           Run loop, environment, analyst, run logs, scorecards, blast radius,
│                      re-review and quarantine
├── support/           The bank's fix catalogue and runbooks
├── meko/              Typed Meko client, retry policy, and the bank's permanent records:
│                      runbooks in the knowledge base, case files as artifacts
├── llm/               Chat client for the local model and Groq, with an answer cache
├── generator/         Seeded synthetic world: population, baseline, help desk, campaigns,
│   │                  look-alikes
│   └── templates/     Message templates and reviewed rewordings, separate dev and eval sets
└── storage/           JSONL dataset files
web/                   The analyst console page: story, results, tickets, attacks and memory
docs/                  How Deja uses Meko, blast radius, and the demo video script
scripts/               Meko and Groq checks, the runbook floor calibration and the template
                       rewording tool
tests/                 Invariant tests run across several seeds
```

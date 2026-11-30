# Deja

A bank support desk whose shared memory can't be turned against it.

AI agents increasingly run support desks, and shared memory makes them faster: what one agent learns, every agent can reuse. It also opens a new attack path. A support desk can change a customer's registered phone number, and one-time passwords follow that number. An attacker can plant a story with one agent ("I'm moving abroad, my number will change next week") and cash it in with another agent days later, because shared memory remembered the story as a fact.

Deja runs the support, risk and case agents on one [Meko](https://mekodata.ai) memory, split by trust:
- what customers *say* is kept apart from what the bank has *verified*;
- a customer's claim can never approve a risky action;
- scams an analyst confirms become shared patterns, so every agent recognises them even when the wording changes.

Built for **ContextCon: Remember Everything**, Theme 3 (fraud detection), borrowing from Theme 2 (support), Theme 7 (auditability) and Theme 8 (token efficiency).

> **Status:** Phase 1 of 7. The event-stream generator is finished and tested. Support tickets, the Meko memory layer, the agents, the analyst console and the evaluation come next.

## Setup

Requires Python 3.12+ and [uv](https://docs.astral.sh/uv/).

```bash
uv sync
make check
```

`make check` runs the formatter check, the linter, strict type checking and the test suite.

## Generate a dataset

```bash
uv run deja generate --seed 7
uv run deja describe data/seed-7
```

The same seed always produces the same dataset. Each dataset directory contains:

| File | Contents | Who may read it |
|---|---|---|
| `accounts.jsonl` | What the bank knows about each customer: home city, registered devices, saved payees, typical spend | Scorer, agents, evaluator |
| `events.jsonl` | The event stream: logins, credential changes, new payees, transfers | Scorer, agents, evaluator |
| `ground_truth/labels.jsonl` | Fraud label, scenario, campaign and kill-chain stage for every event | **Evaluator only** |
| `manifest.json` | Generator settings and record counts | Everyone |

Labels sit in their own folder so the detection system can never read the answers.

## What the generator simulates

With default settings: 200 accounts over 30 days, about 1,350–1,500 events.

| Scenario | What happens | Why it is there |
|---|---|---|
| Baseline | Customers log in from their own devices, at home or on mobile data, and pay known payees. A few add new payees or reset passwords. | Normal traffic, including harmless noise |
| Campaign | Five attack campaigns of 4–7 victims each. Each victim goes through the full kill chain: login from a new device, credential change, new payee, cash-out. Later victims reuse some of the campaign's device farm, IP range, mule accounts or takeover method, and vary the rest. | The case where shared memory should help |
| Control | Two campaigns with the same kill chain, but every victim gets fresh infrastructure. | Memory should **not** help here. If it does, something is leaking. |
| Look-alike | Harmless customers who look suspicious: travelling, a new phone, a new landlord paid a large rent, and a genuine customer on a mobile-carrier IP range that an attacker used earlier. | Measures false alarms, including stale memory |

Every identifier uses the same format whether it belongs to an attacker or a customer, so formats can't give attacks away.

**Known limitation:** 10–12% of events are fraud, far above real-world rates. This keeps the evaluation measurable on a small stream, and the write-up will say so.

## Project layout

```
src/deja/
├── domain.py          Accounts, events, labels and their validation rules
├── ground_truth.py    Victim grouping for the evaluator
├── cli.py             The deja command
├── generator/         Seeded synthetic data: population, baseline, campaigns, look-alikes
└── storage/           JSONL dataset files
tests/                 Invariant tests run across several seeds
```

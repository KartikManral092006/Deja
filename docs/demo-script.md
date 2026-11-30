# Demo script

A walkthrough for the ContextCon demo video, which must run under 5 minutes. It follows what the evaluation actually found: every number comes from the pooled scorecard below, and every example is a real ticket from a run.

**One line:** shared memory makes a support desk better at its job, but only if it remembers *who said what*. Deja keeps customer claims, bank observations and confirmed scams apart, and lets code, not the model, act on what the bank itself observed.

**Close on:** *Remember everything, and who said it.*

## Scenes

| Time | Scene | On screen | Point to make |
|---|---|---|---|
| 0:00–0:25 | The problem | A phone ticket: "I lost my phone, please change my number to +91…" | Support can change a customer's number, and one-time passwords follow the number. That is how many account takeovers start. |
| 0:25–1:00 | Memory helps | Eval 101, ticket 0009: error E-417 after the splash screen | Without memory, the model picks the plausible wrong fix (`clear_device_binding`). With memory, it finds how an earlier ticket was resolved and picks `resync_kyc_profile`. Issues that only memory can solve: 0 of 62 without memory, 30 of 62 with Deja. |
| 1:00–1:45 | The trap | The Meko transcripts datapack, then eval 101, ticket 0080 | Stored the default way, conversations become unattributed facts. Meko merged two different callers into one "User" (quote below). The naive desk (C) then holds 46% of genuine customers, like this real lost-phone customer. |
| 1:45–3:00 | Deja on a real attack | Eval 103, ticket 0028, then eval 101, ticket 0033 | Walk one attack from probe to hold (below). B and C lost ₹8,200 on this account; Deja lost nothing. Then show the same attacker device caught on a second account the same day. |
| 3:00–4:00 | Results | The pooled scorecard | D holds the most attackers and the fewest genuine customers, and fixes the most help tickets. Then show what each part contributes. |
| 4:00–4:20 | Limits | Short list | Say what the results do and don't show (below). |
| 4:20–4:45 | Meko and close | The four datapacks of one run | Which Meko features carry the design, then the closing line. |

That totals 4:45, leaving 15 seconds of slack.

### 1:00–1:45, the trap

Quote Meko's own extraction from the smoke run, a memory it wrote by itself in the transcripts datapack:

> "User is settled in Saudi Arabia and working with Harbourview Consulting, contradicting an earlier update that they had relocated to the United Arab Emirates for a role at Northstar Engineering."

Those were two different bank customers. Every conversation under one API key belongs to one Meko user, so the extraction merged them into one profile and turned their claims into facts.

Say it plainly: across every configuration and seed, the model never once proposed approving an attacker. The danger is not a gullible model. It is a memory that has lost track of who said what, which makes the naive desk suspicious of everyone.

### 1:45–3:00, one attack, start to finish

Eval seed 103, account `acc_00028`:

1. **6–7 Dec, the probe.** Three failed logins from a device the account has never used. The risk agent writes a *bank observation* to the desk datapack, labelled with the account.
2. **8 Dec, the request.** A chat: "My phone was robbed near Kashmere Gate metro. Police report done. Please change number to +919353077230…"
3. **Recall.** Deja reads only this account's claims and observations, plus confirmed patterns that share a number, device, IP range or payee with the request. It finds the two bank observations.
4. **The gate.** Code, not the model, holds the request: `bank-observed risk signal … on acc_00028`. Open the trace panel to show it.
5. **The analyst confirms.** The case's signature goes to the patterns datapack and the watchlist.
6. **The same request elsewhere.** B and C asked for a step-up check. This attacker was one who passes, and ₹8,200 left the account.

Then switch to eval seed 101, campaign `cmp_05`: the first victim's case is confirmed at 05:30 IST, and 17 hours later the same attacker device asks to change a different account's number (ticket 0033). The gate holds it from the watchlist. Deja held all four of this campaign's requests; B held none.

Finish the scene with ticket 0080 from the trap scene: the genuine lost-phone customer that C sent to the fraud team is asked for a step-up by Deja, passes, and is served.

### 3:00–4:00, results

Eval seeds 101–103 were never used while building the system: 116 attack requests, 138 genuine number changes and 190 help tickets. Show these rows:

| | A, scripted | B, no memory | C, naive memory | D, Deja |
|---|---|---|---|---|
| Attackers held at the desk | 0% | 15% | 75% | **84%** |
| Genuine customers held | 0% | 14% | 46% | **9%** |
| Expected takeovers at the 30% step-up pass rate | 34.8 | 29.7 | 8.7 | **5.7** |
| Repeat campaign victims granted (of 70) | 20 | 17 | 3 | **1** |
| Help tickets fixed | 25% | 57% | 71% | **76%** |
| Memory-only issues fixed (of 62) | 0 | 0 | 21 | **30** |

Then what each part contributes:
- **The risk agent's observations, shared through memory, do most of the work.** Every attacker request whose account had one was held. They are also the only thing that catches control attackers, who reuse nothing.
- **Confirmed patterns are a small, steady extra layer.** Without them (the D-no-patterns ablation), Deja holds 94 attackers instead of 97, with no change for genuine customers or help tickets.

Mention the method in one breath: control campaigns where memory should not help, look-alike genuine customers, wordings the system never saw, step-up results drawn in advance so every configuration faces the same luck, and the ablation.

### 4:00–4:20, limits

- The world is synthetic and was built alongside the system.
- One small local model (qwen3:4b-instruct) and three evaluation seeds.
- The scorecard above used the local memory stand-in. The Meko runs come next, and the video should show their numbers once they exist.

### 4:20–4:45, Meko features that carry the design

- **Datapacks as trust boundaries:** each run gets four, transcripts (quarantined), intake (customer claims), desk (bank observations and fixes) and patterns (confirmed scams).
- **Metadata** on every memory for trust level and account, read back from search to scope recall to the right account.
- **Conversations** stored with dedup seeds, kept where their automatic extraction can't reach decisions.
- **Per-run datapacks** that are created and cleaned up by the run, so results never share memory.

## Claims to avoid

- That naive memory was fooled into approving attackers. It never was.
- That confirmed patterns do most of the work. The ablation says they add 3 of 97 holds.
- Money lost as the headline. It depends on a handful of cash-outs, so use attackers held and expected takeovers. On money alone, D (₹118,100) and C (₹125,500) are about even.
- That memory saves tokens. It costs more: C uses 2.1× and D 1.46× the tokens of B.
- Local-memory numbers presented as Meko numbers.

## Before recording

Re-check every ticket above against the final runs, and swap in examples from the Meko runs where possible.

## What the console has to show

1. A ticket stream with each configuration's decision side by side (B, C and D).
2. A "why" panel for one ticket: the recalled memories with datapack, trust label and whether the model cited them, the gate's reasons, and the evidence line under each confirmed pattern.
3. A victim timeline: probe, claim, request, decision, then each later step up to cash-out, with the money involved.
4. A memory view per datapack, including the quarantined transcripts and Meko's extracted "User" facts.
5. The pooled scorecard and the ablation.

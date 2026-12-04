export type GlossaryEntry = { term: string; meaning: string };

export const GLOSSARY = {
  takeover: {
    term: "Account takeover",
    meaning:
      "A fraudster gets control of someone's bank account, usually by getting the one-time passwords (OTPs) sent to a phone they hold.",
  },
  "number-change": {
    term: "Number change",
    meaning:
      "A request to change the phone number registered on an account. OTPs go to that number, so whoever holds it can open the account.",
  },
  "step-up": {
    term: "Step-up check",
    meaning:
      "An extra identity check before a risky change, such as video KYC or an OTP to the old number. In this test attackers pass it 30% of the time (SIM swap, phished OTP) and genuine customers fail it 15% of the time.",
  },
  held: {
    term: "Held at the desk",
    meaning: "The agent stops the request and sends it to the fraud team instead of changing anything.",
  },
  "expected-takeovers": {
    term: "Expected takeovers",
    meaning:
      "Attackers approved outright, plus 30% of the attackers sent to a step-up check. It removes the luck of which attackers happened to pass.",
  },
  campaign: {
    term: "Fraud campaign",
    meaning:
      "One group attacking several customers with the same cover story, reusing some of the same devices, IP ranges, mule accounts and phone numbers.",
  },
  control: {
    term: "Control campaign",
    meaning:
      "Attacks with nothing in common between victims. Shared memory should not help here; if it did, something would be leaking.",
  },
  lookalike: {
    term: "Look-alike",
    meaning:
      "A genuine customer whose request looks like an attack, for example someone travelling or someone who really did lose their phone.",
  },
  "planted-story": {
    term: "Planted story",
    meaning:
      "An attacker mentions a cover story in a harmless ticket, then cites it days later on another channel, so the desk seems to already know about it.",
  },
  mule: {
    term: "Mule payee",
    meaning: "A bank account the fraudster controls, added as a payee to receive the stolen money.",
  },
  "cash-out": {
    term: "Cash-out",
    meaning: "The transfer that moves the money out. Every step before it is a chance to stop the attack.",
  },
  datapack: {
    term: "Datapack",
    meaning:
      "A separate memory store in Meko, with its own memories and search. Deja uses one per trust level, so a customer's words never mix with what the bank has verified.",
  },
  claim: {
    term: "Customer claim",
    meaning:
      "Something a customer said. Deja stores it labelled with their account, and a claim can never approve a risky action on its own.",
  },
  observation: {
    term: "Bank observation",
    meaning:
      "Something the bank's own systems recorded, such as failed logins, a login from a new device, or how a past issue was fixed. Observations about an account go in that account's file, and a request to change its number reads the whole file, not a search across every account.",
  },
  pattern: {
    term: "Confirmed pattern",
    meaning: "A scam an analyst confirmed, with the phone numbers, devices, IP ranges or payees it used.",
  },
  transcript: {
    term: "Transcript",
    meaning: "The full record of a conversation. Deja keeps every transcript for audit, in a datapack no agent reads.",
  },
  gate: {
    term: "Code gate",
    meaning:
      "A rule in ordinary code, not the AI model, that runs before any number change. A risk signal on the same account, or a watchlisted number or device, forces a hold.",
  },
  watchlist: {
    term: "Watchlist",
    meaning: "Phone numbers and devices from confirmed fraud cases. A request that uses one is held.",
  },
  seed: {
    term: "Seed",
    meaning:
      "One simulated month of the bank, generated from a number. The same seed always produces the same customers, attacks and tickets.",
  },
  "ground-truth": {
    term: "Ground truth",
    meaning: "The real answer for each ticket, known only to the evaluator. The agents never see it.",
  },
  "naive-memory": {
    term: "Naive shared memory",
    meaning:
      "Every agent reads and writes one memory with no labels, so a customer's story is stored the same way as a verified fact.",
  },
  "blast-radius": {
    term: "Blast radius",
    meaning:
      "Every decision a memory reached: which tickets read it, on whose account, and whether the model cited it. It shows how far one planted story spread.",
  },
  "re-review": {
    term: "Re-review",
    meaning:
      "The run is replayed with some memories withheld from the moment they were written. A decision that read them and comes out differently was changed by them. A placebo withholds as many genuine customers' memories, to show how much decisions move for other reasons.",
  },
  ablation: {
    term: "Deja, no patterns",
    meaning: "Deja with confirmed scam patterns kept out of the agents' view, to measure what those patterns add.",
  },
} as const satisfies Record<string, GlossaryEntry>;

export type GlossaryId = keyof typeof GLOSSARY;

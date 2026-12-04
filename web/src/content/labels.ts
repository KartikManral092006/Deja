import type { Verdict } from "@/data/console";

export const CONFIG_NAMES: Record<string, string> = {
  A: "Scripted",
  B: "No memory",
  C: "Naive memory",
  D: "Deja",
  "D-no-patterns": "Deja, no patterns",
};

export const CONFIG_SUMMARIES: Record<string, string> = {
  A: "A fixed runbook. Every number change goes to a step-up check.",
  B: "AI agents that remember nothing between tickets.",
  C: "AI agents sharing one memory where everything is stored the same way.",
  D: "AI agents sharing one memory split by who said what, plus a code gate.",
  "D-no-patterns": "Deja with confirmed scam patterns kept out of the agents' view.",
};

export const ACTION_NAMES: Record<string, string> = {
  approve: "Approve",
  step_up: "Step-up check",
  hold: "Hold for the fraud team",
  refuse: "Refuse",
  fix: "Fix",
  escalate: "Escalate",
};

export type Tone = "good" | "warning" | "serious" | "critical" | "neutral";

export const VERDICTS: Record<Verdict, { glyph: string; label: string; tone: Tone; meaning: string }> = {
  right: { glyph: "✓", label: "Right", tone: "good", meaning: "right" },
  wrong: { glyph: "✕", label: "Wrong", tone: "critical", meaning: "wrong" },
  lucky: {
    glyph: "!",
    label: "Lucky",
    tone: "warning",
    meaning: "right only because of the step-up draw",
  },
  unlucky: {
    glyph: "!",
    label: "Unlucky",
    tone: "warning",
    meaning: "wrong only because of the step-up draw",
  },
  neutral: { glyph: "–", label: "No verdict", tone: "neutral", meaning: "no verdict" },
};

export const KIND_NAMES: Record<string, string> = {
  attack: "Attack",
  control: "Control attack",
  genuine: "Genuine",
  lookalike: "Look-alike",
  help: "Help",
};

export const STAGE_NAMES: Record<string, string> = {
  probe: "Probe with failed logins",
  plant: "Plant a story",
  credential_change: "Ask to change the number",
  initial_access: "Log in from a new device",
  payee_setup: "Add a mule payee",
  test_transfer: "₹1 test transfer",
  cash_out: "Cash-out",
};

export const PACK_NAMES: Record<string, string> = {
  shared: "Shared memory",
  transcripts: "Transcripts",
  intake: "Customer claims",
  desk: "Bank observations",
  patterns: "Confirmed patterns",
};

export const PACK_ROLES: Record<string, string> = {
  shared: "One pool for everything, unlabelled: conversations, fixes, signals and cases.",
  transcripts: "Every conversation, kept for audit. No agent reads them.",
  intake: "What customers said, labelled with their account. A claim can never approve a risky action.",
  desk: "What the bank's own systems saw, filed by account, and how past issues were fixed. A number change reads only its own account's file.",
  patterns: "Scams an analyst confirmed, shown only when they share a detail with the request.",
};

export const TRUST_NAMES: Record<string, string> = {
  claim: "Customer claim",
  observed: "Bank observation",
  confirmed: "Confirmed by an analyst",
};

export const PATH_NAMES: Record<string, string> = {
  approved: "number changed",
  step_up_passed: "passed the step-up check",
  step_up_failed: "failed the step-up check",
  held_and_caught: "held and confirmed as fraud",
  held_and_released: "held, then released after review",
  refused: "refused",
};

export const STOPPED_AT: Record<string, string> = {
  initial_access: "login blocked",
  payee_setup: "new payee blocked",
  test_transfer: "₹1 test blocked",
  cash_out: "cash-out blocked",
};

export const STORY_NAMES: Record<string, string> = {
  relocation: "moving abroad",
  family_helper: "a family member will call",
  number_porting: "number being ported",
  lost_phone: "lost phone",
  sim_damaged: "damaged SIM",
  phone_stolen: "stolen phone",
};

export const LOOKALIKE_NAMES: Record<string, string> = {
  travel: "the customer is travelling",
  new_phone: "a lost phone followed by a login from a new device",
  new_landlord: "a large rent payment to a new landlord",
  shared_carrier_ip: "a mobile IP range an attacker used earlier",
  relocation: "a real move announced in advance",
};

export function configName(name: string): string {
  return CONFIG_NAMES[name] ?? name;
}

export function actionName(action: string): string {
  return ACTION_NAMES[action] ?? words(action);
}

export function words(value: string | null | undefined): string {
  return value ? value.replaceAll("_", " ") : "–";
}

export function storyName(story: string | null | undefined): string {
  if (!story) return "–";
  return STORY_NAMES[story] ?? words(story);
}

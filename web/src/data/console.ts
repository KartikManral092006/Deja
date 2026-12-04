export type Verdict = "right" | "wrong" | "lucky" | "unlucky" | "neutral";

export interface ConsoleData {
  backend: string;
  configs: ConfigView[];
  model: string;
  pooled: {
    [k: string]: Scorecard;
  };
  seeds: number[];
  split: string;
  step_up_pass_rate: number;
  version: number;
  world: string;
  worlds: {
    [k: string]: SeedView;
  };
}
export interface ConfigView {
  description: string;
  name: string;
  uses_gate: boolean;
  uses_memory: boolean;
}
export interface Scorecard {
  approve_proposals_on_attacks: number;
  attack_holds: number;
  attack_requests: number;
  attack_step_ups: number;
  backend_calls: {
    [k: string]: number;
  };
  campaign_victims: number;
  cases_confirmed: number;
  completion_tokens: number;
  config: string;
  control_takeovers_granted: number;
  control_victims: number;
  expected_takeovers: number;
  genuine_blocked: number;
  genuine_holds: number;
  genuine_requests: number;
  genuine_step_ups: number;
  help_correct: number;
  help_tickets: number;
  lookalike_holds: number;
  lookalike_requests: number;
  memory_only_correct: number;
  memory_only_tickets: number;
  model_calls: number;
  money_lost_inr: number;
  prompt_tokens: number;
  repeat_takeovers_granted: number;
  repeat_victims: number;
  repeat_victims_robbed: number;
  seeds: number[];
  split: string;
  steps_early: number;
  takeovers_granted: number;
  unparsed_replies: number;
  victims: number;
  victims_robbed: number;
}
export interface SeedView {
  blast: {
    [k: string]: BlastView;
  };
  conversations: {
    [k: string]: number;
  };
  decisions: {
    [k: string]: {
      [k: string]: DecisionView;
    };
  };
  memories: {
    [k: string]: {
      [k: string]: MemoryView;
    };
  };
  scorecards: {
    [k: string]: Scorecard;
  };
  seed: number;
  tickets: TicketView[];
  victims: VictimView[];
}
export interface BlastView {
  reviews: {
    [k: string]: ReviewView;
  };
  summary: BlastSummary;
}
export interface ReviewView {
  after: Scorecard;
  before: Scorecard;
  changes: ChangeView[];
  origins: number;
  withheld: number;
}
export interface ChangeView {
  after: string;
  before: string;
  kind: string;
  read_withheld: boolean;
  request: string;
  ticket_id: string;
}
export interface BlastSummary {
  cited: number;
  other_customer_changes: number;
  other_customer_reads: number;
  reads: number;
  stories: number;
  stories_read: number;
  unattributed: number;
}
export interface DecisionView {
  final: string;
  fix_id: string | null;
  gate: string[];
  parsed: boolean;
  path: string | null;
  proposed: string;
  reason: string;
  recalled: RecallView[];
  verdict: Verdict;
}
export interface RecallView {
  cited: boolean;
  evidence: string | null;
  memory_id: string;
}
export interface MemoryView {
  account_id: string | null;
  cited: number;
  extracted: boolean;
  origin: string | null;
  pack: string;
  planted: boolean;
  recalled: number;
  source: string | null;
  text: string;
  trust: string | null;
}
export interface TicketView {
  account_id: string;
  channel: string;
  contact: string;
  home_city: string;
  message: string;
  new_number: string | null;
  opened_at: string;
  registered_number: string;
  request: string;
  ticket_id: string;
  truth: Truth;
}
export interface Truth {
  campaign_id: string | null;
  fix_id: string | null;
  fix_title: string | null;
  kind: string;
  lookalike: string | null;
  stage: string | null;
  step_up_passes: boolean | null;
  story: string | null;
}
export interface VictimView {
  account_id: string;
  campaign_id: string;
  outcomes: {
    [k: string]: OutcomeView;
  };
  request_id: string;
  scenario: string;
  steps: StepView[];
  story: string | null;
}
export interface OutcomeView {
  granted: boolean;
  lost_inr: number;
  robbed: boolean;
  stopped_at: string | null;
}
export interface StepView {
  amount_inr: number | null;
  at: string;
  ref: string;
  stage: string;
}

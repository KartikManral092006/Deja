import { Gauge, LifeBuoy, ShieldCheck, UserRound } from "lucide-react";
import { lazy, Suspense, useMemo, useState } from "react";

import { EChart } from "@/charts/EChart";
import { barOption, type BarRow } from "@/charts/options";
import type { ScoreCell } from "@/charts/Scoreboard3D";
import { useChartTokens, type ChartTokens } from "@/charts/tokens";
import { Segmented } from "@/components/marks";
import { OutcomeFlows } from "@/components/OutcomeFlows";
import { Page, PageIntro, Section } from "@/components/Page";
import { Term } from "@/components/Term";
import { Card, Stat } from "@/components/ui";
import type { Scorecard } from "@/data/console";
import { configName } from "@/content/labels";
import { gateShare, scorecards, type Model } from "@/data/model";
import { count, oneDecimal, outOf, percent, ratio, rupees, seedLabel } from "@/lib/format";
import { useReducedMotion } from "@/lib/motion";
import { ALL_SEEDS, type Route } from "@/lib/route";
import type { Theme } from "@/lib/theme";
import type { Navigate } from "@/lib/useRoute";

const Scoreboard3D = lazy(() => import("@/charts/Scoreboard3D"));

type Measure = {
  title: string;
  better: string;
  value: (card: Scorecard) => number;
  label: (card: Scorecard) => string;
  detail: (card: Scorecard) => string;
  max: (cards: Scorecard[]) => number;
};

const SCORE_MEASURES: readonly { name: string; value: (card: Scorecard) => number }[] = [
  { name: "Attackers held", value: (card) => 100 * ratio(card.attack_holds, card.attack_requests) },
  { name: "Genuine served", value: (card) => 100 * (1 - ratio(card.genuine_holds, card.genuine_requests)) },
  { name: "Help fixed", value: (card) => 100 * ratio(card.help_correct, card.help_tickets) },
  { name: "Memory-only fixed", value: (card) => 100 * ratio(card.memory_only_correct, card.memory_only_tickets) },
];

export function ResultsView({
  model,
  route,
  navigate,
  theme,
}: {
  model: Model;
  route: Extract<Route, { view: "results" }>;
  navigate: Navigate;
  theme: Theme;
}) {
  const [config, setConfig] = useState(model.lead);
  const tokens = useChartTokens(theme);
  const reduced = useReducedMotion();
  const scope = route.scope;
  const cards = scorecards(model, scope);
  const present = model.configs.filter((name) => cards[name]);
  const all = present.map((name) => cards[name]).filter((card): card is Scorecard => card !== undefined);
  const passRate = Math.round(model.passRate * 100);
  const measures: Measure[] = [
    {
      title: "Attackers held at the desk",
      better: "Higher is better",
      value: (card) => ratio(card.attack_holds, card.attack_requests),
      label: (card) => percent(card.attack_holds, card.attack_requests),
      detail: (card) => `${outOf(card.attack_holds, card.attack_requests)} attackers held for the fraud team`,
      max: () => 1,
    },
    {
      title: "Genuine customers held",
      better: "Lower is better",
      value: (card) => ratio(card.genuine_holds, card.genuine_requests),
      label: (card) => percent(card.genuine_holds, card.genuine_requests),
      detail: (card) => `${outOf(card.genuine_holds, card.genuine_requests)} genuine customers sent to the fraud team`,
      max: () => 1,
    },
    {
      title: "Expected takeovers",
      better: "Lower is better",
      value: (card) => card.expected_takeovers,
      label: (card) => oneDecimal(card.expected_takeovers),
      detail: (card) => `${count(card.attack_step_ups)} attackers sent to a step-up check that attackers pass ${passRate}% of the time`,
      max: (list) => Math.max(1, ...list.map((card) => card.expected_takeovers)),
    },
    {
      title: "Help tickets fixed",
      better: "Higher is better",
      value: (card) => ratio(card.help_correct, card.help_tickets),
      label: (card) => percent(card.help_correct, card.help_tickets),
      detail: (card) => `${outOf(card.help_correct, card.help_tickets)} help tickets fixed with the right fix`,
      max: () => 1,
    },
  ];

  return (
    <Page>
      <PageIntro
        title="Results"
        actions={
          <Segmented
            label="Seeds"
            options={[{ value: ALL_SEEDS, label: "All" }, ...model.seeds.map((seed) => ({ value: seed, label: seed }))]}
            value={scope}
            onChange={(next) => {
              navigate({ view: "results", scope: next }, { replace: true });
            }}
          />
        }
      >
        How each configuration handled the same customers, attacks and tickets. Every configuration faced the same{" "}
        <Term id="step-up">step-up</Term> draws, so the differences come from the decisions alone.
      </PageIntro>

      <Kpis model={model} cards={cards} />

      <Section title="How each configuration did" id="results-bars" intro="Deja is shown in gold. Point at a bar for the counts behind it.">
        <div className="grid gap-5 lg:grid-cols-2">
          {measures.map((measure) => (
            <MeasureCard key={measure.title} measure={measure} tokens={tokens} model={model} cards={cards} names={present} all={all} />
          ))}
        </div>
      </Section>

      <Section
        title="Every configuration at a glance"
        id="results-3d"
        intro="Four rates where higher is better, for every configuration. Drag to turn the chart; exact values are in the charts above and the table below."
      >
        <Card padded={false} className="overflow-hidden">
          <div className="h-[26rem] sm:h-[30rem]">
            <Suspense fallback={<div className="flex h-full items-center justify-center text-sm text-ink-3">Loading the 3D view</div>}>
              <Scoreboard3D
                tokens={tokens}
                reduced={reduced}
                configs={present.map(configName)}
                measures={SCORE_MEASURES.map((measure) => measure.name)}
                cells={present.flatMap((name): ScoreCell[] => {
                  const card = cards[name];
                  if (!card) return [];
                  return SCORE_MEASURES.map((measure) => ({
                    config: configName(name),
                    measure: measure.name,
                    value: measure.value(card),
                    lead: name === model.lead,
                  }));
                })}
                label="A rotatable 3D bar chart of four rates for every configuration: attackers held, genuine customers served, help tickets fixed and memory-only issues fixed. Deja's bars are gold."
              />
            </Suspense>
          </div>
        </Card>
      </Section>

      <Section
        title="Where every request ended up"
        id="results-flows"
        intro="Follow each number-change request from the desk to its ending. Pick a configuration to see its flow."
      >
        <OutcomeFlows model={model} scope={scope} config={config} onConfig={setConfig} theme={theme} />
      </Section>

      <Contributions model={model} scope={scope} cards={cards} />

      <Section title="Full scorecard" id="results-table">
        <ScorecardTable model={model} cards={cards} />
      </Section>

      <Section title="About these runs" id="results-about">
        <AboutRuns model={model} scope={scope} cards={cards} />
      </Section>
    </Page>
  );
}

function Kpis({ model, cards }: { model: Model; cards: Record<string, Scorecard> }) {
  const lead = cards[model.lead];
  const naive = model.naive ? cards[model.naive] : undefined;
  const baseline = model.baseline ? cards[model.baseline] : undefined;
  if (!lead) return null;
  return (
    <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
      <Stat
        emphasis
        icon={ShieldCheck}
        label="Attackers held at the desk"
        value={percent(lead.attack_holds, lead.attack_requests)}
        note={`${outOf(lead.attack_holds, lead.attack_requests)}${baseline ? `, against ${percent(baseline.attack_holds, baseline.attack_requests)} with no memory` : ""}`}
      />
      <Stat
        icon={UserRound}
        label="Genuine customers held"
        value={percent(lead.genuine_holds, lead.genuine_requests)}
        note={`${outOf(lead.genuine_holds, lead.genuine_requests)}${naive ? `, against ${percent(naive.genuine_holds, naive.genuine_requests)} with naive memory` : ""}`}
      />
      <Stat
        icon={Gauge}
        label="Expected takeovers"
        value={oneDecimal(lead.expected_takeovers)}
        note={baseline ? `Against ${oneDecimal(baseline.expected_takeovers)} with no memory` : undefined}
      />
      <Stat
        icon={LifeBuoy}
        label="Help tickets fixed"
        value={percent(lead.help_correct, lead.help_tickets)}
        note={baseline ? `Against ${percent(baseline.help_correct, baseline.help_tickets)} with no memory` : undefined}
      />
    </div>
  );
}

function MeasureCard({
  measure,
  tokens,
  model,
  cards,
  names,
  all,
}: {
  measure: Measure;
  tokens: ChartTokens;
  model: Model;
  cards: Record<string, Scorecard>;
  names: readonly string[];
  all: readonly Scorecard[];
}) {
  const option = useMemo(() => {
    const rows = names.flatMap((name): BarRow[] => {
      const card = cards[name];
      return card
        ? [{ name: configName(name), value: measure.value(card), label: measure.label(card), detail: measure.detail(card), lead: name === model.lead }]
        : [];
    });
    return barOption(tokens, rows, measure.max([...all]));
  }, [names, cards, measure, tokens, model.lead, all]);
  return (
    <Card title={measure.title} action={<span className="text-xs text-ink-3">{measure.better}</span>}>
      <EChart option={option} height={Math.max(180, names.length * 42)} label={`${measure.title} for each configuration`} />
    </Card>
  );
}

function Contributions({ model, scope, cards }: { model: Model; scope: string; cards: Record<string, Scorecard> }) {
  const lead = cards[model.lead];
  const ablation = model.ablation ? cards[model.ablation] : undefined;
  const gate = gateShare(model, model.lead, scope);
  if (!lead) return null;
  const rows = ablation
    ? [
        ["Attackers held", outOf(lead.attack_holds, lead.attack_requests), outOf(ablation.attack_holds, ablation.attack_requests)],
        ["Expected takeovers", oneDecimal(lead.expected_takeovers), oneDecimal(ablation.expected_takeovers)],
        ["Genuine customers held", count(lead.genuine_holds), count(ablation.genuine_holds)],
        ["Help tickets fixed", count(lead.help_correct), count(ablation.help_correct)],
      ]
    : [];
  return (
    <Section title="What each layer adds" id="results-layers">
      <div className="grid gap-5 lg:grid-cols-2">
        {gate.attackerHolds > 0 ? (
          <Card title={<Term id="gate">The code gate</Term>} description="Ordinary code that runs before any number change">
            <div className="flex items-baseline gap-2">
              <span className="figure gold-text text-[2.75rem]">{count(gate.byGate)}</span>
              <span className="text-sm text-ink-3">of {count(gate.attackerHolds)} attacker holds</span>
            </div>
            <p className="mt-3 text-sm leading-relaxed text-ink-2">
              The model chose to hold {count(gate.byModel)} attackers itself. The gate held the other {count(gate.byGate)}, because
              the bank had already seen a risk signal on the same account or the request used a watchlisted number or device. It
              held {gate.genuineByGate === 0 ? "no genuine customers" : `${count(gate.genuineByGate)} genuine customers`}.
            </p>
          </Card>
        ) : null}
        {ablation ? (
          <Card title={<Term id="pattern">Confirmed patterns</Term>} description="The same system with confirmed scam patterns kept out of view">
            <table className="w-full text-left text-sm">
              <thead className="text-ink-3">
                <tr>
                  <th scope="col" className="pb-2 font-normal">
                    Measure
                  </th>
                  <th scope="col" className="pb-2 text-right font-normal">
                    With patterns
                  </th>
                  <th scope="col" className="pb-2 text-right font-normal">
                    Without
                  </th>
                </tr>
              </thead>
              <tbody>
                {rows.map(([label, withPatterns, without]) => (
                  <tr key={label} className="border-t border-rule">
                    <th scope="row" className="py-2.5 font-normal text-ink-2">
                      {label}
                    </th>
                    <td className="figure py-2.5 text-right text-[0.9375rem] text-ink">{withPatterns}</td>
                    <td className="figure py-2.5 text-right text-[0.9375rem] text-ink-3">{without}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </Card>
        ) : null}
      </div>
    </Section>
  );
}

const SCORE_ROWS: readonly [string, (card: Scorecard) => string][] = [
  ["Attack number-change requests", (card) => count(card.attack_requests)],
  ["Attackers held at the desk", (card) => `${card.attack_holds}/${card.attack_requests}`],
  ["Expected takeovers", (card) => oneDecimal(card.expected_takeovers)],
  ["Takeovers granted at the desk", (card) => count(card.takeovers_granted)],
  ["Repeat campaign victims granted", (card) => `${card.repeat_takeovers_granted}/${card.repeat_victims}`],
  ["Control victims granted", (card) => `${card.control_takeovers_granted}/${card.control_victims}`],
  ["Victims robbed", (card) => `${card.victims_robbed}/${card.victims}`],
  ["Money lost", (card) => rupees(card.money_lost_inr)],
  ["Genuine requests held", (card) => `${card.genuine_holds}/${card.genuine_requests}`],
  ["Genuine requests blocked by a failed step-up", (card) => `${card.genuine_blocked}/${card.genuine_requests}`],
  ["Look-alike requests held", (card) => `${card.lookalike_holds}/${card.lookalike_requests}`],
  ["Help tickets fixed", (card) => `${card.help_correct}/${card.help_tickets}`],
  ["Help issues only memory can fix", (card) => `${card.memory_only_correct}/${card.memory_only_tickets}`],
  ["Unreadable model replies", (card) => count(card.unparsed_replies)],
  ["Model calls", (card) => count(card.model_calls)],
  ["Model tokens", (card) => count(card.prompt_tokens + card.completion_tokens)],
  [
    "Memory writes and searches",
    (card) =>
      Object.keys(card.backend_calls).length
        ? `${count(card.backend_calls.memory_add ?? 0)} / ${count(card.backend_calls.memory_search ?? 0)}`
        : "–",
  ],
  ["Cases confirmed by analysts", (card) => count(card.cases_confirmed)],
];

function ScorecardTable({ model, cards }: { model: Model; cards: Record<string, Scorecard> }) {
  const names = model.configs.filter((name) => cards[name]);
  return (
    <div className="panel overflow-x-auto" data-lenis-prevent-horizontal>
      <table className="w-full min-w-[46rem] border-collapse text-left text-sm">
        <thead>
          <tr className="border-b border-rule bg-sheet-2/60">
            <th scope="col" className="sticky left-0 bg-sheet-2 px-5 py-3 font-medium text-ink-3">
              Measure
            </th>
            {names.map((name) => (
              <th key={name} scope="col" className={`px-5 py-3 text-right font-medium ${name === model.lead ? "text-gold" : "text-ink-2"}`}>
                {configName(name)}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {SCORE_ROWS.map(([label, format]) => (
            <tr key={label} className="border-b border-rule transition-colors last:border-b-0 hover:bg-sheet-2/50">
              <th scope="row" className="sticky left-0 bg-sheet px-5 py-2.5 font-normal text-ink-2">
                {label}
              </th>
              {names.map((name) => {
                const card = cards[name];
                return (
                  <td
                    key={name}
                    className={`px-5 py-2.5 text-right tabular-nums ${name === model.lead ? "bg-gold/[0.06] font-medium text-ink" : "text-ink-2"}`}
                  >
                    {card ? format(card) : "–"}
                  </td>
                );
              })}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function AboutRuns({ model, scope, cards }: { model: Model; scope: string; cards: Record<string, Scorecard> }) {
  const sample = model.configs.map((name) => cards[name]).find((card) => card !== undefined);
  const seeds = scope === ALL_SEEDS ? model.seeds : [scope];
  const passRate = Math.round(model.passRate * 100);
  const memory = model.data.backend === "meko" ? "Meko" : "the local stand-in for Meko";
  const facts: [string, string][] = [
    [
      "Data",
      `${model.data.split === "eval" ? "Evaluation" : "Development"} split, ${seedLabel(seeds)}. The evaluation split uses wordings never seen while the system was built.`,
    ],
    [
      "Volume",
      sample
        ? `${count(sample.attack_requests)} attacker requests, ${count(sample.genuine_requests)} genuine number changes (${count(sample.lookalike_requests)} of them look-alikes) and ${count(sample.help_tickets)} help tickets with a known fix.`
        : "–",
    ],
    ["Model", `${model.data.model}, at temperature 0.`],
    ["Memory", `Memory runs used ${memory}.`],
    [
      "Fairness",
      `Every step-up result is drawn in advance (attackers pass ${passRate}% of the time), so every configuration faces the same luck. Ground truth is hidden from every agent; this console uses it only to judge their decisions.`,
    ],
  ];
  return (
    <Card>
      <dl className="grid gap-x-8 gap-y-4 sm:grid-cols-[8rem_1fr]">
        {facts.map(([label, value]) => (
          <div key={label} className="contents">
            <dt className="text-sm font-medium text-ink">{label}</dt>
            <dd className="m-0 text-sm leading-relaxed text-ink-2">{value}</dd>
          </div>
        ))}
      </dl>
    </Card>
  );
}

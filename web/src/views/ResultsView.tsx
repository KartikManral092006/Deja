import { useState } from "react";

import { BarChart, type Bar } from "@/components/BarChart";
import { Segmented } from "@/components/marks";
import { OutcomeFlows } from "@/components/OutcomeFlows";
import { Filters, Page, PageIntro, Section } from "@/components/Page";
import { Term } from "@/components/Term";
import type { Scorecard } from "@/data/console";
import { configName } from "@/content/labels";
import { gateShare, scorecards, type Model } from "@/data/model";
import { count, oneDecimal, outOf, percent, ratio, rupees, seedLabel } from "@/lib/format";
import { ALL_SEEDS, type Route } from "@/lib/route";
import type { Navigate } from "@/lib/useRoute";

type Measure = {
  title: string;
  better: string;
  value: (card: Scorecard) => number;
  label: (card: Scorecard) => string;
  detail: (card: Scorecard) => string;
  max: (cards: Scorecard[]) => number;
};

export function ResultsView({
  model,
  route,
  navigate,
}: {
  model: Model;
  route: Extract<Route, { view: "results" }>;
  navigate: Navigate;
}) {
  const [config, setConfig] = useState(model.lead);
  const scope = route.scope;
  const cards = scorecards(model, scope);
  const passRate = Math.round(model.passRate * 100);
  const measures: Measure[] = [
    {
      title: "Attackers held at the desk",
      better: "Higher is better",
      value: (card) => ratio(card.attack_holds, card.attack_requests),
      label: (card) => percent(card.attack_holds, card.attack_requests),
      detail: (card) => `${outOf(card.attack_holds, card.attack_requests)} attackers held for the fraud team.`,
      max: () => 1,
    },
    {
      title: "Genuine customers held",
      better: "Lower is better",
      value: (card) => ratio(card.genuine_holds, card.genuine_requests),
      label: (card) => percent(card.genuine_holds, card.genuine_requests),
      detail: (card) => `${outOf(card.genuine_holds, card.genuine_requests)} genuine customers sent to the fraud team.`,
      max: () => 1,
    },
    {
      title: "Expected takeovers",
      better: "Lower is better",
      value: (card) => card.expected_takeovers,
      label: (card) => oneDecimal(card.expected_takeovers),
      detail: (card) =>
        `${count(card.attack_step_ups)} attackers sent to a step-up check that attackers pass ${passRate}% of the time.`,
      max: (all) => Math.max(1, ...all.map((card) => card.expected_takeovers)),
    },
    {
      title: "Help tickets fixed",
      better: "Higher is better",
      value: (card) => ratio(card.help_correct, card.help_tickets),
      label: (card) => percent(card.help_correct, card.help_tickets),
      detail: (card) => `${outOf(card.help_correct, card.help_tickets)} help tickets fixed with the right fix.`,
      max: () => 1,
    },
  ];
  const present = model.configs.filter((name) => cards[name]);
  const all = present.map((name) => cards[name]).filter((card): card is Scorecard => card !== undefined);

  return (
    <Page>
      <PageIntro title="Results">
        How each configuration handled the same customers, attacks and tickets. Every configuration faced the same{" "}
        <Term id="step-up">step-up</Term> draws, so the differences come from the decisions alone.
      </PageIntro>
      <Filters>
        <Segmented
          label="Seeds"
          options={[{ value: ALL_SEEDS, label: "All seeds" }, ...model.seeds.map((seed) => ({ value: seed, label: seed }))]}
          value={scope}
          onChange={(next) => {
            navigate({ view: "results", scope: next }, { replace: true });
          }}
        />
      </Filters>
      <Headline model={model} cards={cards} />
      <Section title="How each configuration did" id="results-bars">
        <div className="grid gap-5 [grid-template-columns:repeat(auto-fit,minmax(min(100%,30rem),1fr))]">
          {measures.map((measure) => (
            <BarChart
              key={measure.title}
              title={measure.title}
              better={measure.better}
              max={measure.max(all)}
              lead={model.lead}
              bars={present.flatMap((name): Bar[] => {
                const card = cards[name];
                return card
                  ? [{ key: name, value: measure.value(card), label: measure.label(card), detail: measure.detail(card) }]
                  : [];
              })}
            />
          ))}
        </div>
      </Section>
      <Section
        title="Where every request ended up"
        id="results-flows"
        intro="Follow each number-change request from the desk to its ending. Pick a configuration to see its flow."
      >
        <OutcomeFlows model={model} scope={scope} config={config} onConfig={setConfig} />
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

function Headline({ model, cards }: { model: Model; cards: Record<string, Scorecard> }) {
  const lead = cards[model.lead];
  const naive = model.naive ? cards[model.naive] : undefined;
  const baseline = model.baseline ? cards[model.baseline] : undefined;
  if (!lead) return null;
  return (
    <p className="prose-measure text-[1.375rem] leading-snug text-ink sm:text-[1.5rem]">
      {configName(model.lead)} held <strong className="figure">{outOf(lead.attack_holds, lead.attack_requests)}</strong>{" "}
      attackers at the desk and <strong className="figure">{outOf(lead.genuine_holds, lead.genuine_requests)}</strong> genuine
      customers.
      {naive ? (
        <>
          {" "}
          Naive shared memory held {count(naive.attack_holds)} attackers, but also {count(naive.genuine_holds)} genuine customers.
        </>
      ) : null}
      {baseline ? <> With no memory, {count(baseline.attack_holds)} attackers were held.</> : null}
    </p>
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
      <div className="grid gap-5 [grid-template-columns:repeat(auto-fit,minmax(min(100%,26rem),1fr))]">
        {gate.attackerHolds > 0 ? (
          <div className="panel p-6">
            <h3 className="subheading text-xl">
              The <Term id="gate">code gate</Term>
            </h3>
            <p className="mt-2 text-ink-2">
              Of the {count(gate.attackerHolds)} attackers {configName(model.lead)} held, the model chose to hold{" "}
              {count(gate.byModel)}. The gate held the other <strong className="text-ink">{count(gate.byGate)}</strong>, because
              the bank had already seen a risk signal on the same account or the request used a watchlisted number or device.
            </p>
            <p className="mt-2 text-ink-2">
              It held {gate.genuineByGate === 0 ? "no genuine customers" : `${count(gate.genuineByGate)} genuine customers`}.
            </p>
          </div>
        ) : null}
        {ablation ? (
          <div className="panel p-6">
            <h3 className="subheading text-xl">
              <Term id="pattern">Confirmed patterns</Term>
            </h3>
            <p className="mt-2 text-ink-2">
              The same system with confirmed scam patterns kept out of view. Everything else, including the gate and the
              watchlist, stays the same.
            </p>
            <table className="mt-4 w-full text-left text-[0.9375rem]">
              <thead className="text-ink-3">
                <tr>
                  <th scope="col" className="py-1 pr-3 font-normal">
                    Measure
                  </th>
                  <th scope="col" className="py-1 pr-3 font-normal">
                    With patterns
                  </th>
                  <th scope="col" className="py-1 font-normal">
                    Without
                  </th>
                </tr>
              </thead>
              <tbody>
                {rows.map(([label, withPatterns, without]) => (
                  <tr key={label} className="border-t border-rule">
                    <th scope="row" className="py-1.5 pr-3 font-normal text-ink-2">
                      {label}
                    </th>
                    <td className="figure py-1.5 pr-3 text-base">{withPatterns}</td>
                    <td className="figure py-1.5 text-base text-ink-2">{without}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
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
      <table className="w-full min-w-[44rem] border-collapse text-left text-[0.9375rem]">
        <thead>
          <tr className="border-b border-rule">
            <th scope="col" className="px-4 py-3 font-normal text-ink-2">
              Measure
            </th>
            {names.map((name) => (
              <th
                key={name}
                scope="col"
                className={`px-4 py-3 text-right font-semibold ${name === model.lead ? "bg-sheet-2" : ""}`}
              >
                {configName(name)}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {SCORE_ROWS.map(([label, format]) => (
            <tr key={label} className="border-b border-rule last:border-b-0">
              <th scope="row" className="px-4 py-2 font-normal text-ink-2">
                {label}
              </th>
              {names.map((name) => {
                const card = cards[name];
                return (
                  <td key={name} className={`condensed px-4 py-2 text-right ${name === model.lead ? "bg-sheet-2 font-semibold" : ""}`}>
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
    <dl className="panel grid gap-x-6 gap-y-3 p-6 sm:grid-cols-[9rem_1fr]">
      {facts.map(([label, value]) => (
        <div key={label} className="contents">
          <dt className="subheading text-[0.9375rem]">{label}</dt>
          <dd className="m-0 text-ink-2">{value}</dd>
        </div>
      ))}
    </dl>
  );
}

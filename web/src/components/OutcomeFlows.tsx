import { useMemo, useSyncExternalStore } from "react";

import { EChart } from "@/charts/EChart";
import { leaves, sankeyOption, type FlowNode } from "@/charts/options";
import { useChartTokens } from "@/charts/tokens";
import { Glyph, OUTCOME_GLYPH, Segmented } from "@/components/marks";
import { Term } from "@/components/Term";
import { Card } from "@/components/ui";
import { configName } from "@/content/labels";
import { attackFlow, genuineFlow, scorecards, type AttackFlow, type GenuineFlow, type Model } from "@/data/model";
import { count, oneDecimal, percent, rupees } from "@/lib/format";
import type { Theme } from "@/lib/theme";

const NARROW_QUERY = "(max-width: 640px)";

function subscribeNarrow(onChange: () => void): () => void {
  const media = window.matchMedia(NARROW_QUERY);
  media.addEventListener("change", onChange);
  return () => {
    media.removeEventListener("change", onChange);
  };
}

export function attackTree(flow: AttackFlow): FlowNode {
  return {
    id: "attackers",
    label: "Attackers",
    value: flow.total,
    tone: "neutral",
    children: [
      { id: "held", label: "Held at the desk", value: flow.held, tone: "good" },
      {
        id: "stepped",
        label: "Sent to a step-up check",
        value: flow.steppedUp,
        tone: "neutral",
        children: [
          { id: "failed", label: "Failed the check", value: flow.failed, tone: "warning" },
          {
            id: "taken",
            label: "Account taken over",
            value: flow.takenOver,
            tone: "neutral",
            children: [
              { id: "later", label: "Caught before cash-out", value: flow.stoppedLater, tone: "serious" },
              { id: "robbed", label: `Robbed, ${rupees(flow.lost)} lost`, value: flow.robbed, tone: "critical" },
            ],
          },
        ],
      },
    ],
  };
}

export function genuineTree(flow: GenuineFlow): FlowNode {
  return {
    id: "genuine",
    label: "Genuine customers",
    value: flow.total,
    tone: "neutral",
    children: [
      { id: "held", label: "Held: a false alarm", value: flow.held, tone: "serious" },
      {
        id: "stepped",
        label: "Sent to a step-up check",
        value: flow.steppedUp,
        tone: "neutral",
        children: [
          { id: "served", label: "Number changed", value: flow.served, tone: "good" },
          { id: "blocked", label: "Failed the check: bad luck", value: flow.blocked, tone: "warning" },
        ],
      },
    ],
  };
}

export function OutcomeFlows({
  model,
  scope,
  config,
  onConfig,
  theme,
}: {
  model: Model;
  scope: string;
  config: string;
  onConfig: (config: string) => void;
  theme: Theme;
}) {
  const tokens = useChartTokens(theme);
  const narrow = useSyncExternalStore(subscribeNarrow, () => window.matchMedia(NARROW_QUERY).matches);
  const attacks = useMemo(() => attackTree(attackFlow(model, config, scope)), [model, config, scope]);
  const genuine = useMemo(() => genuineTree(genuineFlow(model, config, scope)), [model, config, scope]);
  const attackChart = useMemo(() => sankeyOption(tokens, attacks, narrow), [tokens, attacks, narrow]);
  const genuineChart = useMemo(() => sankeyOption(tokens, genuine, narrow), [tokens, genuine, narrow]);
  const expected = scorecards(model, scope)[config]?.expected_takeovers ?? 0;

  return (
    <div className="flex flex-col gap-5">
      <Segmented
        label="Configuration"
        options={model.configs.map((name) => ({ value: name, label: configName(name) }))}
        value={config}
        onChange={onConfig}
      />
      <Card
        title="Where every attacker ended up"
        description="Each band is a group of requests to change a registered number; its width is how many."
        action={
          <span className="rounded-full border border-rule bg-sheet-2 px-3 py-1 text-sm text-ink-2">
            <Term id="expected-takeovers">Expected takeovers</Term> <span className="figure ml-1 text-ink">{oneDecimal(expected)}</span>
          </span>
        }
      >
        <EChart option={attackChart} height={narrow ? 300 : 360} label={`${configName(config)}: where every attacker ended up`} />
        <Endings root={attacks} />
      </Card>
      <Card title="Where every genuine customer ended up" description="The same view for customers who really wanted to change their number.">
        <EChart option={genuineChart} height={narrow ? 240 : 280} label={`${configName(config)}: where every genuine customer ended up`} />
        <Endings root={genuine} />
      </Card>
    </div>
  );
}

function Endings({ root }: { root: FlowNode }) {
  const endings = leaves(root);
  return (
    <ul className="mt-5 grid gap-2 border-t border-rule pt-5 sm:grid-cols-2 xl:grid-cols-4">
      {endings.map((node) => (
        <li key={node.id} className="flex items-center gap-2.5 rounded-xl bg-sheet-2/70 px-3 py-2.5 text-sm">
          <Glyph tone={node.tone} glyph={OUTCOME_GLYPH[node.tone]} size="sm" />
          <span className="figure w-8 shrink-0 text-right text-[0.9375rem] text-ink">{count(node.value)}</span>
          <span className="min-w-0 text-ink-2">
            {node.label} <span className="text-ink-3">({percent(node.value, root.value)})</span>
          </span>
        </li>
      ))}
    </ul>
  );
}

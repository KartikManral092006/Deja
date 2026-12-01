import { FlowChart, type FlowNode } from "@/components/FlowChart";
import { Segmented } from "@/components/marks";
import { Term } from "@/components/Term";
import { configName } from "@/content/labels";
import { attackFlow, genuineFlow, scorecards, type AttackFlow, type GenuineFlow, type Model } from "@/data/model";
import { oneDecimal, rupees } from "@/lib/format";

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
            label: "Passed: account taken over",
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
          { id: "served", label: "Passed: number changed", value: flow.served, tone: "good" },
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
}: {
  model: Model;
  scope: string;
  config: string;
  onConfig: (config: string) => void;
}) {
  const attacks = attackFlow(model, config, scope);
  const genuine = genuineFlow(model, config, scope);
  const expected = scorecards(model, scope)[config]?.expected_takeovers ?? 0;
  return (
    <div className="flex flex-col gap-6">
      <Segmented
        label="Configuration"
        options={model.configs.map((name) => ({ value: name, label: configName(name) }))}
        value={config}
        onChange={onConfig}
      />
      <section className="panel p-5 sm:p-7" aria-labelledby="flow-attackers">
        <div className="mb-5 flex flex-wrap items-baseline justify-between gap-2">
          <h3 id="flow-attackers" className="subheading text-xl">
            Where every attacker ended up
          </h3>
          <p className="text-sm text-ink-2">
            <Term id="expected-takeovers">Expected takeovers</Term>: <span className="figure text-ink">{oneDecimal(expected)}</span>
          </p>
        </div>
        <FlowChart root={attackTree(attacks)} caption={`${configName(config)}: where every attacker ended up`} />
      </section>
      <section className="panel p-5 sm:p-7" aria-labelledby="flow-genuine">
        <h3 id="flow-genuine" className="subheading mb-5 text-xl">
          Where every genuine customer ended up
        </h3>
        <FlowChart
          root={genuineTree(genuine)}
          caption={`${configName(config)}: where every genuine customer ended up`}
          height={240}
        />
      </section>
    </div>
  );
}

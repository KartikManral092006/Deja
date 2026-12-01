import { useRef, useState } from "react";

import { OutcomeFlows } from "@/components/OutcomeFlows";
import { configName } from "@/content/labels";
import { scorecards, type Model } from "@/data/model";
import { count, oneDecimal } from "@/lib/format";
import { gsap, MOTION_OK, useGSAP } from "@/lib/motion";
import { ALL_SEEDS } from "@/lib/route";
import type { Theme } from "@/lib/theme";
import { Chapter } from "@/story/Chapter";

export function Outcomes({ model, theme }: { model: Model; theme: Theme }) {
  const [config, setConfig] = useState(model.lead);
  const cards = scorecards(model, ALL_SEEDS);
  const lead = cards[model.lead];
  const naive = model.naive ? cards[model.naive] : undefined;
  const baseline = model.baseline ? cards[model.baseline] : undefined;
  return (
    <Chapter
      number={4}
      kicker="The results"
      id="the-results"
      title="What happened to every request"
      intro="Every configuration saw the same customers, attacks and step-up results. Switch configurations to watch the same requests flow differently."
    >
      {lead ? (
        <div className="mb-10 grid gap-5 md:grid-cols-3">
          <Statement
            value={lead.attack_holds}
            suffix={` / ${count(lead.attack_requests)}`}
            line={`attackers stopped at the desk by ${configName(model.lead)}${baseline ? `, against ${count(baseline.attack_holds)} with no memory` : ""}.`}
            emphasis
          />
          <Statement
            value={lead.genuine_holds}
            suffix={` / ${count(lead.genuine_requests)}`}
            line={`genuine customers held by mistake${naive ? `. Naive shared memory held ${count(naive.genuine_holds)}` : ""}.`}
          />
          <Statement
            value={lead.expected_takeovers}
            decimals
            line={`expected takeovers${baseline ? `, against ${oneDecimal(baseline.expected_takeovers)} with no memory` : ""}.`}
          />
        </div>
      ) : null}
      <OutcomeFlows model={model} scope={ALL_SEEDS} config={config} onConfig={setConfig} theme={theme} />
    </Chapter>
  );
}

function Statement({
  value,
  suffix = "",
  line,
  decimals = false,
  emphasis = false,
}: {
  value: number;
  suffix?: string;
  line: string;
  decimals?: boolean;
  emphasis?: boolean;
}) {
  const root = useRef<HTMLDivElement>(null);
  const figure = useRef<HTMLSpanElement>(null);
  const format = (number: number) => (decimals ? number.toFixed(1) : String(Math.round(number)));
  useGSAP(
    () => {
      const media = gsap.matchMedia();
      media.add(MOTION_OK, () => {
        const tally = { value: 0 };
        gsap.to(tally, {
          value,
          duration: 1.6,
          ease: "power3.out",
          scrollTrigger: { trigger: root.current, start: "top 85%", once: true },
          onUpdate: () => {
            if (figure.current) figure.current.textContent = format(tally.value);
          },
        });
      });
      return () => {
        media.revert();
      };
    },
    { scope: root, dependencies: [value] },
  );
  return (
    <div ref={root} className={`panel relative overflow-hidden p-6 ${emphasis ? "border-gold/40" : ""}`}>
      {emphasis ? <div aria-hidden="true" className="glow pointer-events-none absolute -inset-12 opacity-70" /> : null}
      <p className="relative flex items-baseline gap-1">
        <span ref={figure} aria-hidden="true" className={`figure text-[3.5rem] ${emphasis ? "gold-text" : "text-ink"}`}>
          {format(value)}
        </span>
        {suffix ? <span className="figure text-xl text-ink-3">{suffix}</span> : null}
      </p>
      <p className="relative mt-3 text-[0.9375rem] leading-snug text-ink-2">
        <span className="sr-only">
          {format(value)}
          {suffix}{" "}
        </span>
        {line}
      </p>
    </div>
  );
}

import { useRef, useState } from "react";

import { OutcomeFlows } from "@/components/OutcomeFlows";
import { configName } from "@/content/labels";
import { scorecards, type Model } from "@/data/model";
import { count } from "@/lib/format";
import { gsap, MOTION_OK, useGSAP } from "@/lib/motion";
import { ALL_SEEDS } from "@/lib/route";
import { Chapter } from "@/story/Chapter";

export function Outcomes({ model }: { model: Model }) {
  const [config, setConfig] = useState(model.lead);
  const lead = scorecards(model, ALL_SEEDS)[model.lead];
  const naive = model.naive ? scorecards(model, ALL_SEEDS)[model.naive] : undefined;
  return (
    <Chapter
      number={4}
      id="chapter-outcomes"
      title="What happened to every request"
      intro="Each band below is a group of number-change requests, and its width is how many. Switch configurations to watch the same requests flow differently."
    >
      {lead ? (
        <div className="mb-16 grid gap-10 lg:grid-cols-2">
          <Statement
            value={lead.attack_holds}
            total={lead.attack_requests}
            tone="text-ink"
            line={`attackers stopped at the desk by ${configName(model.lead)}.`}
          />
          <Statement
            value={lead.genuine_holds}
            total={lead.genuine_requests}
            tone="text-ink"
            line={
              naive
                ? `genuine customers held by mistake. Naive shared memory held ${count(naive.genuine_holds)}.`
                : "genuine customers held by mistake."
            }
          />
        </div>
      ) : null}
      <OutcomeFlows model={model} scope={ALL_SEEDS} config={config} onConfig={setConfig} />
    </Chapter>
  );
}

function Statement({ value, total, line, tone }: { value: number; total: number; line: string; tone: string }) {
  const root = useRef<HTMLDivElement>(null);
  const figure = useRef<HTMLSpanElement>(null);
  useGSAP(
    () => {
      const media = gsap.matchMedia();
      media.add(MOTION_OK, () => {
        const tally = { value: 0 };
        gsap.to(tally, {
          value,
          ease: "power2.out",
          scrollTrigger: { trigger: root.current, start: "top 85%", end: "top 35%", scrub: 0.6 },
          onUpdate: () => {
            if (figure.current) figure.current.textContent = String(Math.round(tally.value));
          },
        });
        gsap.from("[data-statement-line]", {
          y: 30,
          opacity: 0,
          duration: 1,
          ease: "power3.out",
          scrollTrigger: { trigger: root.current, start: "top 75%", once: true },
        });
        return () => {
          if (figure.current) figure.current.textContent = String(value);
        };
      });
      return () => {
        media.revert();
      };
    },
    { scope: root, dependencies: [value] },
  );
  return (
    <div ref={root} className="border-t border-rule pt-6">
      <p className={`massive text-[clamp(5rem,14vw,13rem)] ${tone}`}>
        <span ref={figure}>{value}</span>
        <span className="outline-type text-[0.42em] align-top text-ink-3"> / {total}</span>
      </p>
      <p data-statement-line className="prose-measure mt-3 text-[1.25rem] leading-snug text-ink-2">
        <span className="sr-only">
          {value} of {total}{" "}
        </span>
        {line}
      </p>
    </div>
  );
}

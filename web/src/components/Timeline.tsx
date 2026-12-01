import { useRef } from "react";

import type { StepView } from "@/data/console";
import { STAGE_NAMES } from "@/content/labels";
import { gap, rupees, when } from "@/lib/format";
import { gsap, prefersReducedMotion, useGSAP } from "@/lib/motion";

export function Timeline({
  steps,
  tickets,
  highlight,
  onOpenTicket,
}: {
  steps: readonly StepView[];
  tickets: ReadonlySet<string>;
  highlight?: string;
  onOpenTicket?: (ticketId: string) => void;
}) {
  const root = useRef<HTMLOListElement>(null);
  useGSAP(
    () => {
      if (prefersReducedMotion()) return;
      const timeline = gsap.timeline({ defaults: { ease: "power2.out" } });
      timeline.from("[data-spine]", { scaleY: 0, transformOrigin: "top", duration: 0.9 });
      timeline.from("[data-step]", { opacity: 0, x: -10, duration: 0.35, stagger: 0.08 }, 0.1);
    },
    { scope: root },
  );
  return (
    <ol ref={root} className="relative ml-2 flex flex-col gap-4 pl-7">
      <span data-spine aria-hidden="true" className="absolute top-2 bottom-2 left-[0.3125rem] w-0.5 rounded bg-rule" />
      {steps.map((step, index) => {
        const previous = index > 0 ? steps[index - 1] : undefined;
        const isRequest = step.ref === highlight;
        return (
          <li key={`${step.ref}-${step.stage}`} data-step className="relative">
            <span
              aria-hidden="true"
              className={`absolute top-1.5 -left-7 h-3 w-3 rounded-full border-2 ${
                step.stage === "cash_out"
                  ? "border-critical bg-critical"
                  : isRequest
                    ? "border-accent bg-accent"
                    : "border-ink-3 bg-paper"
              }`}
            />
            <p className="text-[0.8125rem] text-ink-3">
              {when(step.at)}
              {previous ? <span className="ml-2">{gap(previous.at, step.at)}</span> : null}
            </p>
            <p className={`text-[0.9375rem] ${isRequest ? "font-semibold text-ink" : "text-ink"}`}>
              {STAGE_NAMES[step.stage] ?? step.stage}
              {step.amount_inr ? <span className="figure ml-2">{rupees(step.amount_inr)}</span> : null}
            </p>
            {tickets.has(step.ref) && onOpenTicket ? (
              <button
                type="button"
                onClick={() => {
                  onOpenTicket(step.ref);
                }}
                className="text-sm text-accent underline-offset-4 hover:underline"
              >
                Open ticket {step.ref}
              </button>
            ) : (
              <p className="condensed text-[0.8125rem] text-ink-3">{step.ref}</p>
            )}
          </li>
        );
      })}
    </ol>
  );
}

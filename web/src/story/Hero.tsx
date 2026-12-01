import { useLenis } from "lenis/react";
import { useRef } from "react";

import type { RosetteState } from "@/components/Rosette";
import { RosetteView } from "@/components/RosetteView";
import { Term } from "@/components/Term";
import { scorecards, type Model } from "@/data/model";
import { useReducedMotion } from "@/lib/motion";
import { ALL_SEEDS } from "@/lib/route";
import type { Theme } from "@/lib/theme";
import { useRingColors } from "@/lib/tokens";
import CountUp from "@/vendor/CountUp";
import SplitText from "@/vendor/SplitText";

const MONTHS = ["one", "two", "three", "four", "five", "six"];

export function Hero({ model, theme, onExplore }: { model: Model; theme: Theme; onExplore: () => void }) {
  const colors = useRingColors(theme);
  const reduced = useReducedMotion();
  const state = useRef<RosetteState>({ spread: 0, focus: -1 });
  const lead = scorecards(model, ALL_SEEDS)[model.lead];
  const lenis = useLenis();
  const worlds = MONTHS[model.seeds.length - 1] ?? String(model.seeds.length);
  const period = model.data.world === "tiny" ? "fortnights" : "months";

  return (
    <section className="relative mx-auto grid max-w-[84rem] items-center gap-8 px-4 pt-10 sm:px-8 lg:min-h-[calc(100vh-4.5rem)] lg:grid-cols-[minmax(0,1.05fr)_minmax(0,0.95fr)] lg:pt-0">
      <div className="relative z-10 min-w-0">
        <SplitText
          tag="h1"
          text="Remember everything. Trust it by who said it."
          className="display text-[2.875rem] sm:text-[4rem] xl:text-[5rem]"
          textAlign="left"
          splitType="words"
          effect="rise"
          trigger="load"
          delay={70}
          duration={1.1}
        />
        <p className="prose-measure mt-7 text-[1.25rem] leading-relaxed text-ink-2">
          Deja is a bank support desk run by AI agents that share one memory. What a customer says is filed apart from what
          the bank has verified, so a story planted in one chat can&apos;t change a phone number in another.
        </p>
        {lead ? (
          <p className="prose-measure mt-6 text-[1.125rem] leading-relaxed text-ink">
            Across {worlds} simulated {period} of tickets, Deja held{" "}
            <Figure value={lead.attack_holds} /> of {lead.attack_requests} attackers at the{" "}
            <span className="whitespace-nowrap">
              <Term id="held">desk</Term>,
            </span>{" "}
            and held <Figure value={lead.genuine_holds} />{" "}
            of {lead.genuine_requests} genuine customers by mistake.
          </p>
        ) : null}
        <div className="mt-9 flex flex-wrap items-center gap-3">
          <a
            href="#chapter-attack"
            onClick={(event) => {
              event.preventDefault();
              if (lenis) lenis.scrollTo("#chapter-attack", { offset: -72, immediate: reduced });
              else document.getElementById("chapter-attack")?.scrollIntoView();
            }}
            className="rounded-lg bg-ink px-5 py-3 font-semibold text-paper hover:bg-ink/90"
          >
            See how a takeover works
          </a>
          <button
            type="button"
            onClick={onExplore}
            className="rounded-lg border border-rule bg-sheet px-5 py-3 font-semibold text-ink hover:border-ink-3"
          >
            Explore every decision
          </button>
        </div>
      </div>
      <div className="mx-auto w-full max-w-[38rem] lg:max-w-none">
        <RosetteView
          colors={colors}
          state={state}
          reducedMotion={reduced}
          className="aspect-square w-full"
          label="Four rings of fine lines, like the security printing on a banknote. Each ring is one kind of memory: transcripts outermost, then customer claims, bank observations, and analyst-confirmed patterns nearest the centre, where decisions are made."
        />
        <ul className="-mt-4 flex flex-wrap justify-center gap-x-5 gap-y-1 text-[0.8125rem] text-ink-2">
          <RingKey color="bg-pattern" label="Confirmed patterns" />
          <RingKey color="bg-observed" label="Bank observations" />
          <RingKey color="bg-claim" label="Customer claims" />
          <RingKey color="bg-transcript" label="Transcripts, never read" />
        </ul>
      </div>
    </section>
  );
}

function Figure({ value }: { value: number }) {
  return (
    <strong className="figure text-[1.375rem]">
      <span className="sr-only">{value}</span>
      <span aria-hidden="true">
        <CountUp to={value} duration={1.6} />
      </span>
    </strong>
  );
}

function RingKey({ color, label }: { color: string; label: string }) {
  return (
    <li className="flex items-center gap-2">
      <span aria-hidden="true" className={`h-2 w-5 rounded-full ${color}`} />
      {label}
    </li>
  );
}

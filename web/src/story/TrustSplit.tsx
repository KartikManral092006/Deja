import { useRef, useState } from "react";

import type { RosetteState } from "@/components/Rosette";
import { RosetteView } from "@/components/RosetteView";
import { Term } from "@/components/Term";
import type { GlossaryId } from "@/content/glossary";
import { conversationsStored, gateShare, packSummaries, type Model } from "@/data/model";
import { count, times } from "@/lib/format";
import { gsap, ScrollTrigger, useGSAP, useReducedMotion } from "@/lib/motion";
import { ALL_SEEDS } from "@/lib/route";
import type { Theme } from "@/lib/theme";
import { useRingColors } from "@/lib/tokens";
import { Chapter } from "@/story/Chapter";

type Ring = { pack: string; name: string; term: GlossaryId; swatch: string; body: string };

const RINGS: readonly Ring[] = [
  {
    pack: "transcripts",
    name: "Transcripts",
    term: "transcript",
    swatch: "bg-transcript",
    body: "Every conversation is kept for audit in its own datapack. No agent ever reads it back, so a planted story has nowhere to come from.",
  },
  {
    pack: "intake",
    name: "Customer claims",
    term: "claim",
    swatch: "bg-claim",
    body: "What a customer said, labelled with their account. An agent sees claims only for the same account, and a claim can never approve a risky action on its own.",
  },
  {
    pack: "desk",
    name: "Bank observations",
    term: "observation",
    swatch: "bg-observed",
    body: "What the bank's own systems recorded: failed logins, new devices, how past issues were fixed. Read only for the same account.",
  },
  {
    pack: "patterns",
    name: "Confirmed patterns",
    term: "pattern",
    swatch: "bg-pattern",
    body: "Scams an analyst confirmed. An agent sees one only when it shares a phone number, device, IP range or payee with the request, and the shared detail is spelled out.",
  },
];

const PIN_DISTANCE = 1700;

export function TrustSplit({ model, theme }: { model: Model; theme: Theme }) {
  const colors = useRingColors(theme);
  const reduced = useReducedMotion();
  const section = useRef<HTMLDivElement>(null);
  const state = useRef<RosetteState>({ spread: 0.85, focus: -1 });
  const [active, setActive] = useState(-1);
  const packs = new Map(packSummaries(model, model.lead, ALL_SEEDS).map((summary) => [summary.pack, summary]));
  const conversations = conversationsStored(model, model.lead, ALL_SEEDS);
  const gate = gateShare(model, model.lead, ALL_SEEDS);

  useGSAP(
    () => {
      const media = gsap.matchMedia();
      media.add("(min-width: 1024px) and (prefers-reduced-motion: no-preference)", () => {
        state.current = { spread: 0, focus: -1 };
        ScrollTrigger.create({
          trigger: section.current,
          start: "center center+=36",
          end: `+=${PIN_DISTANCE}`,
          pin: true,
          scrub: true,
          onUpdate: (self) => {
            const spread = Math.min(1, self.progress / 0.2);
            const stepping = Math.max(0, (self.progress - 0.2) / 0.8);
            const index = self.progress < 0.2 ? -1 : Math.min(RINGS.length, Math.floor(stepping * (RINGS.length + 1)));
            state.current = { spread, focus: index >= RINGS.length ? -1 : index };
            setActive((current) => (current === index ? current : index));
          },
        });
        return () => {
          state.current = { spread: 0.85, focus: -1 };
        };
      });
      return () => {
        media.revert();
      };
    },
    { scope: section },
  );

  const stat = (ring: Ring) => {
    const summary = packs.get(ring.pack);
    if (ring.pack === "transcripts") return `${count(conversations)} conversations stored, read back ${times(summary?.recalled ?? 0)}`;
    if (!summary) return "";
    return `${count(summary.stored)} stored, recalled ${times(summary.recalled)}`;
  };

  return (
    <Chapter
      number={3}
      id="chapter-trust"
      title="Deja files memory by who said it"
      intro={
        <>
          Deja&apos;s shared memory is split into four Meko <Term id="datapack">datapacks</Term> by trust. Think of the rings as
          the fine print on a banknote: the closer to the centre, the more the bank can rely on it.
        </>
      }
    >
      <div ref={section} className="grid items-center gap-10 lg:grid-cols-[minmax(0,1fr)_minmax(0,1fr)]">
        <ol className="flex flex-col gap-2">
          {RINGS.map((ring, index) => (
            <li
              key={ring.pack}
              className={`rounded-xl border px-4 py-3 transition-all duration-500 ${
                active === index
                  ? "border-ink-3 bg-sheet shadow-[var(--shadow)]"
                  : active === -1 || active >= RINGS.length
                    ? "border-rule bg-sheet/70"
                    : "border-transparent opacity-45"
              }`}
            >
              <h3 className="subheading flex items-center gap-2.5 text-[1.0625rem]">
                <span aria-hidden="true" className={`h-2.5 w-6 rounded-full ${ring.swatch}`} />
                <Term id={ring.term}>{ring.name}</Term>
              </h3>
              <p className="mt-1 text-[0.875rem] leading-snug text-ink-2">{ring.body}</p>
              <p className="figure mt-1.5 text-[0.875rem] font-medium text-ink">{stat(ring)}</p>
            </li>
          ))}
          <li
            className={`rounded-xl border-2 px-4 py-3 transition-all duration-500 ${
              active >= RINGS.length ? "border-accent bg-sheet shadow-[var(--shadow)]" : "border-dashed border-rule"
            }`}
          >
            <h3 className="subheading text-lg">
              And a <Term id="gate">code gate</Term>
            </h3>
            <p className="mt-1 text-[0.875rem] leading-snug text-ink-2">
              Before any number change, ordinary code checks the bank&apos;s observations and the{" "}
              <Term id="watchlist">watchlist</Term>. A risk signal on the same account forces a hold, whatever the model said.
            </p>
            {gate.attackerHolds > 0 ? (
              <p className="figure mt-1.5 text-[0.875rem] font-medium text-ink">
                Added {count(gate.byGate)} of {count(gate.attackerHolds)} attacker holds; held{" "}
                {gate.genuineByGate === 0 ? "no genuine customers" : `${count(gate.genuineByGate)} genuine customers`}
              </p>
            ) : null}
          </li>
        </ol>
        <div className="relative order-first mx-auto aspect-square w-full max-w-[34rem] lg:order-none">
          <RosetteView
            colors={colors}
            state={state}
            reducedMotion={reduced}
            className="h-full w-full"
            label="The four memory rings pulled apart in depth: confirmed patterns nearest, then bank observations and customer claims, with transcripts pushed far back and dimmed."
          />
        </div>
      </div>
    </Chapter>
  );
}

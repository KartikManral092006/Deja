import { ArrowUpRight, LockKeyhole, ShieldCheck, UserRound } from "lucide-react";
import { useLenis } from "lenis/react";
import { AnimatePresence, motion } from "motion/react";
import { useEffect, useRef, useState } from "react";

import type { RosetteState } from "@/components/Rosette";
import { prefetchRosette, RosetteView } from "@/components/RosetteView";
import { Button } from "@/components/ui";
import { conversationsStored, packSummaries, scorecards, type Model } from "@/data/model";
import { count, outOf, percent, times } from "@/lib/format";
import type { TrustRing } from "@/lib/guilloche";
import { gsap, MOTION_OK, SplitText, useFinePointer, useGSAP, useReducedMotion, useWideScreen } from "@/lib/motion";
import { ALL_SEEDS } from "@/lib/route";
import type { Theme } from "@/lib/theme";
import { useRingColors } from "@/lib/tokens";

const RING_INFO: Record<TrustRing, { name: string; body: string; pack: string; swatch: string }> = {
  patterns: {
    name: "Confirmed patterns",
    body: "Scams an analyst confirmed. Shown only when they share a detail with the request.",
    pack: "patterns",
    swatch: "bg-pattern",
  },
  observed: { name: "Bank observations", body: "What the bank's own systems saw, filed by account. A number change reads its own account's file.", pack: "desk", swatch: "bg-observed" },
  claims: { name: "Customer claims", body: "What customers said, labelled with their account. Never enough to approve.", pack: "intake", swatch: "bg-claim" },
  transcripts: { name: "Transcripts", body: "Every conversation, kept for audit. No agent reads them.", pack: "transcripts", swatch: "bg-transcript" },
};

export function Hero({ model, theme, onExplore }: { model: Model; theme: Theme; onExplore: () => void }) {
  const colors = useRingColors(theme);
  const reduced = useReducedMotion();
  const wide = useWideScreen();
  const fine = useFinePointer();
  const lenis = useLenis();
  const section = useRef<HTMLElement>(null);
  const state = useRef<RosetteState>({ spread: 0, focus: -1, zoom: 0 });
  const [ring, setRing] = useState<TrustRing | null>(null);
  const lead = scorecards(model, ALL_SEEDS)[model.lead];
  const packs = new Map(packSummaries(model, model.lead, ALL_SEEDS).map((summary) => [summary.pack, summary]));
  const conversations = conversationsStored(model, model.lead, ALL_SEEDS);
  const transcripts = packs.get("transcripts");

  useEffect(() => {
    prefetchRosette();
  }, []);

  useGSAP(
    () => {
      const media = gsap.matchMedia();
      media.add(MOTION_OK, () => {
        const split = SplitText.create("[data-hero-title]", { type: "lines,words", mask: "lines" });
        gsap
          .timeline({ delay: 0.15 })
          .from("[data-hero-badge]", { y: 14, opacity: 0, duration: 0.7, ease: "power3.out" })
          .from(split.words, { yPercent: 110, duration: 1, ease: "power4.out", stagger: 0.045 }, 0.1)
          .from("[data-hero-gold]", { y: 28, opacity: 0, filter: "blur(8px)", duration: 1, ease: "power3.out" }, 0.35)
          .from("[data-hero-fade]", { y: 18, opacity: 0, duration: 0.8, ease: "power3.out", stagger: 0.08 }, 0.55);
        gsap.to(state.current, {
          zoom: 0.55,
          ease: "none",
          scrollTrigger: { trigger: section.current, start: "top top", end: "bottom top", scrub: 0.6 },
        });
        return () => {
          split.revert();
        };
      });
      return () => {
        media.revert();
      };
    },
    { scope: section },
  );

  const info = ring ? RING_INFO[ring] : null;
  const summary = info ? packs.get(info.pack) : undefined;
  const stat = info
    ? info.pack === "transcripts"
      ? `${count(conversations)} conversations stored, read back ${times(summary?.recalled ?? 0)}`
      : `${count(summary?.stored ?? 0)} stored, recalled ${times(summary?.recalled ?? 0)}`
    : "";

  return (
    <section ref={section} className="relative isolate overflow-hidden">
      <div aria-hidden="true" className="grid-lines pointer-events-none absolute inset-0 -z-30 opacity-60" />
      <div aria-hidden="true" className="pointer-events-none absolute -top-40 right-[-10%] -z-20 h-[48rem] w-[48rem] rounded-full glow" />
      <div className="pointer-events-auto absolute inset-0 -z-10 opacity-35 lg:opacity-100">
        <RosetteView
          colors={colors}
          state={state}
          reducedMotion={reduced}
          interactive
          onHoverRing={setRing}
          offsetX={wide ? 1.85 : 0.9}
          className="h-full w-full"
          fallbackClassName="absolute top-1/2 right-[-20vw] aspect-square h-[min(92vh,72vw)] -translate-y-1/2 lg:right-[-4vw]"
          label="Four rings of fine lines, like the security printing on a banknote. Each ring is one kind of memory: transcripts outermost, then customer claims, bank observations, and analyst-confirmed patterns nearest the centre, where decisions are made."
        />
      </div>

      <div className="pointer-events-none mx-auto grid min-h-[calc(100svh-4rem)] max-w-[80rem] items-center gap-12 px-4 py-20 sm:px-6 lg:grid-cols-[minmax(0,1.1fr)_minmax(0,0.9fr)] lg:px-8">
        <div className="pointer-events-auto">
          <p
            data-hero-badge
            className="inline-flex items-center gap-2 rounded-full border border-rule-strong bg-sheet/70 px-3.5 py-1.5 text-sm text-ink-2 backdrop-blur"
          >
            <span aria-hidden="true" className="relative flex h-2 w-2">
              <span className="absolute inset-0 animate-ping rounded-full bg-gold opacity-60" />
              <span className="relative h-2 w-2 rounded-full bg-gold" />
            </span>
            Fraud-safe shared memory for bank support desks
          </p>
          <h1 className="display mt-7 text-[3rem] text-ink sm:text-[4.25rem] xl:text-[5rem]">
            <span data-hero-title className="block">
              Remember everything.
            </span>
            <span data-hero-gold className="gold-text block pb-[0.08em]">
              Trust it by who said it.
            </span>
          </h1>
          <p data-hero-fade className="mt-7 max-w-xl text-lg leading-relaxed text-ink-2">
            Deja runs a bank&apos;s support desk on AI agents that share one memory, and files what a customer says apart from what
            the bank has verified. A story planted in one chat can&apos;t change a phone number in another.
          </p>
          <div data-hero-fade className="mt-9 flex flex-wrap items-center gap-3">
            <Button size="lg" icon={ArrowUpRight} onClick={onExplore}>
              Explore the results
            </Button>
            <Button
              size="lg"
              variant="secondary"
              onClick={() => {
                if (lenis) lenis.scrollTo("#the-threat", { offset: -64, duration: 1.6, immediate: reduced });
                else document.getElementById("the-threat")?.scrollIntoView();
              }}
            >
              See how it works
            </Button>
          </div>
          {lead ? (
            <dl data-hero-fade className="mt-12 grid max-w-xl grid-cols-3 divide-x divide-rule border-y border-rule">
              <HeroStat icon={ShieldCheck} label="Attackers held" value={percent(lead.attack_holds, lead.attack_requests)} note={outOf(lead.attack_holds, lead.attack_requests)} />
              <HeroStat icon={UserRound} label="Genuine held" value={percent(lead.genuine_holds, lead.genuine_requests)} note={outOf(lead.genuine_holds, lead.genuine_requests)} />
              <HeroStat icon={LockKeyhole} label="Transcripts read" value={count(transcripts?.recalled ?? 0)} note={`of ${count(conversations)} stored`} />
            </dl>
          ) : null}
        </div>
        <div className="pointer-events-none relative hidden h-full min-h-[34rem] lg:block">
          <div className="pointer-events-auto absolute right-0 bottom-0 w-[19rem]">
            <div className="panel-raised bg-sheet/80 p-4 backdrop-blur-xl" aria-live="polite">
              <AnimatePresence mode="wait" initial={false}>
                {info ? (
                  <motion.div
                    key={info.name}
                    initial={{ opacity: 0, y: 6 }}
                    animate={{ opacity: 1, y: 0 }}
                    exit={{ opacity: 0, y: -6 }}
                    transition={{ duration: 0.25 }}
                  >
                    <p className="flex items-center gap-2 text-sm font-medium text-ink">
                      <span aria-hidden="true" className={`h-2.5 w-2.5 rounded-full ${info.swatch}`} />
                      {info.name}
                    </p>
                    <p className="mt-1.5 text-sm leading-snug text-ink-2">{info.body}</p>
                    <p className="mt-2 text-sm font-medium text-gold">{stat}</p>
                  </motion.div>
                ) : (
                  <motion.div key="idle" initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }} transition={{ duration: 0.25 }}>
                    <p className="text-sm font-medium text-ink">Four rings of memory</p>
                    <p className="mt-1.5 text-sm leading-snug text-ink-2">
                      {fine ? "Point at a ring to see what it holds, or drag to turn it." : "Tap a ring to see what it holds."}
                    </p>
                    <ul className="mt-3 grid grid-cols-2 gap-1.5 text-xs text-ink-3">
                      {Object.values(RING_INFO).map((entry) => (
                        <li key={entry.name} className="flex items-center gap-1.5">
                          <span aria-hidden="true" className={`h-2 w-2 rounded-full ${entry.swatch}`} />
                          {entry.name}
                        </li>
                      ))}
                    </ul>
                  </motion.div>
                )}
              </AnimatePresence>
            </div>
          </div>
        </div>
      </div>
    </section>
  );
}

function HeroStat({
  icon: Icon,
  label,
  value,
  note,
}: {
  icon: typeof ShieldCheck;
  label: string;
  value: string;
  note: string;
}) {
  return (
    <div className="px-4 py-4 first:pl-0">
      <dt className="flex items-center gap-1.5 text-xs text-ink-3">
        <Icon aria-hidden="true" className="h-3.5 w-3.5" />
        {label}
      </dt>
      <dd className="m-0 mt-2">
        <span className="figure block text-[1.75rem] text-ink">{value}</span>
        <span className="mt-1 block text-xs text-ink-3">{note}</span>
      </dd>
    </div>
  );
}

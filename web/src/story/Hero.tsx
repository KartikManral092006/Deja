import { useLenis } from "lenis/react";
import { AnimatePresence, motion } from "motion/react";
import { useEffect, useRef, useState } from "react";

import { CinemaButton } from "@/components/cinema";
import type { RosetteState } from "@/components/Rosette";
import { prefetchRosette, RosetteView } from "@/components/RosetteView";
import { Term } from "@/components/Term";
import { useIntroDone } from "@/components/transitions";
import { conversationsStored, packSummaries, scorecards, type Model } from "@/data/model";
import { count, times } from "@/lib/format";
import type { TrustRing } from "@/lib/guilloche";
import {
  CINEMA_EASE,
  CINEMATIC,
  gsap,
  MOTION_OK,
  ScrollTrigger,
  SplitText,
  useFinePointer,
  useGSAP,
  useReducedMotion,
  useWideScreen,
} from "@/lib/motion";
import { ALL_SEEDS } from "@/lib/route";
import type { Theme } from "@/lib/theme";
import { useRingColors } from "@/lib/tokens";
import CountUp from "@/vendor/CountUp";
import Topography from "@/vendor/Topography";

const MONTHS = ["one", "two", "three", "four", "five", "six"];

const RING_INFO: Record<TrustRing, { name: string; body: string; pack: string }> = {
  patterns: { name: "Confirmed patterns", body: "Scams an analyst confirmed. Shown only when they share a detail with the request.", pack: "patterns" },
  observed: { name: "Bank observations", body: "What the bank's own systems saw. Read only for the same account.", pack: "desk" },
  claims: { name: "Customer claims", body: "What customers said, labelled with their account. Never enough to approve.", pack: "intake" },
  transcripts: { name: "Transcripts", body: "Every conversation, kept for audit. No agent reads them.", pack: "transcripts" },
};

const TOPOGRAPHY_COLOR: Record<Theme, string> = { dark: "#4a6596", light: "#4f6690" };

export function Hero({ model, theme, onExplore }: { model: Model; theme: Theme; onExplore: () => void }) {
  const colors = useRingColors(theme);
  const reduced = useReducedMotion();
  const wide = useWideScreen();
  const fine = useFinePointer();
  const ready = useIntroDone();
  const lenis = useLenis();
  const section = useRef<HTMLElement>(null);
  const state = useRef<RosetteState>({ spread: 0, focus: -1, zoom: 0 });
  const [ring, setRing] = useState<TrustRing | null>(null);
  const lead = scorecards(model, ALL_SEEDS)[model.lead];
  const worlds = MONTHS[model.seeds.length - 1] ?? String(model.seeds.length);
  const period = model.data.world === "tiny" ? "fortnights" : "months";
  const packs = new Map(packSummaries(model, model.lead, ALL_SEEDS).map((summary) => [summary.pack, summary]));
  const conversations = conversationsStored(model, model.lead, ALL_SEEDS);

  useEffect(() => {
    prefetchRosette();
  }, []);

  useGSAP(
    () => {
      if (!ready) return undefined;
      const media = gsap.matchMedia();
      media.add(MOTION_OK, () => {
        const split = SplitText.create("[data-hero-line]", { type: "chars", mask: "chars" });
        gsap.from(split.chars, { yPercent: 118, duration: 1.15, ease: "power4.out", stagger: 0.022 });
        gsap.from("[data-hero-fade]", { y: 28, opacity: 0, duration: 1, ease: "power3.out", stagger: 0.12, delay: 0.55 });
        return () => {
          split.revert();
        };
      });
      media.add(CINEMATIC, () => {
        gsap
          .timeline({
            scrollTrigger: { trigger: section.current, start: "top top", end: "+=85%", scrub: 0.7, pin: true, refreshPriority: 10 },
          })
          .to("[data-hero-line='odd']", { xPercent: -22, opacity: 0, filter: "blur(12px)", ease: "none" }, 0)
          .to("[data-hero-line='even']", { xPercent: 22, opacity: 0, filter: "blur(12px)", ease: "none" }, 0)
          .to("[data-hero-fade]", { y: -70, opacity: 0, ease: "none", stagger: 0.04 }, 0)
          .to(state.current, { zoom: 1, ease: "power2.in" }, 0)
          .to("[data-hero-topo]", { opacity: 0, yPercent: 12, ease: "none" }, 0.15)
          .to("[data-hero-veil]", { opacity: 0.55, ease: "power1.in" }, 0.8);
        ScrollTrigger.sort();
        ScrollTrigger.refresh();
      });
      return () => {
        media.revert();
      };
    },
    { scope: section, dependencies: [ready] },
  );

  const info = ring ? RING_INFO[ring] : null;
  const summary = info ? packs.get(info.pack) : undefined;
  const stat = info
    ? info.pack === "transcripts"
      ? `${count(conversations)} conversations stored, read back ${times(summary?.recalled ?? 0)}`
      : `${count(summary?.stored ?? 0)} stored, recalled ${times(summary?.recalled ?? 0)}`
    : "";

  return (
    <section ref={section} className="relative isolate flex h-[calc(100svh-4rem)] min-h-[42rem] flex-col overflow-hidden">
      <div data-hero-topo aria-hidden="true" className="absolute inset-0 -z-20">
        {ready ? (
          <Topography
            color={TOPOGRAPHY_COLOR[theme]}
            lightMode={theme === "light"}
            lineCount={26}
            lineWidth={1}
            elevation={0.85}
            tilt={60}
            speed={0.16}
            morph={0.15}
            glow={0.35}
            fog={0.55}
            foreground={0.25}
            opacity={theme === "dark" ? 0.7 : 0.8}
            hoverEffect="lift"
            clickEffect="pulse"
            mouseStrength={0.5}
            parallax={0.4}
            dpr={1.5}
            className="h-full w-full"
          />
        ) : null}
        <div
          className={`absolute inset-0 bg-[radial-gradient(ellipse_at_30%_40%,transparent_0%,var(--paper)_80%)] ${theme === "dark" ? "opacity-70" : "opacity-45"}`}
        />
      </div>

      <div data-hero-stage className="pointer-events-auto absolute inset-0 -z-10 opacity-60 sm:opacity-100">
        {ready ? (
          <RosetteView
            colors={colors}
            state={state}
            reducedMotion={reduced}
            interactive
            onHoverRing={setRing}
            offsetX={wide ? 1.75 : 0.9}
            className="h-full w-full"
            fallbackClassName="absolute top-1/2 right-[-22vw] aspect-square h-[min(96vh,74vw)] -translate-y-1/2 sm:right-[-10vw] lg:right-[-4vw]"
            label="Four rings of fine lines, like the security printing on a banknote. Each ring is one kind of memory: transcripts outermost, then customer claims, bank observations, and analyst-confirmed patterns nearest the centre, where decisions are made. Drag to turn it; point at a ring to read what it holds."
          />
        ) : null}
      </div>

      <div className="pointer-events-none mx-auto flex w-full max-w-[90rem] flex-1 flex-col justify-between px-4 pt-[6vh] pb-8 sm:px-8 sm:pb-10">
        <h1 className="massive pointer-events-none text-[clamp(3rem,8.2vw,8.75rem)] text-ink">
          <span data-hero-line="odd" className="block">
            Remember
          </span>
          <span data-hero-line="even" className="block pl-[6vw]">
            everything.
          </span>
          <span data-hero-line="odd" className="outline-type block">
            Trust it by
          </span>
          <span data-hero-line="even" className="outline-type block pl-[6vw]">
            who said it.
          </span>
        </h1>

        <div className="mt-8 grid items-end gap-8 lg:grid-cols-[minmax(0,34rem)_1fr_minmax(0,19rem)]">
          <div className="pointer-events-auto">
            <p data-hero-fade className="text-[1.125rem] leading-relaxed text-ink-2 sm:text-[1.1875rem]">
              Deja is a bank support desk run by AI agents that share one memory. What a customer says is filed apart from what
              the bank has verified, so a story planted in one chat can&apos;t change a phone number in another.
            </p>
            {lead ? (
              <p data-hero-fade className="mt-4 text-[1.0625rem] leading-relaxed text-ink">
                Across {worlds} simulated {period}, Deja held <HeroFigure value={lead.attack_holds} ready={ready} /> of{" "}
                {lead.attack_requests} attackers at the{" "}
                <span className="whitespace-nowrap">
                  <Term id="held">desk</Term>,
                </span>{" "}
                and <HeroFigure value={lead.genuine_holds} ready={ready} /> of {lead.genuine_requests} genuine customers by mistake.
              </p>
            ) : null}
            <div data-hero-fade className="mt-7 flex flex-wrap items-center gap-3">
              <CinemaButton
                href="#chapter-attack"
                cursor="Begin"
                onClick={() => {
                  if (lenis) lenis.scrollTo("#chapter-attack", { offset: -40, duration: 2.2, immediate: reduced });
                  else document.getElementById("chapter-attack")?.scrollIntoView();
                }}
              >
                See how a takeover works
              </CinemaButton>
              <CinemaButton variant="ghost" onClick={onExplore} cursor="Open">
                Explore every decision
              </CinemaButton>
            </div>
          </div>
          <div data-hero-fade className="hidden justify-center lg:flex">
            <ScrollCue />
          </div>
          <div data-hero-fade className="panel pointer-events-auto min-h-[8.5rem] bg-sheet/70 p-4 backdrop-blur-md" aria-live="polite">
            <AnimatePresence mode="wait" initial={false}>
              {info ? (
                <motion.div
                  key={info.name}
                  initial={{ opacity: 0, y: 8, filter: "blur(4px)" }}
                  animate={{ opacity: 1, y: 0, filter: "blur(0px)" }}
                  exit={{ opacity: 0, y: -8, filter: "blur(4px)" }}
                  transition={{ duration: 0.3, ease: CINEMA_EASE }}
                >
                  <p className="subheading">{info.name}</p>
                  <p className="mt-1 text-sm leading-snug text-ink-2">{info.body}</p>
                  <p className="figure mt-2 text-sm text-ink">{stat}</p>
                </motion.div>
              ) : (
                <motion.div
                  key="idle"
                  initial={{ opacity: 0 }}
                  animate={{ opacity: 1 }}
                  exit={{ opacity: 0 }}
                  transition={{ duration: 0.3 }}
                >
                  <p className="subheading">Four rings of memory</p>
                  <p className="mt-1 text-sm leading-snug text-ink-2">
                    {fine ? "Point at a ring to see what it holds. Drag the rings to turn them." : "Tap a ring to see what it holds."}
                  </p>
                </motion.div>
              )}
            </AnimatePresence>
          </div>
        </div>
      </div>

      <div data-hero-veil aria-hidden="true" className="pointer-events-none absolute inset-0 z-20 bg-paper opacity-0" />
    </section>
  );
}

function HeroFigure({ value, ready }: { value: number; ready: boolean }) {
  return (
    <strong className="figure text-[1.375rem]">
      <span className="sr-only">{value}</span>
      <span aria-hidden="true">{ready ? <CountUp to={value} duration={1.8} delay={0.6} /> : "0"}</span>
    </strong>
  );
}

function ScrollCue() {
  return (
    <div className="flex flex-col items-center gap-3 text-[0.75rem] text-ink-3">
      <span>Scroll</span>
      <span className="relative block h-14 w-px overflow-hidden bg-rule">
        <motion.span
          className="absolute inset-x-0 top-0 block h-1/2 bg-ink"
          animate={{ y: ["-100%", "200%"] }}
          transition={{ duration: 1.8, ease: CINEMA_EASE, repeat: Infinity }}
        />
      </span>
    </div>
  );
}

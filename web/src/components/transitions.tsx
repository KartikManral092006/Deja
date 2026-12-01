import { motion } from "motion/react";
import { createContext, useContext, useEffect, useRef, useState, type ReactNode } from "react";

import { RINGS, strandPath } from "@/lib/guilloche";
import { CINEMA_EASE, gsap, ScrollTrigger, useReducedMotion } from "@/lib/motion";
import { RING_TOKENS } from "@/lib/tokens";

const INTRO_KEY = "deja-intro-seen";
const INTRO_LIMIT_MS = 6000;

export const DestinationContext = createContext("");

export function Curtain() {
  const title = useContext(DestinationContext);
  return (
    <motion.div
      aria-hidden="true"
      className="pointer-events-none fixed inset-0 z-[70] flex flex-col justify-end overflow-hidden bg-curtain px-6 pb-10 text-curtain-ink sm:px-12 sm:pb-14"
      initial={{ clipPath: "inset(0% 0% 0% 0%)" }}
      animate={{ clipPath: "inset(0% 0% 100% 0%)", transition: { duration: 0.85, ease: CINEMA_EASE, delay: 0.1 } }}
      exit={{ clipPath: ["inset(100% 0% 0% 0%)", "inset(0% 0% 0% 0%)"], transition: { duration: 0.6, ease: CINEMA_EASE } }}
    >
      <CurtainLines />
      <motion.p
        className="massive relative text-[clamp(3.5rem,14vw,13rem)]"
        initial={{ y: "0%" }}
        animate={{ y: "-30%", opacity: 0, transition: { duration: 0.7, ease: CINEMA_EASE } }}
        exit={{ y: ["40%", "0%"], opacity: [0, 1], transition: { duration: 0.6, ease: CINEMA_EASE, delay: 0.1 } }}
      >
        {title}
      </motion.p>
    </motion.div>
  );
}

function CurtainLines() {
  return (
    <svg viewBox="-220 -220 440 440" className="absolute -top-[20vmin] -right-[20vmin] h-[90vmin] w-[90vmin] opacity-20" aria-hidden="true">
      {RINGS.map((spec) => (
        <g key={spec.ring} fill="none" stroke="currentColor" strokeWidth={0.4}>
          {Array.from({ length: 6 }, (_, index) => (
            <path key={index} d={strandPath(spec, index * 2, 180, 100)} />
          ))}
        </g>
      ))}
    </svg>
  );
}

export function PageFrame({ children }: { children: ReactNode }) {
  const reduced = useReducedMotion();
  if (reduced) return <>{children}</>;
  return (
    <>
      <Curtain />
      <motion.div
        initial={{ opacity: 0, y: 32 }}
        animate={{ opacity: 1, y: 0, transition: { duration: 0.9, ease: CINEMA_EASE, delay: 0.4 } }}
        exit={{ opacity: 0, transition: { duration: 0.45, ease: CINEMA_EASE } }}
        onAnimationComplete={() => {
          ScrollTrigger.refresh();
        }}
      >
        {children}
      </motion.div>
    </>
  );
}

function introSeen(): boolean {
  try {
    return window.sessionStorage.getItem(INTRO_KEY) === "1";
  } catch {
    return false;
  }
}

function rememberIntro(): void {
  try {
    window.sessionStorage.setItem(INTRO_KEY, "1");
  } catch {
    return;
  }
}

export const IntroContext = createContext(true);

type Phase = "playing" | "lifting" | "done";

export function Intro({ children }: { children: ReactNode }) {
  const reduced = useReducedMotion();
  const [phase, setPhase] = useState<Phase>(() => (reduced || introSeen() ? "done" : "playing"));
  const root = useRef<HTMLDivElement>(null);
  const counter = useRef<HTMLSpanElement>(null);
  const playing = phase !== "done";

  useEffect(() => {
    if (!playing || !root.current) {
      gsap.ticker.lagSmoothing(0);
      return undefined;
    }
    gsap.ticker.lagSmoothing(500, 33);
    let finished = false;
    const finish = () => {
      if (finished) return;
      finished = true;
      rememberIntro();
      gsap.ticker.lagSmoothing(0);
      setPhase("done");
    };
    const context = gsap.context(() => {
      const tally = { value: 0 };
      gsap
        .timeline({ onComplete: finish })
        .fromTo(
          "[data-intro-ring]",
          { strokeDashoffset: 1, opacity: 0.2 },
          { strokeDashoffset: 0, opacity: 1, duration: 1.3, ease: "power2.inOut", stagger: 0.04 },
        )
        .to(
          tally,
          {
            value: 100,
            duration: 1.5,
            ease: "power2.inOut",
            onUpdate: () => {
              if (counter.current) counter.current.textContent = String(Math.round(tally.value)).padStart(3, "0");
            },
          },
          0,
        )
        .fromTo("[data-intro-word]", { yPercent: 110 }, { yPercent: 0, duration: 0.8, ease: "power4.out" }, 0.2)
        .to("[data-intro-mark]", { scale: 1.6, opacity: 0, duration: 0.6, ease: "power3.in" }, 1.55)
        .call(() => {
          setPhase("lifting");
        }, [], 1.75)
        .to(root.current, { clipPath: "inset(0% 0% 100% 0%)", duration: 0.9, ease: "power4.inOut" }, 1.7);
    }, root);
    const deadline = window.setTimeout(() => {
      context.revert();
      finish();
    }, INTRO_LIMIT_MS);
    const skip = () => {
      context.revert();
      finish();
    };
    const node = root.current;
    window.addEventListener("keydown", skip, { once: true });
    node.addEventListener("click", skip, { once: true });
    return () => {
      window.clearTimeout(deadline);
      window.removeEventListener("keydown", skip);
      node.removeEventListener("click", skip);
      context.revert();
    };
  }, [playing]);

  return (
    <IntroContext.Provider value={phase !== "playing"}>
      {children}
      {playing ? (
        <div
          ref={root}
          role="presentation"
          className="fixed inset-0 z-[90] flex cursor-pointer items-center justify-center overflow-hidden bg-curtain text-curtain-ink [clip-path:inset(0%_0%_0%_0%)]"
        >
          <svg data-intro-mark viewBox="-220 -220 440 440" className="h-[min(70vmin,34rem)] w-[min(70vmin,34rem)]" aria-hidden="true">
            {RINGS.map((spec) => (
              <g key={spec.ring} fill="none" stroke={`var(${RING_TOKENS[spec.ring]})`} strokeWidth={0.7}>
                {Array.from({ length: 5 }, (_, index) => (
                  <path key={index} data-intro-ring pathLength={1} strokeDasharray="1" d={strandPath(spec, index * 3, 240, 100)} />
                ))}
              </g>
            ))}
          </svg>
          <div className="absolute bottom-8 left-6 sm:bottom-12 sm:left-12">
            <span className="split-line block">
              <span data-intro-word className="massive block text-[clamp(3rem,9vw,8rem)]">
                Deja
              </span>
            </span>
            <span className="mt-2 block text-sm opacity-70">Shared memory, filed by who said it</span>
          </div>
          <span ref={counter} className="massive absolute right-6 bottom-8 text-[clamp(2.5rem,7vw,6rem)] tabular-nums opacity-80 sm:right-12 sm:bottom-12">
            000
          </span>
          <span className="absolute top-6 right-6 text-xs opacity-60 sm:right-12">Click or press any key to skip</span>
        </div>
      ) : null}
    </IntroContext.Provider>
  );
}

export function useIntroDone(): boolean {
  return useContext(IntroContext);
}

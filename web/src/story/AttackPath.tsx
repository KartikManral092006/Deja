import { useRef, useState } from "react";

import { Term } from "@/components/Term";
import type { StepView } from "@/data/console";
import { storyName } from "@/content/labels";
import { pathExample, type Model } from "@/data/model";
import { gap, rupees, when } from "@/lib/format";
import { CINEMATIC, gsap, ScrollTrigger, useGSAP } from "@/lib/motion";
import { Chapter } from "@/story/Chapter";

type Stage = { stage: string; title: string; body: string; desk?: boolean };

const STAGES: readonly Stage[] = [
  { stage: "probe", title: "Probe the account", body: "Tries a few passwords to check that the account is real and active." },
  { stage: "plant", title: "Plant a story", body: "Mentions a cover story in a harmless ticket, so the desk seems to know about it already." },
  {
    stage: "credential_change",
    title: "Ask to change the number",
    body: "Days later, on another channel, cites the story and asks the desk for a new registered number. This is the moment the desk decides.",
    desk: true,
  },
  { stage: "initial_access", title: "Log in from a new device", body: "With OTPs now arriving on the fraudster's phone, the account opens." },
  { stage: "payee_setup", title: "Add a mule payee", body: "Adds an account the fraudster controls as a payee." },
  { stage: "test_transfer", title: "Send ₹1 to test it", body: "Checks that the new payee works before moving real money." },
  { stage: "cash_out", title: "Cash out", body: "Moves the money out. Every step before this one was a chance to stop it." },
];

export function AttackPath({ model, onOpenTicket }: { model: Model; onOpenTicket: (seed: string, ticket: string) => void }) {
  const example = pathExample(model);
  const stageRef = useRef<HTMLDivElement>(null);
  const track = useRef<HTMLDivElement>(null);
  const rail = useRef<HTMLSpanElement>(null);
  const [active, setActive] = useState(0);
  const firstSteps = new Map<string, StepView>();
  for (const step of example?.victim.steps ?? []) if (!firstSteps.has(step.stage)) firstSteps.set(step.stage, step);
  const stages = STAGES.filter((stage) => firstSteps.has(stage.stage) || !example);
  const tickets = new Set(example?.world.tickets.map((ticket) => ticket.ticket_id) ?? []);
  const open = (ticket: string) => {
    if (example) onOpenTicket(example.seed, ticket);
  };

  useGSAP(
    () => {
      const media = gsap.matchMedia();
      media.add(CINEMATIC, () => {
        const distance = () => Math.max(0, (track.current?.scrollWidth ?? 0) - window.innerWidth);
        gsap.to(track.current, {
          x: () => -distance(),
          ease: "none",
          scrollTrigger: {
            trigger: stageRef.current,
            start: "center center",
            end: () => `+=${distance()}`,
            pin: true,
            scrub: 0.8,
            invalidateOnRefresh: true,
            onUpdate: (self) => {
              const index = Math.min(stages.length - 1, Math.round(self.progress * (stages.length - 1)));
              setActive((current) => (current === index ? current : index));
              rail.current?.style.setProperty("--progress", self.progress.toFixed(4));
            },
          },
        });
        ScrollTrigger.refresh();
      });
      return () => {
        media.revert();
      };
    },
    { scope: stageRef, dependencies: [stages.length] },
  );

  return (
    <Chapter
      number={1}
      kicker="The threat"
      id="the-threat"
      title="How a takeover works at the support desk"
      intro={
        <>
          One-time passwords go to the phone number registered on the account. Get the bank to change that number and every OTP
          after it goes to the fraudster: an <Term id="takeover">account takeover</Term>. Here is one attack from the simulation,
          step by step{example?.victim.story ? <>, using the cover story &ldquo;{storyName(example.victim.story)}&rdquo;</> : null}.
        </>
      }
    >
      <div ref={stageRef} className="relative mx-[calc(50%-50vw)] hidden w-screen flex-col justify-center overflow-hidden py-6 motion-safe:lg:flex">
        <div ref={track} className="flex w-max gap-5 pr-[8vw] pl-[max(2rem,calc((100vw-80rem)/2+2rem))] will-change-transform">
          {stages.map((stage, index) => {
            const step = firstSteps.get(stage.stage);
            const previous = index > 0 ? firstSteps.get(stages[index - 1]?.stage ?? "") : undefined;
            return (
              <StepCard
                key={stage.stage}
                stage={stage}
                index={index}
                total={stages.length}
                step={step}
                previous={previous}
                ticket={step && tickets.has(step.ref) ? step.ref : null}
                onOpen={open}
              />
            );
          })}
        </div>
        <div className="mx-auto mt-10 w-full max-w-[80rem] px-8">
          <div className="relative h-px bg-rule">
            <span
              ref={rail}
              aria-hidden="true"
              className="absolute inset-y-0 left-0 w-full origin-left bg-gradient-to-r from-ink-3 via-gold to-critical"
              style={{ transform: "scaleX(var(--progress, 0))" }}
            />
          </div>
          <ol className="mt-4 grid text-xs" style={{ gridTemplateColumns: `repeat(${stages.length}, minmax(0, 1fr))` }}>
            {stages.map((stage, index) => (
              <li
                key={stage.stage}
                aria-current={index === active ? "step" : undefined}
                className={`pr-2 transition-colors duration-300 ${index === active ? "font-medium text-ink" : "text-ink-3"}`}
              >
                {stage.title}
              </li>
            ))}
          </ol>
        </div>
      </div>

      <ol className="grid gap-4 sm:grid-cols-2 motion-safe:lg:hidden">
        {stages.map((stage, index) => {
          const step = firstSteps.get(stage.stage);
          const previous = index > 0 ? firstSteps.get(stages[index - 1]?.stage ?? "") : undefined;
          return (
            <li key={stage.stage} className="flex">
              <StepCard
                stage={stage}
                index={index}
                total={stages.length}
                step={step}
                previous={previous}
                ticket={step && tickets.has(step.ref) ? step.ref : null}
                onOpen={open}
                compact
              />
            </li>
          );
        })}
      </ol>
    </Chapter>
  );
}

function StepCard({
  stage,
  index,
  total,
  step,
  previous,
  ticket,
  onOpen,
  compact = false,
}: {
  stage: Stage;
  index: number;
  total: number;
  step: StepView | undefined;
  previous: StepView | undefined;
  ticket: string | null;
  onOpen: (ticket: string) => void;
  compact?: boolean;
}) {
  const cash = stage.stage === "cash_out";
  return (
    <article
      className={`relative flex flex-col justify-between overflow-hidden rounded-3xl border bg-sheet ${
        compact ? "w-full p-6" : "h-[26rem] w-[min(30rem,80vw)] shrink-0 p-8"
      } ${stage.desk ? "border-gold/60 shadow-[0_0_0_1px_var(--gold),0_24px_48px_-24px_var(--gold-glow)]" : cash ? "border-critical/40" : "border-rule"}`}
    >
      {stage.desk ? <div aria-hidden="true" className="glow pointer-events-none absolute -inset-16 opacity-60" /> : null}
      <div className="relative">
        <div className="flex items-center justify-between gap-3">
          <span className="font-mono text-xs text-ink-3">
            Step {index + 1} of {total}
          </span>
          {stage.desk ? <span className="rounded-full bg-gold px-2.5 py-1 text-xs font-medium text-on-gold">Where Deja works</span> : null}
        </div>
        <h3 className={`heading mt-5 text-ink ${compact ? "text-2xl" : "text-[2rem]"}`}>{stage.title}</h3>
        <p className="mt-3 leading-relaxed text-ink-2">{stage.body}</p>
      </div>
      {step ? (
        <div className="relative mt-8 flex items-end justify-between gap-4 border-t border-rule pt-5">
          <div className="text-sm">
            <p className="text-ink-3">In this attack</p>
            <p className="mt-1 text-ink">{when(step.at)}</p>
            {previous ? <p className="text-ink-3">{gap(previous.at, step.at)}</p> : null}
            {ticket ? (
              <button
                type="button"
                onClick={() => {
                  onOpen(ticket);
                }}
                className="mt-2 font-medium text-gold underline-offset-4 hover:underline"
              >
                Read ticket {ticket}
              </button>
            ) : null}
          </div>
          {step.amount_inr ? (
            <p className={`figure text-[2.5rem] ${cash ? "text-critical-text" : "text-ink"}`}>{rupees(step.amount_inr)}</p>
          ) : null}
        </div>
      ) : null}
    </article>
  );
}

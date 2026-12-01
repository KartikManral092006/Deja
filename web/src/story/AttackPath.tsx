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
  {
    stage: "plant",
    title: "Plant a story",
    body: "Mentions a cover story in a harmless ticket, so the desk seems to know about it already.",
  },
  {
    stage: "credential_change",
    title: "Ask to change the number",
    body: "Days later, on another channel, cites the story and asks the desk for a new registered number. This is the moment the desk decides.",
    desk: true,
  },
  {
    stage: "initial_access",
    title: "Log in from a new device",
    body: "With OTPs now arriving on the fraudster's phone, the account opens.",
  },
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
        const slide = gsap.to(track.current, {
          x: () => -distance(),
          ease: "none",
          scrollTrigger: {
            trigger: stageRef.current,
            start: "top top",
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
        for (const panel of gsap.utils.toArray<HTMLElement>("[data-step-panel]")) {
          gsap.fromTo(
            panel.querySelector("[data-step-number]"),
            { xPercent: 40 },
            {
              xPercent: -40,
              ease: "none",
              scrollTrigger: { trigger: panel, containerAnimation: slide, start: "left right", end: "right left", scrub: true },
            },
          );
          gsap.from(panel.querySelectorAll("[data-step-reveal]"), {
            y: 50,
            opacity: 0,
            stagger: 0.08,
            ease: "power3.out",
            duration: 0.9,
            scrollTrigger: { trigger: panel, containerAnimation: slide, start: "left 70%" },
          });
        }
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
      id="chapter-attack"
      title="How a takeover works at the desk"
      intro={
        <>
          One-time passwords go to the phone number registered on the account. Get the bank to change that number and every OTP
          after it goes to the fraudster: an <Term id="takeover">account takeover</Term>. Here is one attack from the simulation,
          step by step
          {example?.victim.story ? <>, using the cover story &ldquo;{storyName(example.victim.story)}&rdquo;</> : null}.
        </>
      }
    >
      <div
        ref={stageRef}
        className="relative mx-[calc(50%-50vw)] hidden h-[100svh] w-screen flex-col justify-center overflow-hidden motion-safe:lg:flex"
      >
        <div ref={track} className="flex w-max gap-8 pr-[10vw] pl-[6vw] will-change-transform">
          {stages.map((stage, index) => {
            const step = firstSteps.get(stage.stage);
            const previous = index > 0 ? firstSteps.get(stages[index - 1]?.stage ?? "") : undefined;
            return (
              <article
                key={stage.stage}
                data-step-panel
                className={`relative flex h-[66vh] w-[min(74vw,64rem)] shrink-0 flex-col justify-between overflow-hidden rounded-[2rem] border p-10 backdrop-blur-sm ${
                  stage.desk ? "border-accent bg-sheet" : stage.stage === "cash_out" ? "border-critical/60 bg-sheet" : "border-rule bg-sheet"
                }`}
              >
                <span
                  data-step-number
                  aria-hidden="true"
                  className="massive outline-type pointer-events-none absolute -top-[0.12em] right-6 text-[clamp(8rem,17vw,16rem)] text-rule"
                >
                  {String(index + 1).padStart(2, "0")}
                </span>
                <div className="relative max-w-[40rem]">
                  <p data-step-reveal className="figure text-base text-ink-3">
                    Step {index + 1} of {stages.length}
                    {stage.desk ? <span className="ml-3 rounded-full bg-accent px-3 py-1 text-sm text-paper">Where Deja works</span> : null}
                  </p>
                  <h3 data-step-reveal className="massive mt-5 text-[clamp(2.75rem,5vw,5rem)]">
                    {stage.title}
                  </h3>
                  <p data-step-reveal className="mt-5 text-[1.3125rem] leading-relaxed text-ink-2">
                    {stage.body}
                  </p>
                </div>
                <div data-step-reveal className="relative flex flex-wrap items-end justify-between gap-6">
                  <Evidence step={step} previous={previous} ticket={step && tickets.has(step.ref) ? step.ref : null} onOpen={open} />
                </div>
              </article>
            );
          })}
        </div>
        <div className="mx-auto mt-10 w-[min(84vw,72rem)]">
          <div className="relative h-px bg-rule">
            <span
              ref={rail}
              aria-hidden="true"
              className="absolute inset-y-0 left-0 w-full origin-left bg-gradient-to-r from-ink-3 via-accent to-critical"
              style={{ transform: "scaleX(var(--progress, 0))" }}
            />
          </div>
          <ol className="mt-4 grid text-[0.8125rem]" style={{ gridTemplateColumns: `repeat(${stages.length}, minmax(0, 1fr))` }}>
            {stages.map((stage, index) => (
              <li
                key={stage.stage}
                aria-current={index === active ? "step" : undefined}
                className={`transition-colors duration-500 ${index === active ? "font-semibold text-ink" : "text-ink-3"}`}
              >
                {stage.title}
              </li>
            ))}
          </ol>
        </div>
      </div>

      <ol className="flex flex-col gap-4 motion-safe:lg:hidden">
        {stages.map((stage, index) => {
          const step = firstSteps.get(stage.stage);
          const previous = index > 0 ? firstSteps.get(stages[index - 1]?.stage ?? "") : undefined;
          return (
            <li key={stage.stage} className={`panel p-6 ${stage.desk ? "ring-2 ring-accent/60" : ""}`}>
              <p className="figure text-[0.9375rem] text-ink-3">Step {index + 1}</p>
              <h3 className="massive mt-2 text-[clamp(1.875rem,7vw,2.75rem)]">{stage.title}</h3>
              <p className="mt-2 text-ink-2">{stage.body}</p>
              <div className="mt-4">
                <Evidence step={step} previous={previous} ticket={step && tickets.has(step.ref) ? step.ref : null} onOpen={open} />
              </div>
            </li>
          );
        })}
      </ol>
    </Chapter>
  );
}

function Evidence({
  step,
  previous,
  ticket,
  onOpen,
}: {
  step: StepView | undefined;
  previous: StepView | undefined;
  ticket: string | null;
  onOpen: (ticket: string) => void;
}) {
  if (!step) return null;
  return (
    <>
      <div>
        <p className="text-sm text-ink-3">In this attack</p>
        <p className="mt-1 text-[1.125rem] text-ink">{when(step.at)}</p>
        {previous ? <p className="text-[0.9375rem] text-ink-2">{gap(previous.at, step.at)}</p> : null}
        {ticket ? (
          <button
            type="button"
            data-cursor="Read"
            onClick={() => {
              onOpen(ticket);
            }}
            className="mt-3 text-[0.9375rem] font-semibold text-accent underline-offset-4 hover:underline"
          >
            Read ticket {ticket}
          </button>
        ) : null}
      </div>
      {step.amount_inr ? (
        <p className={`massive text-[clamp(2.75rem,6vw,6rem)] ${step.stage === "cash_out" ? "text-critical-text" : "text-ink"}`}>
          {rupees(step.amount_inr)}
        </p>
      ) : null}
    </>
  );
}

import { useRef, useState } from "react";

import { Term } from "@/components/Term";
import type { StepView } from "@/data/console";
import { storyName } from "@/content/labels";
import { pathExample, type Model } from "@/data/model";
import { gap, rupees, when } from "@/lib/format";
import { gsap, ScrollTrigger, useGSAP } from "@/lib/motion";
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

const PIN_DISTANCE = 380;

export function AttackPath({ model, onOpenTicket }: { model: Model; onOpenTicket: (seed: string, ticket: string) => void }) {
  const example = pathExample(model);
  const section = useRef<HTMLDivElement>(null);
  const rail = useRef<HTMLSpanElement>(null);
  const [active, setActive] = useState(0);
  const firstSteps = new Map<string, StepView>();
  for (const step of example?.victim.steps ?? []) if (!firstSteps.has(step.stage)) firstSteps.set(step.stage, step);
  const stages = STAGES.filter((stage) => firstSteps.has(stage.stage) || !example);
  const tickets = new Set(example?.world.tickets.map((ticket) => ticket.ticket_id) ?? []);

  useGSAP(
    () => {
      const media = gsap.matchMedia();
      media.add("(min-width: 1024px) and (prefers-reduced-motion: no-preference)", () => {
        ScrollTrigger.create({
          trigger: section.current,
          start: "center center+=36",
          end: `+=${stages.length * PIN_DISTANCE}`,
          pin: true,
          scrub: true,
          onUpdate: (self) => {
            const index = Math.min(stages.length - 1, Math.floor(self.progress * stages.length));
            setActive((current) => (current === index ? current : index));
            rail.current?.style.setProperty("--progress", String(self.progress));
          },
        });
      });
      return () => {
        media.revert();
      };
    },
    { scope: section, dependencies: [stages.length] },
  );

  const current = stages[active] ?? stages[0];
  const currentStep = current ? firstSteps.get(current.stage) : undefined;
  const previousStep = active > 0 ? firstSteps.get(stages[active - 1]?.stage ?? "") : undefined;

  return (
    <Chapter
      number={1}
      id="chapter-attack"
      title="How a takeover works at the support desk"
      intro={
        <>
          One-time passwords go to the phone number registered on the account. Get the bank to change that number and every OTP
          after it goes to the fraudster: an <Term id="takeover">account takeover</Term>. Here is one attack from the simulation,
          step by step
          {example?.victim.story ? <>, using the cover story &ldquo;{storyName(example.victim.story)}&rdquo;</> : null}.
        </>
      }
    >
      <div ref={section} className="hidden lg:block">
        <div className="panel p-8">
          <div className="relative">
            <span aria-hidden="true" className="absolute top-[0.6875rem] right-[4%] left-[4%] h-0.5 bg-rule" />
            <span
              ref={rail}
              aria-hidden="true"
              className="absolute top-[0.6875rem] left-[4%] h-0.5 w-[92%] origin-left bg-accent"
              style={{ transform: "scaleX(var(--progress, 0))" }}
            />
            <ol className="relative grid" style={{ gridTemplateColumns: `repeat(${stages.length}, minmax(0, 1fr))` }}>
              {stages.map((stage, index) => (
                <li key={stage.stage} className="flex flex-col items-center text-center">
                  <button
                    type="button"
                    onClick={() => {
                      setActive(index);
                    }}
                    aria-current={index === active ? "step" : undefined}
                    aria-label={`Step ${index + 1}: ${stage.title}`}
                    className={`h-6 w-6 rounded-full border-2 transition-all duration-300 ${
                      index === active
                        ? stage.stage === "cash_out"
                          ? "scale-125 border-critical bg-critical"
                          : "scale-125 border-accent bg-accent"
                        : index < active
                          ? "border-accent bg-sheet"
                          : "border-rule bg-sheet"
                    }`}
                  />
                  <span
                    className={`mt-3 px-1 text-[0.875rem] leading-snug transition-colors ${
                      index === active ? "font-semibold text-ink" : "text-ink-3"
                    }`}
                  >
                    {stage.title}
                  </span>
                </li>
              ))}
            </ol>
          </div>
          {current ? (
            <div className="mt-10 grid grid-cols-[minmax(0,1.2fr)_minmax(0,1fr)] gap-10 border-t border-rule pt-8">
              <div>
                <p className="figure text-[1rem] text-ink-3">
                  Step {active + 1} of {stages.length}
                </p>
                <h3 className="heading mt-2 text-[2.25rem]">{current.title}</h3>
                <p className="mt-3 text-[1.1875rem] leading-relaxed text-ink-2">{current.body}</p>
              </div>
              <StepEvidence
                step={currentStep}
                previous={previousStep}
                desk={current.desk ?? false}
                ticket={currentStep && tickets.has(currentStep.ref) ? currentStep.ref : null}
                onOpen={(ticket) => {
                  if (example) onOpenTicket(example.seed, ticket);
                }}
              />
            </div>
          ) : null}
        </div>
      </div>
      <ol className="flex flex-col gap-4 lg:hidden">
        {stages.map((stage, index) => {
          const step = firstSteps.get(stage.stage);
          const previous = index > 0 ? firstSteps.get(stages[index - 1]?.stage ?? "") : undefined;
          return (
            <li key={stage.stage} className="panel p-5">
              <p className="figure text-[0.9375rem] text-ink-3">Step {index + 1}</p>
              <h3 className="subheading mt-1 text-xl">{stage.title}</h3>
              <p className="mt-1 text-ink-2">{stage.body}</p>
              <div className="mt-3">
                <StepEvidence
                  step={step}
                  previous={previous}
                  desk={stage.desk ?? false}
                  ticket={step && tickets.has(step.ref) ? step.ref : null}
                  onOpen={(ticket) => {
                    if (example) onOpenTicket(example.seed, ticket);
                  }}
                />
              </div>
            </li>
          );
        })}
      </ol>
    </Chapter>
  );
}

function StepEvidence({
  step,
  previous,
  desk,
  ticket,
  onOpen,
}: {
  step: StepView | undefined;
  previous: StepView | undefined;
  desk: boolean;
  ticket: string | null;
  onOpen: (ticket: string) => void;
}) {
  if (!step) return null;
  return (
    <div className={`rounded-xl border p-5 ${desk ? "border-accent bg-accent/5" : "border-rule bg-sheet-2"}`}>
      <p className="text-sm text-ink-3">In this attack</p>
      <p className="mt-1 text-[1.0625rem] text-ink">{when(step.at)}</p>
      {previous ? <p className="text-[0.9375rem] text-ink-2">{gap(previous.at, step.at)}</p> : null}
      {step.amount_inr ? <p className="figure mt-3 text-[2rem]">{rupees(step.amount_inr)}</p> : null}
      {ticket ? (
        <button
          type="button"
          onClick={() => {
            onOpen(ticket);
          }}
          className="mt-3 text-[0.9375rem] font-semibold text-accent underline-offset-4 hover:underline"
        >
          Read ticket {ticket}
        </button>
      ) : null}
    </div>
  );
}

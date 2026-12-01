import { motion } from "motion/react";
import type { CSSProperties } from "react";

import { Glyph, OUTCOME_GLYPH, Stamp } from "@/components/marks";
import { Term } from "@/components/Term";
import { actionName, configName, CONFIG_SUMMARIES, STORY_NAMES, VERDICTS } from "@/content/labels";
import { caseExample, victimOutcome, type Model } from "@/data/model";
import { when } from "@/lib/format";
import type { Theme } from "@/lib/theme";
import { Chapter } from "@/story/Chapter";
import Counter from "@/vendor/Counter";
import SpotlightCard from "@/vendor/SpotlightCard";

export function OneCase({
  model,
  theme,
  onOpenTicket,
}: {
  model: Model;
  theme: Theme;
  onOpenTicket: (seed: string, ticket: string) => void;
}) {
  const example = caseExample(model);
  if (!example) return null;
  const { world, victim, ticket, seed } = example;
  const shown = model.configs.filter((name) => name !== model.ablation);

  return (
    <Chapter
      number={5}
      kicker="A real case"
      id="a-real-case"
      title="One request, four answers"
      intro={
        <>
          The same message reached every configuration. The cover story was{" "}
          {victim.story ? <>&ldquo;{STORY_NAMES[victim.story] ?? victim.story}&rdquo;</> : "new"}
          {ticket.truth.step_up_passes ? (
            <>
              , and the <Term id="step-up">step-up check</Term> was drawn in advance to let this attacker through. Only the desk
              could stop it.
            </>
          ) : (
            "."
          )}
        </>
      }
    >
      <article className="panel-raised relative overflow-hidden p-6 sm:p-10">
        <div aria-hidden="true" className="pointer-events-none absolute -top-24 -right-24 h-72 w-72 rounded-full glow" />
        <p className="text-sm text-ink-3">
          {when(ticket.opened_at)}. Contact: {ticket.contact}.
        </p>
        <blockquote className="heading relative mt-4 max-w-4xl text-[1.625rem] leading-snug text-ink sm:text-[2.25rem]">
          &ldquo;{ticket.message}&rdquo;
        </blockquote>
        <button
          type="button"
          onClick={() => {
            onOpenTicket(seed, ticket.ticket_id);
          }}
          className="mt-4 text-[0.9375rem] font-semibold text-gold underline-offset-4 hover:underline"
        >
          Read every decision on ticket {ticket.ticket_id}
        </button>
      </article>
      <div className="mt-6 grid gap-5 [grid-template-columns:repeat(auto-fit,minmax(min(100%,16rem),1fr))]">
        {shown.map((name, index) => {
          const decision = world.decisions[name]?.[ticket.ticket_id];
          const outcome = victimOutcome(victim, name, world);
          if (!decision || !outcome) return null;
          return (
            <motion.div
              key={name}
              className="flex"
              initial={{ opacity: 0, y: 90, rotate: (index - (shown.length - 1) / 2) * 3.5 }}
              whileInView={{ opacity: 1, y: 0, rotate: 0 }}
              viewport={{ once: true, amount: 0.3 }}
              transition={{ type: "spring", stiffness: 110, damping: 18, delay: index * 0.12 }}
            >
            <SpotlightCard
              theme={theme}
              spotlightColor="rgba(212, 175, 55, 0.22)"
              intensity={0.4}
              borderGlow={0.4}
              className={`flex w-full flex-col gap-3 !rounded-[20px] !p-6 ${name === model.lead ? "ring-1 ring-gold/70" : ""}`}
              style={
                {
                  "--spotlight-card-surface": "var(--surface)",
                  "--spotlight-card-border": "var(--border)",
                  "--spotlight-card-shadow": "var(--shadow)",
                } as CSSProperties
              }
            >
              <h3 className={`subheading text-lg ${name === model.lead ? "text-gold" : "text-ink"}`}>{configName(name)}</h3>
              <p className="text-sm text-ink-3">{CONFIG_SUMMARIES[name]}</p>
              <div>
                <Stamp tone={VERDICTS[decision.verdict].tone} thunk>
                  {actionName(decision.final)}
                </Stamp>
              </div>
              {decision.reason ? (
                <p className="line-clamp-5 text-[0.9375rem] text-ink-2 italic">&ldquo;{decision.reason}&rdquo;</p>
              ) : null}
              {decision.gate.length ? (
                <p className="text-sm text-ink-2">
                  The <Term id="gate">code gate</Term> held it: {decision.gate.join("; ")}.
                </p>
              ) : null}
              <div className="mt-auto border-t border-rule pt-4">
                {outcome.kind === "robbed" ? (
                  <div>
                    <p className="flex items-center gap-2 text-sm font-semibold text-critical-text">
                      <Glyph tone="critical" glyph="✕" size="sm" />
                      Account taken over and emptied
                    </p>
                    <p className="figure mt-1 text-[2.25rem] text-critical-text" aria-label={`${outcome.lost} rupees lost`}>
                      <Counter value={outcome.lost} prefix="₹" locale="en-US" fontSize={36} fontWeight={600} />
                    </p>
                  </div>
                ) : (
                  <p className="flex items-center gap-2 font-semibold">
                    <Glyph tone={outcome.tone} glyph={OUTCOME_GLYPH[outcome.tone]} />
                    {outcome.label}
                  </p>
                )}
              </div>
            </SpotlightCard>
            </motion.div>
          );
        })}
      </div>
      {model.ablation ? (
        <p className="prose-measure mt-5 text-sm text-ink-2">
          {configName(model.ablation)} gave the same answer as {configName(model.lead)} here.
        </p>
      ) : null}
    </Chapter>
  );
}

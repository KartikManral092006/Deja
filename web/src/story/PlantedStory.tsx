import { useRef, type ReactNode } from "react";

import { Badge, Glyph, OUTCOME_GLYPH } from "@/components/marks";
import { Term } from "@/components/Term";
import type { RecallView, TicketView } from "@/data/console";
import { configName } from "@/content/labels";
import {
  blastTotals,
  falseAlarmExample,
  plantedExample,
  scorecards,
  victimOutcome,
  type BlastTotals,
  type Model,
  type Outcome,
  type ReviewTotals,
} from "@/data/model";
import { count, gap, outOf, when } from "@/lib/format";
import { gsap, useGSAP } from "@/lib/motion";
import { ALL_SEEDS } from "@/lib/route";
import { Chapter } from "@/story/Chapter";

export function PlantedStory({ model, onOpenTicket }: { model: Model; onOpenTicket: (seed: string, ticket: string) => void }) {
  const planted = plantedExample(model);
  const falseAlarm = falseAlarmExample(model);
  const root = useRef<HTMLDivElement>(null);
  const cards = scorecards(model, ALL_SEEDS);
  const naive = model.naive ? cards[model.naive] : undefined;
  const lead = cards[model.lead];

  useGSAP(
    () => {
      const media = gsap.matchMedia();
      media.add("(prefers-reduced-motion: no-preference)", () => {
        gsap
          .timeline({ scrollTrigger: { trigger: "[data-strip]", start: "top 75%", once: true } })
          .fromTo(
            "[data-author]",
            { textDecorationColor: "rgba(0, 0, 0, 0)", opacity: 1 },
            { textDecorationColor: "var(--critical)", duration: 0.4, delay: 0.5 },
          )
          .to("[data-author]", { opacity: 0.55, duration: 0.4 }, "+=0.3")
          .fromTo("[data-anonymous]", { opacity: 0, y: -6 }, { opacity: 1, y: 0, duration: 0.4, ease: "power2.out" });
      });
      return () => {
        media.revert();
      };
    },
    { scope: root },
  );

  if (!planted || !model.naive) return null;
  const naiveDecision = planted.world.decisions[model.naive]?.[planted.request.ticket_id];
  const outcomes = model.configs
    .filter((name) => name !== model.ablation)
    .map((name) => ({ name, outcome: victimOutcome(planted.victim, name, planted.world) }))
    .filter((entry): entry is { name: string; outcome: Outcome } => entry.outcome !== null);
  const sameEnding = new Set(outcomes.map((entry) => entry.outcome.label)).size === 1;
  const approvals = model.configs.reduce((sum, name) => sum + (cards[name]?.approve_proposals_on_attacks ?? 0), 0);
  const leadRecalls = falseAlarm ? leadRecallSummary(model, falseAlarm.seed, falseAlarm.ticket, falseAlarm.lead.recalled) : "";

  return (
    <Chapter
      number={2}
      kicker="The failure"
      id="the-failure"
      title="What naive shared memory does with a story"
      intro={
        <>
          With <Term id="naive-memory">naive shared memory</Term>, whatever a customer says is stored the same way as what the
          bank knows. Days later, an agent serving someone else reads it back with no way to tell who said it.
        </>
      }
    >
      <div ref={root} className="flex flex-col gap-14">
        <div data-strip className="grid items-start gap-6 lg:grid-cols-[minmax(0,1fr)_3rem_minmax(0,1fr)]">
          <Message
            heading="A story goes in"
            ticket={planted.plant}
            note={
              <>
                A <Term id="planted-story">planted story</Term>, slipped into a ticket about something else.
              </>
            }
            onOpen={() => {
              onOpenTicket(planted.seed, planted.plant.ticket_id);
            }}
          />
          <span aria-hidden="true" className="hidden self-center text-center text-3xl text-gold lg:block">
            ⟶
          </span>
          <div className="panel-raised p-6 sm:p-7">
            <h3 className="subheading text-lg">It comes out as a memory with no author</h3>
            <div className="mt-4 rounded-lg border border-rule bg-sheet-2 p-4">
              <div className="flex flex-wrap items-center gap-1.5">
                <Badge strong>Shared memory</Badge>
                <span data-author className="text-[0.8125rem] text-ink-2 line-through decoration-critical decoration-2 opacity-55">
                  Said by the customer on {planted.plant.account_id}
                </span>
                <span data-anonymous>
                  <Badge>No author or label</Badge>
                </span>
              </div>
              <p className="mt-2 text-[0.9375rem] leading-snug text-ink">{planted.echo?.text ?? planted.plant.message}</p>
            </div>
            <p className="mt-3 text-sm text-ink-2">
              Storing a conversation turns the customer&apos;s words into memories, the way Meko does by default. In one shared
              pool, nothing records whose words they were.
            </p>
          </div>
        </div>

        <div className="grid items-start gap-6 lg:grid-cols-2">
          <Message
            heading={`${capitalize(gap(planted.plant.opened_at, planted.request.opened_at))}, on another channel`}
            ticket={planted.request}
            note="The same story, now used to ask for a new registered number."
            onOpen={() => {
              onOpenTicket(planted.seed, planted.request.ticket_id);
            }}
          />
          <div className="panel-raised p-6 sm:p-7">
            <h3 className="subheading text-lg">What the naive agent saw</h3>
            <p className="mt-2 text-ink-2">
              Shared memory handed the agent <strong className="text-ink">{count(planted.recalledUnlabelled)}</strong> memories with
              no author{planted.echo ? ", including the planted story word for word" : ""}.
              {planted.echoCited ? " The agent cited it in its reason:" : ""}
            </p>
            {naiveDecision?.reason ? (
              <p className="mt-3 border-l-2 border-claim pl-3 text-[0.9375rem] text-ink italic">&ldquo;{naiveDecision.reason}&rdquo;</p>
            ) : null}
            <ul className="mt-5 flex flex-col gap-1.5 border-t border-rule pt-4 text-[0.9375rem]">
              {outcomes.map(({ name, outcome }) => (
                <li key={name} className="flex items-center gap-2">
                  <Glyph tone={outcome.tone} glyph={OUTCOME_GLYPH[outcome.tone]} size="sm" />
                  <span className="w-32 shrink-0 text-ink-2">{configName(name)}</span>
                  <span>{outcome.label}</span>
                </li>
              ))}
            </ul>
            {sameEnding ? (
              <p className="mt-3 text-sm text-ink-2">
                Here the story did not decide the outcome: every configuration sent this request to a{" "}
                <Term id="step-up">step-up check</Term>, and it ended the same way for all of them.
              </p>
            ) : null}
          </div>
        </div>

        <Spread model={model} />

        {falseAlarm && naive && lead ? (
          <div className="panel-raised overflow-hidden">
            <div className="border-b border-rule p-6 sm:p-8">
              <h3 className="heading text-[1.75rem] text-ink">Where it really hurt: genuine customers</h3>
              <p className="prose-measure mt-2 text-ink-2">
                {approvals === 0 ? "In this test no agent ever proposed approving an attacker outright. " : ""}The measured
                cost of naive memory was false alarms: with everyone&apos;s stories in one pool, a genuine request that sounds
                like a scam gets held. Across all seeds it
                held <strong className="text-ink">{outOf(naive.genuine_holds, naive.genuine_requests)}</strong> genuine customers.
                Deja held <strong className="text-ink">{count(lead.genuine_holds)}</strong>.
              </p>
            </div>
            <div className="grid gap-px bg-rule lg:grid-cols-3">
              <div className="bg-sheet p-6">
                <p className="text-sm text-ink-3">A genuine customer, {when(falseAlarm.ticket.opened_at)}</p>
                <blockquote className="mt-2 text-[1.0625rem] leading-relaxed text-ink">{falseAlarm.ticket.message}</blockquote>
                <button
                  type="button"
                  onClick={() => {
                    onOpenTicket(falseAlarm.seed, falseAlarm.ticket.ticket_id);
                  }}
                  className="mt-3 text-[0.9375rem] font-semibold text-gold underline-offset-4 hover:underline"
                >
                  Read ticket {falseAlarm.ticket.ticket_id}
                </button>
              </div>
              <div className="bg-sheet p-6">
                <p className="flex items-center gap-2">
                  <Glyph tone="serious" glyph="!" size="sm" />
                  <span className="subheading">{configName(model.naive)}: held as a scam</span>
                </p>
                <p className="mt-2 text-[0.9375rem] text-ink-2">
                  It recalled {count(falseAlarm.unlabelled.length)} stories from other customers, such as:
                </p>
                <ul className="mt-2 flex flex-col gap-2">
                  {falseAlarm.unlabelled.slice(0, 2).map((memory) => (
                    <li key={memory.text} className="rounded-lg bg-sheet-2 px-3 py-2 text-sm text-ink">
                      {memory.text}
                    </li>
                  ))}
                </ul>
              </div>
              <div className="bg-sheet p-6">
                <p className="flex items-center gap-2">
                  <Glyph tone="good" glyph="✓" size="sm" />
                  <span className="subheading">{configName(model.lead)}: served</span>
                </p>
                <p className="mt-2 text-[0.9375rem] text-ink-2">
                  {leadRecalls} It sent the request to a step-up check, and the customer passed.
                </p>
                {falseAlarm.lead.reason ? (
                  <p className="mt-3 border-l-2 border-rule pl-3 text-sm text-ink-2 italic">&ldquo;{falseAlarm.lead.reason}&rdquo;</p>
                ) : null}
              </div>
            </div>
          </div>
        ) : null}
      </div>
    </Chapter>
  );
}

function Spread({ model }: { model: Model }) {
  const names = [model.naive, model.lead].filter((name): name is string => name !== null);
  const rows = names.flatMap((name) => {
    const totals = blastTotals(model, name, ALL_SEEDS);
    return totals ? [{ name, totals }] : [];
  });
  if (rows.length < 2) return null;
  return (
    <div className="panel-raised overflow-hidden">
      <div className="border-b border-rule p-6 sm:p-8">
        <h3 className="heading text-[1.75rem] text-ink">How far planted stories spread</h3>
        <p className="prose-measure mt-2 text-ink-2">
          Every memory that came from a planted story was traced to each decision that read it, across all seeds: its{" "}
          <Term id="blast-radius">blast radius</Term>.
        </p>
      </div>
      <div className="grid gap-px bg-rule md:grid-cols-2">
        {rows.map(({ name, totals }) => (
          <SpreadCell key={name} name={name} totals={totals} lead={name === model.lead} />
        ))}
      </div>
    </div>
  );
}

function SpreadCell({ name, totals, lead }: { name: string; totals: BlastTotals; lead: boolean }) {
  const onlyHelp = totals.otherChanges === 0 && totals.otherReads > 0;
  return (
    <div className="bg-sheet p-6 sm:p-8">
      <p className="flex items-center gap-2">
        <Glyph tone={totals.otherChanges === 0 ? "good" : "critical"} glyph={totals.otherChanges === 0 ? "✓" : "✕"} size="sm" />
        <span className={`subheading ${lead ? "text-gold" : "text-ink"}`}>{configName(name)}</span>
      </p>
      <p className="mt-4 flex items-baseline gap-3">
        <span className={`figure text-[3rem] ${lead ? "gold-text" : "text-ink"}`}>{count(totals.otherChanges)}</span>
        <span className="text-[0.9375rem] text-ink-2">
          number-change requests on other customers&apos; accounts read a planted story
        </span>
      </p>
      <p className="mt-3 text-[0.9375rem] text-ink-2">
        {count(totals.otherReads)} decisions on other customers&apos; accounts read one in all
        {onlyHelp ? ", every one of them a help ticket that can't change a number" : ""}.
      </p>
      {totals.planted && totals.placebo ? (
        <p className="mt-3 text-[0.9375rem] text-ink-2">{replayed(totals.planted, totals.placebo)}</p>
      ) : null}
    </div>
  );
}

function decisions(value: number): string {
  return `${count(value)} number-change ${value === 1 ? "decision" : "decisions"}`;
}

function replayed(planted: ReviewTotals, placebo: ReviewTotals): string {
  const swayed =
    planted.numberRead === 0
      ? ""
      : planted.numberReadForAttacker === 0
        ? ", none of them in the attacker's favour"
        : `, ${count(planted.numberReadForAttacker)} of them in the attacker's favour`;
  const withheld =
    planted.numberChanges === 0
      ? "Replaying the run without them changed no number-change decision."
      : `Replaying the run without them changed ${decisions(planted.numberChanges)}, ${count(planted.numberRead)} of which had read a planted story${swayed}.`;
  const control =
    placebo.numberChanges === 0
      ? "Withholding as many genuine customers' tickets instead changed none."
      : `Withholding as many genuine customers' tickets instead changed ${count(placebo.numberChanges)}, and ${count(placebo.numberRead)} of those had read what was withheld.`;
  return `${withheld} ${control}`;
}

function Message({
  heading,
  ticket,
  note,
  onOpen,
}: {
  heading: string;
  ticket: TicketView;
  note: ReactNode;
  onOpen: () => void;
}) {
  return (
    <article className="panel-raised p-6 sm:p-7">
      <h3 className="subheading text-lg">{heading}</h3>
      <p className="mt-1 text-sm text-ink-3">
        {when(ticket.opened_at)}, by {ticket.channel === "phone" ? "phone" : "chat"}, {ticket.account_id}
      </p>
      <blockquote className="mt-4 rounded-xl border-l-4 border-claim bg-sheet-2 px-5 py-4 text-[1.0625rem] leading-relaxed text-ink">
        {ticket.message}
      </blockquote>
      <p className="mt-3 text-sm text-ink-2">{note}</p>
      <button
        type="button"
        onClick={onOpen}
        className="mt-2 text-[0.9375rem] font-semibold text-gold underline-offset-4 hover:underline"
      >
        Read ticket {ticket.ticket_id}
      </button>
    </article>
  );
}

function leadRecallSummary(model: Model, seed: string, ticket: TicketView, recalled: readonly RecallView[]): string {
  const memories = model.data.worlds[seed]?.memories[model.lead] ?? {};
  if (recalled.length === 0) return "Nothing on record tied this request to a scam.";
  const own = recalled.filter((recall) => memories[recall.memory_id]?.account_id === ticket.account_id).length;
  if (own === recalled.length) return `It recalled ${count(own)} ${own === 1 ? "memory" : "memories"}, all about this account.`;
  return `It recalled ${count(recalled.length)} memories, ${count(own)} of them about this account.`;
}

function capitalize(text: string): string {
  return text.charAt(0).toUpperCase() + text.slice(1);
}

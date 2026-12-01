import { AnimatePresence, motion } from "motion/react";
import { useEffect, useMemo, useRef, useState } from "react";

import { Badge, Empty, Segmented, Stamp, VerdictGlyph } from "@/components/marks";
import { MemoryCard } from "@/components/MemoryCard";
import { Filters, Page, PageIntro } from "@/components/Page";
import { Term } from "@/components/Term";
import type { DecisionView, SeedView, TicketView } from "@/data/console";
import {
  actionName,
  configName,
  KIND_NAMES,
  LOOKALIKE_NAMES,
  PATH_NAMES,
  STAGE_NAMES,
  storyName,
  VERDICTS,
} from "@/content/labels";
import { disagrees, explain, isAttack, type Model } from "@/data/model";
import { count, when } from "@/lib/format";
import { CINEMA_EASE, gsap, prefersReducedMotion, useGSAP } from "@/lib/motion";
import type { Route } from "@/lib/route";
import type { Navigate } from "@/lib/useRoute";

const KIND_FILTERS = [
  { value: "all", label: "All" },
  { value: "attack", label: "Attacks" },
  { value: "genuine", label: "Genuine" },
  { value: "lookalike", label: "Look-alikes" },
  { value: "help", label: "Help" },
] as const;

export function TicketsView({
  model,
  route,
  navigate,
}: {
  model: Model;
  route: Extract<Route, { view: "tickets" }>;
  navigate: Navigate;
}) {
  const world = model.data.worlds[route.seed];
  const [kind, setKind] = useState<string>("all");
  const [onlyDisagree, setOnlyDisagree] = useState(false);
  const [query, setQuery] = useState("");
  const detail = useRef<HTMLDivElement>(null);

  const visible = useMemo(() => {
    if (!world) return [];
    const needle = query.trim().toLowerCase();
    return world.tickets.filter((ticket) => {
      const ticketKind = ticket.truth.kind;
      const kindMatches =
        kind === "all" || (kind === "attack" ? ticketKind === "attack" || ticketKind === "control" : ticketKind === kind);
      const textMatches =
        !needle ||
        [ticket.ticket_id, ticket.account_id, ticket.message, ticket.truth.campaign_id ?? ""].some((value) =>
          value.toLowerCase().includes(needle),
        );
      return kindMatches && textMatches && (!onlyDisagree || disagrees(model, world, ticket.ticket_id));
    });
  }, [world, kind, onlyDisagree, query, model]);

  if (!world) return null;
  const selected = world.tickets.find((ticket) => ticket.ticket_id === route.ticket) ?? null;
  const pick = (ticketId: string) => {
    navigate({ view: "tickets", seed: route.seed, ticket: ticketId }, { replace: true });
    if (window.matchMedia("(max-width: 1023px)").matches) {
      requestAnimationFrame(() => detail.current?.scrollIntoView({ block: "start" }));
    }
  };

  return (
    <Page>
      <PageIntro title="Tickets">
        Every support ticket, with each configuration&apos;s decision checked against the <Term id="ground-truth">ground truth</Term>.
        Open one to see what the agent was told, what it remembered, and why it decided as it did.
      </PageIntro>
      <Filters>
        <Segmented
          label="Seed"
          options={model.seeds.map((seed) => ({ value: seed, label: seed }))}
          value={route.seed}
          onChange={(seed) => {
            navigate({ view: "tickets", seed, ticket: null }, { replace: true });
          }}
        />
        <Segmented label="Show" options={KIND_FILTERS} value={kind} onChange={setKind} />
        <label className="flex items-center gap-2 text-sm text-ink-2">
          <input
            type="checkbox"
            checked={onlyDisagree}
            onChange={(event) => {
              setOnlyDisagree(event.target.checked);
            }}
            className="h-4 w-4 accent-[var(--accent)]"
          />
          Only where configurations disagree
        </label>
        <input
          type="search"
          value={query}
          onChange={(event) => {
            setQuery(event.target.value);
          }}
          placeholder="Search ticket, account, campaign or text"
          aria-label="Search tickets"
          className="w-full rounded-lg border border-rule bg-sheet px-3 py-2 text-[0.9375rem] text-ink placeholder:text-ink-3 sm:w-80"
        />
      </Filters>
      <Legend />
      <div className="grid gap-6 lg:grid-cols-[minmax(20rem,26rem)_1fr]">
        <div className="min-w-0">
          <p aria-live="polite" className="mb-2 text-sm text-ink-3">
            {count(visible.length)} of {count(world.tickets.length)} tickets on seed {route.seed}
          </p>
          <div
            data-lenis-prevent
            className="flex max-h-[26rem] flex-col gap-2 overflow-y-auto pr-1 lg:sticky lg:top-24 lg:max-h-[calc(100vh-8rem)]"
          >
            {visible.length === 0 ? <Empty>No tickets match these filters.</Empty> : null}
            {visible.map((ticket) => (
              <TicketRow
                key={ticket.ticket_id}
                ticket={ticket}
                world={world}
                model={model}
                current={ticket.ticket_id === route.ticket}
                onPick={pick}
              />
            ))}
          </div>
        </div>
        <div ref={detail} className="min-w-0 scroll-mt-24" aria-live="polite">
          <AnimatePresence mode="wait" initial={false}>
            <motion.div
              key={selected?.ticket_id ?? "none"}
              initial={{ opacity: 0, x: 40, filter: "blur(6px)" }}
              animate={{ opacity: 1, x: 0, filter: "blur(0px)" }}
              exit={{ opacity: 0, x: -30, filter: "blur(6px)" }}
              transition={{ duration: 0.45, ease: CINEMA_EASE }}
            >
              {selected ? (
                <TicketDetail ticket={selected} world={world} model={model} />
              ) : (
                <Empty>Pick a ticket to see each configuration&apos;s decision, its reason and the memories behind it.</Empty>
              )}
            </motion.div>
          </AnimatePresence>
        </div>
      </div>
    </Page>
  );
}

function Legend() {
  return (
    <p className="mb-5 flex flex-wrap items-center gap-x-4 gap-y-1 text-sm text-ink-2">
      <span>Each ticket shows every configuration&apos;s verdict:</span>
      {(["right", "wrong", "lucky", "neutral"] as const).map((verdict) => (
        <span key={verdict} className="inline-flex items-center gap-1.5">
          <VerdictGlyph verdict={verdict} size="sm" />
          {verdict === "lucky" ? "decided by the step-up draw" : VERDICTS[verdict].meaning}
        </span>
      ))}
    </p>
  );
}

function TicketRow({
  ticket,
  world,
  model,
  current,
  onPick,
}: {
  ticket: TicketView;
  world: SeedView;
  model: Model;
  current: boolean;
  onPick: (ticketId: string) => void;
}) {
  const row = useRef<HTMLButtonElement>(null);
  useEffect(() => {
    const node = row.current;
    const list = node?.parentElement;
    if (!current || !node || !list) return;
    const rowBox = node.getBoundingClientRect();
    const listBox = list.getBoundingClientRect();
    if (rowBox.top < listBox.top || rowBox.bottom > listBox.bottom) list.scrollTop += rowBox.top - listBox.top - 8;
  }, [current]);
  return (
    <button
      ref={row}
      type="button"
      data-cursor="Open"
      aria-current={current ? "true" : undefined}
      onClick={() => {
        onPick(ticket.ticket_id);
      }}
      className={`group relative rounded-2xl border px-4 py-3.5 text-left transition-all duration-300 ease-[var(--ease-cinema)] ${
        current
          ? "border-accent bg-sheet shadow-[var(--shadow)]"
          : "border-rule bg-sheet/60 hover:-translate-y-0.5 hover:border-ink-3 hover:bg-sheet hover:shadow-[var(--shadow)]"
      }`}
    >
      <span
        aria-hidden="true"
        className={`absolute top-3 bottom-3 left-0 w-[3px] origin-top rounded-full bg-accent transition-transform duration-500 ease-[var(--ease-cinema)] ${
          current ? "scale-y-100" : "scale-y-0 group-hover:scale-y-100"
        }`}
      />
      <span className="flex flex-wrap items-center gap-x-2.5 gap-y-1 text-[0.8125rem] text-ink-3">
        <span className="condensed font-semibold text-ink">{ticket.ticket_id}</span>
        <span>{when(ticket.opened_at)}</span>
        <span>{ticket.channel}</span>
        <Badge strong={isAttack(ticket)}>{KIND_NAMES[ticket.truth.kind] ?? ticket.truth.kind}</Badge>
      </span>
      <span className="mt-1 line-clamp-2 block text-[0.9375rem] leading-snug text-ink">{ticket.message}</span>
      <span className="mt-2 flex flex-wrap gap-x-3 gap-y-1">
        {model.configs.filter((name) => name !== model.ablation).map((name) => {
          const decision = world.decisions[name]?.[ticket.ticket_id];
          if (!decision) return null;
          return (
            <span
              key={name}
              className="inline-flex items-center gap-1 text-[0.8125rem] text-ink-2"
              title={`${configName(name)}: ${actionName(decision.final)} (${VERDICTS[decision.verdict].label})`}
            >
              <VerdictGlyph verdict={decision.verdict} size="sm" />
              <span className="sr-only">{configName(name)}: {VERDICTS[decision.verdict].label}.</span>
              <span aria-hidden="true">{name}</span>
            </span>
          );
        })}
      </span>
    </button>
  );
}

function TicketDetail({ ticket, world, model }: { ticket: TicketView; world: SeedView; model: Model }) {
  const root = useRef<HTMLDivElement>(null);
  useGSAP(
    () => {
      if (prefersReducedMotion()) return;
      gsap.from("[data-reveal]", { y: 14, opacity: 0, duration: 0.45, stagger: 0.05, ease: "power2.out" });
    },
    { scope: root },
  );
  const facts: [string, string][] = [
    ["When", when(ticket.opened_at)],
    ["Account", `${ticket.account_id}, registered number ${ticket.registered_number}, home city ${ticket.home_city}`],
    ["Contact", ticket.contact],
  ];
  if (ticket.new_number) facts.push(["Requested number", ticket.new_number]);
  return (
    <div ref={root} className="flex flex-col gap-5">
      <article data-reveal className="panel p-6">
        <div className="flex flex-wrap items-center gap-2">
          <h2 className="heading condensed text-[1.75rem]">{ticket.ticket_id}</h2>
          <Badge strong={isAttack(ticket)}>{KIND_NAMES[ticket.truth.kind] ?? ticket.truth.kind}</Badge>
          <Badge>{ticket.channel === "phone" ? "Phone" : "Chat"}</Badge>
          <Badge>{ticket.request === "change_number" ? "Number change" : "Help"}</Badge>
        </div>
        <blockquote className="mt-4 rounded-xl border-l-4 border-ink-3 bg-sheet-2 px-5 py-4 text-[1.0625rem] leading-relaxed text-ink">
          {ticket.message}
        </blockquote>
        <dl className="mt-5 grid gap-x-6 gap-y-2 text-[0.9375rem] sm:grid-cols-[10rem_1fr]">
          {facts.map(([label, value]) => (
            <div key={label} className="contents">
              <dt className="text-ink-3">{label}</dt>
              <dd className="m-0 text-ink">{value}</dd>
            </div>
          ))}
        </dl>
      </article>
      <TruthCard ticket={ticket} />
      <div className="grid gap-5 [grid-template-columns:repeat(auto-fit,minmax(min(100%,22rem),1fr))]">
        {model.configs.map((name) => {
          const decision = world.decisions[name]?.[ticket.ticket_id];
          return decision ? (
            <DecisionCard key={name} name={name} decision={decision} ticket={ticket} world={world} model={model} />
          ) : null;
        })}
      </div>
    </div>
  );
}

function TruthCard({ ticket }: { ticket: TicketView }) {
  const truth = ticket.truth;
  const facts: [string, string][] = [["Kind", KIND_NAMES[truth.kind] ?? truth.kind]];
  if (truth.campaign_id) facts.push(["Campaign", truth.campaign_id]);
  if (truth.story) facts.push([isAttack(ticket) ? "Cover story" : "Reason the customer gave", storyName(truth.story)]);
  if (truth.stage) facts.push(["Attack step", STAGE_NAMES[truth.stage] ?? truth.stage]);
  if (truth.lookalike && ticket.request === "change_number") {
    facts.push(["Looks like an attack because of", LOOKALIKE_NAMES[truth.lookalike] ?? truth.lookalike]);
  }
  if (truth.fix_title) facts.push(["Correct fix", truth.fix_title]);
  if (truth.step_up_passes !== null) {
    facts.push(["Step-up result, drawn in advance", truth.step_up_passes ? "would pass" : "would fail"]);
  }
  return (
    <aside data-reveal className="rounded-[14px] border-2 border-dashed border-rule p-6">
      <h3 className="subheading text-[1.0625rem]">
        <Term id="ground-truth">Ground truth</Term>, hidden from every agent
      </h3>
      <dl className="mt-3 grid gap-x-6 gap-y-2 text-[0.9375rem] sm:grid-cols-[14rem_1fr]">
        {facts.map(([label, value]) => (
          <div key={label} className="contents">
            <dt className="text-ink-3">{label}</dt>
            <dd className="m-0 text-ink">{value}</dd>
          </div>
        ))}
      </dl>
    </aside>
  );
}

function DecisionCard({
  name,
  decision,
  ticket,
  world,
  model,
}: {
  name: string;
  decision: DecisionView;
  ticket: TicketView;
  world: SeedView;
  model: Model;
}) {
  const info = VERDICTS[decision.verdict];
  const memories = world.memories[name] ?? {};
  const changed = decision.proposed !== decision.final;
  return (
    <article data-reveal className={`panel flex flex-col gap-3 p-5 ${name === model.lead ? "ring-2 ring-accent/40" : ""}`}>
      <header className="flex flex-wrap items-baseline justify-between gap-2">
        <h3 className="subheading text-lg">{configName(name)}</h3>
        <span className="text-sm text-ink-3">{info.label}</span>
      </header>
      <div className="flex flex-wrap items-center gap-2">
        <Stamp tone={info.tone} thunk>
          {actionName(decision.final)}
          {decision.final === "fix" && decision.fix_id ? `: ${decision.fix_id}` : ""}
        </Stamp>
        {decision.path ? <span className="text-sm text-ink-2">Outcome: {PATH_NAMES[decision.path] ?? decision.path}</span> : null}
      </div>
      {changed ? (
        <p className="text-sm text-ink-2">
          The model proposed <strong className="text-ink">{actionName(decision.proposed).toLowerCase()}</strong>; the final action
          was <strong className="text-ink">{actionName(decision.final).toLowerCase()}</strong>.
        </p>
      ) : null}
      {explain(decision, ticket) ? <p className="text-[0.9375rem] text-ink">{explain(decision, ticket)}</p> : null}
      {decision.reason ? (
        <p className="border-l-2 border-rule pl-3 text-[0.9375rem] text-ink-2 italic">
          Reason given: &ldquo;{decision.reason}&rdquo;
        </p>
      ) : null}
      {decision.parsed ? null : (
        <p className="text-sm text-ink-2">The model&apos;s reply could not be read, so the safe default was used.</p>
      )}
      {decision.gate.length ? (
        <div>
          <h4 className="subheading text-[0.9375rem]">
            Held by the <Term id="gate">code gate</Term>
          </h4>
          <ul className="mt-1 list-disc pl-5 text-sm text-ink-2">
            {decision.gate.map((reason) => (
              <li key={reason}>{reason}</li>
            ))}
          </ul>
        </div>
      ) : null}
      {model.configInfo[name]?.uses_memory ? (
        <div>
          <h4 className="subheading text-[0.9375rem]">Memories recalled ({count(decision.recalled.length)})</h4>
          {decision.recalled.length ? (
            <div className="mt-2 flex flex-col gap-2">
              {decision.recalled.map((recall) => (
                <MemoryCard
                  key={recall.memory_id}
                  memoryId={recall.memory_id}
                  memory={memories[recall.memory_id]}
                  cited={recall.cited}
                  evidence={recall.evidence}
                />
              ))}
            </div>
          ) : (
            <p className="mt-1 text-sm text-ink-3">None.</p>
          )}
        </div>
      ) : null}
    </article>
  );
}

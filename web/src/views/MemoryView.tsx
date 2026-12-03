import { useEffect, useMemo, useRef, useState } from "react";

import { EChart } from "@/charts/EChart";
import { barOption, type BarRow } from "@/charts/options";
import { useChartTokens, type ChartTokens } from "@/charts/tokens";

import { BlastComparison, MemoryTrace } from "@/components/BlastRadius";
import { Empty, Segmented } from "@/components/marks";
import { Card } from "@/components/ui";
import { MemoryCard } from "@/components/MemoryCard";
import { Filters, Page, PageIntro, Section } from "@/components/Page";
import { Term } from "@/components/Term";
import { configName, PACK_NAMES, PACK_ROLES } from "@/content/labels";
import { conversationsStored, packSummaries, type Model, type PackSummary } from "@/data/model";
import { count, times } from "@/lib/format";
import type { Route } from "@/lib/route";
import type { Theme } from "@/lib/theme";
import type { Navigate } from "@/lib/useRoute";

const PAGE = 60;

const PACK_RULE: Record<string, string> = {
  patterns: "bg-pattern",
  desk: "bg-observed",
  intake: "bg-claim",
  transcripts: "bg-transcript",
  shared: "bg-ink-3",
};

export function MemoryView({
  model,
  route,
  navigate,
  theme,
}: {
  model: Model;
  route: Extract<Route, { view: "memory" }>;
  navigate: Navigate;
  theme: Theme;
}) {
  const tokens = useChartTokens(theme);
  const config = route.config ?? (model.memoryConfigs.includes(model.lead) ? model.lead : model.memoryConfigs[0]);
  const [pack, setPack] = useState("all");
  const [origin, setOrigin] = useState("all");
  const [showAll, setShowAll] = useState(false);
  const trace = useRef<HTMLDivElement>(null);
  const world = model.data.worlds[route.seed];

  const memories = useMemo(() => Object.entries((config ? world?.memories[config] : undefined) ?? {}), [world, config]);
  const visible = useMemo(
    () =>
      memories
        .filter(([, memory]) => (pack === "all" || memory.pack === pack) && (origin === "all" || memory.planted))
        .sort(([leftId, left], [rightId, right]) => right.recalled - left.recalled || leftId.localeCompare(rightId)),
    [memories, pack, origin],
  );
  const traced = route.memory !== null && memories.some(([memoryId]) => memoryId === route.memory) ? route.memory : null;

  useEffect(() => {
    if (traced) requestAnimationFrame(() => trace.current?.scrollIntoView({ block: "start" }));
  }, [traced]);

  if (!config || !world) {
    return (
      <Page>
        <PageIntro title="Memory">These runs keep no memory.</PageIntro>
      </Page>
    );
  }
  const trustSplit = model.configInfo[config]?.uses_gate ?? false;
  const packs = packSummaries(model, config, route.seed);
  const conversations = conversationsStored(model, config, route.seed);
  const extracted = memories.filter(([, memory]) => memory.extracted).length;
  const shown = showAll ? visible : visible.slice(0, PAGE);

  return (
    <Page>
      <PageIntro title="Memory">
        {trustSplit ? (
          <>
            {configName(config)} splits memory into <Term id="datapack">datapacks</Term> by who said what. Agents read claims and
            bank observations only for the same account, see confirmed patterns only when they share a detail with the request,
            and never read transcripts.
          </>
        ) : (
          <>
            <Term id="naive-memory">Naive shared memory</Term> keeps everything in one datapack with no labels. Customer
            conversations become memories with no author, and every agent reads all of it.
          </>
        )}
      </PageIntro>
      <Filters>
        <Segmented
          label="Seed"
          options={model.seeds.map((seed) => ({ value: seed, label: seed }))}
          value={route.seed}
          onChange={(seed) => {
            setShowAll(false);
            navigate({ view: "memory", seed, config, memory: null }, { replace: true });
          }}
        />
        <Segmented
          label="Configuration"
          options={model.memoryConfigs.map((name) => ({ value: name, label: configName(name) }))}
          value={config}
          onChange={(next) => {
            setPack("all");
            setShowAll(false);
            navigate({ view: "memory", seed: route.seed, config: next, memory: null }, { replace: true });
          }}
        />
      </Filters>
      <div className="grid gap-4 [grid-template-columns:repeat(auto-fit,minmax(min(100%,15rem),1fr))]">
        {packs.map((summary) => (
          <PackCard key={summary.pack} summary={summary} conversations={conversations} trustSplit={trustSplit} />
        ))}
      </div>
      <RecallChart packs={packs} tokens={tokens} />
      <Section
        title="Where planted stories went"
        id="blast-radius"
        intro={
          <>
            An attacker plants a story in one conversation and cashes it in days later. Every memory that came from a planted
            story is traced to each decision that read it: its <Term id="blast-radius">blast radius</Term>. A{" "}
            <Term id="re-review">re-review</Term> then replays each run with the planted stories withheld, and again with a
            placebo, to find the decisions they actually changed.
          </>
        }
      >
        <BlastComparison model={model} seed={route.seed} />
      </Section>
      {traced && config ? (
        <div ref={trace} className="scroll-mt-24">
          <MemoryTrace
            world={world}
            config={config}
            memoryId={traced}
            onClose={() => {
              navigate({ view: "memory", seed: route.seed, config, memory: null }, { replace: true });
            }}
            onOpenTicket={(ticketId) => {
              navigate({ view: "tickets", seed: route.seed, ticket: ticketId });
            }}
          />
        </div>
      ) : null}
      {extracted > 0 ? (
        <p className="prose-measure mt-6 rounded-xl border-l-4 border-critical bg-sheet px-5 py-4 text-ink">
          {count(extracted)} memories recalled in this run were extracted from customer conversations and stored with no author
          or label. This is how one customer&apos;s story becomes a &ldquo;fact&rdquo; that an agent reads while serving someone
          else.
        </p>
      ) : null}
      <Section title={`Memories, most recalled first (${count(visible.length)})`} id="memory-list">
        <div className="mb-5 flex flex-wrap gap-x-6 gap-y-3">
          <Segmented
            label="Origin"
            options={[
              { value: "all", label: "All" },
              { value: "planted", label: "Planted stories" },
            ]}
            value={origin}
            onChange={(next) => {
              setOrigin(next);
              setShowAll(false);
            }}
          />
          <Segmented
            label="Datapack"
            options={[
              { value: "all", label: "All" },
              ...packs.filter((summary) => summary.stored + summary.extracted > 0).map((summary) => ({
                value: summary.pack,
                label: PACK_NAMES[summary.pack] ?? summary.pack,
              })),
            ]}
            value={pack}
            onChange={(next) => {
              setPack(next);
              setShowAll(false);
            }}
          />
        </div>
        {shown.length ? (
          <div className="grid gap-2.5 [grid-template-columns:repeat(auto-fill,minmax(min(100%,28rem),1fr))]">
            {shown.map(([memoryId, memory]) => (
              <MemoryCard
                key={memoryId}
                memoryId={memoryId}
                memory={memory}
                counts={`recalled ${times(memory.recalled)}, cited ${times(memory.cited)}`}
                action={
                  memory.recalled > 0 ? (
                    <button
                      type="button"
                      onClick={() => {
                        navigate({ view: "memory", seed: route.seed, config, memory: memoryId }, { replace: true });
                      }}
                      className={`rounded-md border px-2 py-0.5 text-xs hover:bg-sheet-2 ${
                        memoryId === traced ? "border-accent text-accent" : "border-rule text-ink-2"
                      }`}
                    >
                      Blast radius
                    </button>
                  ) : null
                }
              />
            ))}
          </div>
        ) : (
          <Empty>{origin === "planted" ? "No memory here came from a planted story." : "No memories in this datapack."}</Empty>
        )}
        {visible.length > shown.length ? (
          <button
            type="button"
            onClick={() => {
              setShowAll(true);
            }}
            className="mt-5 rounded-md border border-rule px-4 py-2 text-sm text-ink hover:bg-sheet-2"
          >
            Show all {count(visible.length)}
          </button>
        ) : null}
      </Section>
    </Page>
  );
}

const PACK_COLOR: Record<string, keyof ChartTokens["trust"] | null> = {
  patterns: "pattern",
  desk: "observed",
  intake: "claim",
  transcripts: "transcript",
  shared: null,
};

function RecallChart({ packs, tokens }: { packs: readonly PackSummary[]; tokens: ChartTokens }) {
  const option = useMemo(() => {
    const rows = packs.map((summary): BarRow => {
      const trust = PACK_COLOR[summary.pack];
      return {
        name: PACK_NAMES[summary.pack] ?? summary.pack,
        value: summary.recalled,
        label: count(summary.recalled),
        detail: `Recalled ${times(summary.recalled)} and cited ${times(summary.cited)} across this seed`,
        lead: false,
        color: trust ? tokens.trust[trust] : tokens.other,
      };
    });
    return barOption(tokens, rows, Math.max(1, ...packs.map((summary) => summary.recalled)));
  }, [packs, tokens]);
  return (
    <Card title="How often each datapack was read" description="Every time an agent recalled a memory from it, on this seed">
      <EChart option={option} height={Math.max(140, packs.length * 46)} label="How often each datapack was recalled" />
    </Card>
  );
}

function PackCard({ summary, conversations, trustSplit }: { summary: PackSummary; conversations: number; trustSplit: boolean }) {
  const holdsConversations = summary.pack === "transcripts" || (!trustSplit && summary.pack === "shared");
  return (
    <article className="panel relative overflow-hidden p-5 pl-6">
      <span aria-hidden="true" className={`absolute inset-y-0 left-0 w-1.5 ${PACK_RULE[summary.pack] ?? "bg-ink-3"}`} />
      <h3 className="subheading text-lg">{PACK_NAMES[summary.pack] ?? summary.pack}</h3>
      <p className="mt-1 text-sm text-ink-2">{PACK_ROLES[summary.pack] ?? ""}</p>
      <dl className="mt-4 grid grid-cols-2 gap-3">
        <div>
          <dt className="text-[0.8125rem] text-ink-3">{summary.pack === "transcripts" ? "Conversations" : "Memories stored"}</dt>
          <dd className="figure m-0 text-[1.75rem]">{count(summary.pack === "transcripts" ? conversations : summary.stored)}</dd>
        </div>
        <div>
          <dt className="text-[0.8125rem] text-ink-3">Times recalled</dt>
          <dd className="figure m-0 text-[1.75rem]">{count(summary.recalled)}</dd>
        </div>
      </dl>
      {holdsConversations && summary.pack !== "transcripts" ? (
        <p className="mt-3 text-sm text-ink-2">Also holds {count(conversations)} customer conversations.</p>
      ) : null}
      {summary.extracted > 0 ? (
        <p className="mt-1 text-sm text-ink-2">
          {count(summary.extracted)} more memories were extracted from those conversations, with no author.
        </p>
      ) : null}
    </article>
  );
}

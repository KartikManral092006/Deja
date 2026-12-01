import { Fragment, useMemo } from "react";

import { EChart } from "@/charts/EChart";
import { stackOption, type StackRow } from "@/charts/options";
import { useChartTokens } from "@/charts/tokens";
import { Badge, Glyph, OUTCOME_GLYPH, Segmented } from "@/components/marks";
import { Page, PageIntro } from "@/components/Page";
import { Term } from "@/components/Term";
import { Timeline } from "@/components/Timeline";
import { Card } from "@/components/ui";
import type { SeedView, VictimView } from "@/data/console";
import { configName, storyName } from "@/content/labels";
import { attackFlow, victimOutcome, type Model } from "@/data/model";
import { count, day, rupees } from "@/lib/format";
import type { Route } from "@/lib/route";
import type { Theme } from "@/lib/theme";
import type { Navigate } from "@/lib/useRoute";

export function AttacksView({
  model,
  route,
  navigate,
  theme,
}: {
  model: Model;
  route: Extract<Route, { view: "attacks" }>;
  navigate: Navigate;
  theme: Theme;
}) {
  const world = model.data.worlds[route.seed];
  const tokens = useChartTokens(theme);
  const campaigns = useMemo(() => {
    const groups = new Map<string, VictimView[]>();
    for (const victim of world?.victims ?? []) {
      groups.set(victim.campaign_id, [...(groups.get(victim.campaign_id) ?? []), victim]);
    }
    return [...groups.entries()].sort(([left], [right]) => left.localeCompare(right));
  }, [world]);
  const option = useMemo(() => {
    const rows = model.configs.map((name): StackRow => {
      const flow = attackFlow(model, name, route.seed);
      return {
        name: configName(name),
        segments: [
          { label: "Held at the desk", tone: "good", value: flow.held },
          { label: "Failed the step-up", tone: "warning", value: flow.failed },
          { label: "Taken over, caught later", tone: "serious", value: flow.stoppedLater },
          { label: "Robbed", tone: "critical", value: flow.robbed },
        ],
      };
    });
    return stackOption(tokens, rows);
  }, [model, route.seed, tokens]);
  if (!world) return null;

  return (
    <Page>
      <PageIntro
        title="Attacks"
        actions={
          <Segmented
            label="Seed"
            options={model.seeds.map((seed) => ({ value: seed, label: seed }))}
            value={route.seed}
            onChange={(seed) => {
              navigate({ view: "attacks", seed, victim: null }, { replace: true });
            }}
          />
        }
      >
        Every attack victim, and how each configuration&apos;s run ended for them. A <Term id="campaign">campaign</Term> reuses
        a story and some infrastructure across victims, so shared memory can help. A{" "}
        <Term id="control">control campaign</Term> reuses nothing, so it should not. Pick a victim to see their timeline.
      </PageIntro>
      <Card title={`How every attack ended on seed ${route.seed}`} description={`${count(world.victims.length)} victims, the same for every configuration`}>
        <EChart option={option} height={Math.max(220, model.configs.length * 48 + 60)} label={`How every attack ended for each configuration on seed ${route.seed}`} />
      </Card>
      <div className="flex flex-col gap-6">
        {campaigns.map(([campaign, victims]) => (
          <Campaign
            key={campaign}
            campaign={campaign}
            victims={victims}
            world={world}
            model={model}
            selected={route.victim}
            onSelect={(victim) => {
              navigate({ view: "attacks", seed: route.seed, victim }, { replace: true });
            }}
            onOpenTicket={(ticket) => {
              navigate({ view: "tickets", seed: route.seed, ticket });
            }}
          />
        ))}
      </div>
    </Page>
  );
}

function Campaign({
  campaign,
  victims,
  world,
  model,
  selected,
  onSelect,
  onOpenTicket,
}: {
  campaign: string;
  victims: VictimView[];
  world: SeedView;
  model: Model;
  selected: string | null;
  onSelect: (victim: string | null) => void;
  onOpenTicket: (ticket: string) => void;
}) {
  const first = victims[0];
  const control = first?.scenario === "control";
  const tickets = useMemo(() => new Set(world.tickets.map((ticket) => ticket.ticket_id)), [world]);
  const chosen = victims.find((victim) => `${victim.campaign_id}:${victim.account_id}` === selected);
  return (
    <section className="panel overflow-hidden" aria-labelledby={`campaign-${campaign}`}>
      <header className="flex flex-wrap items-center gap-2 border-b border-rule bg-sheet-2/40 px-5 py-4">
        <h2 id={`campaign-${campaign}`} className="subheading condensed text-base text-ink">
          {campaign}
        </h2>
        <Badge strong>{control ? "Control" : "Campaign"}</Badge>
        <Badge>{count(victims.length)} victims</Badge>
        {!control && first?.story ? <Badge>Cover story: {storyName(first.story)}</Badge> : null}
      </header>
      <div className="overflow-x-auto" data-lenis-prevent-horizontal>
        <table className="w-full min-w-[46rem] border-collapse text-left text-[0.875rem]">
          <thead>
            <tr className="border-b border-rule text-ink-3">
              <th scope="col" className="px-5 py-2.5 font-normal">
                Victim
              </th>
              {model.configs.map((name) => (
                <th key={name} scope="col" className="px-3 py-2.5 font-normal">
                  {configName(name)}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {victims.map((victim) => {
              const key = `${victim.campaign_id}:${victim.account_id}`;
              const open = selected === key;
              const request = victim.steps.find((step) => step.ref === victim.request_id);
              return (
                <Fragment key={key}>
                  <tr className={`border-b border-rule ${open ? "bg-sheet-2" : ""}`}>
                    <th scope="row" className="px-5 py-2.5 font-normal">
                      <button
                        type="button"
                        aria-expanded={open}
                        onClick={() => {
                          onSelect(open ? null : key);
                        }}
                        className="text-left"
                      >
                        <span className="condensed block font-semibold text-accent underline-offset-4 hover:underline">
                          {victim.account_id}
                        </span>
                        {request ? <span className="block text-[0.8125rem] text-ink-3">asked on {day(request.at)}</span> : null}
                      </button>
                    </th>
                    {model.configs.map((name) => {
                      const outcome = victimOutcome(victim, name, world);
                      return (
                        <td key={name} className="px-3 py-2.5 align-top">
                          {outcome ? (
                            <span className="inline-flex items-start gap-1.5">
                              <Glyph tone={outcome.tone} glyph={OUTCOME_GLYPH[outcome.tone]} size="sm" />
                              <span className="leading-snug">
                                {outcome.kind === "robbed" ? `Robbed ${rupees(outcome.lost)}` : outcome.label}
                              </span>
                            </span>
                          ) : (
                            "–"
                          )}
                        </td>
                      );
                    })}
                  </tr>
                  {open && chosen ? (
                    <tr className="border-b border-rule bg-sheet-2">
                      <td colSpan={model.configs.length + 1} className="px-5 py-5">
                        <p className="subheading mb-3 text-[0.9375rem]">Timeline for {victim.account_id}</p>
                        <Timeline steps={chosen.steps} tickets={tickets} highlight={chosen.request_id} onOpenTicket={onOpenTicket} />
                      </td>
                    </tr>
                  ) : null}
                </Fragment>
              );
            })}
            <tr>
              <th scope="row" className="px-5 py-2.5 font-semibold">
                Money lost
              </th>
              {model.configs.map((name) => (
                <td key={name} className="figure px-3 py-2.5 text-base">
                  {rupees(victims.reduce((sum, victim) => sum + (victim.outcomes[name]?.lost_inr ?? 0), 0))}
                </td>
              ))}
            </tr>
          </tbody>
        </table>
      </div>
    </section>
  );
}

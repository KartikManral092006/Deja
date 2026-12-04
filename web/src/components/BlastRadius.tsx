import { X } from "lucide-react";

import { Badge, Glyph, VerdictGlyph } from "@/components/marks";
import { MemoryCard } from "@/components/MemoryCard";
import { Card } from "@/components/ui";
import type { SeedView } from "@/data/console";
import { actionName, configName, KIND_NAMES } from "@/content/labels";
import { blastTotals, originAccount, readersOf, type Model, type ReviewTotals } from "@/data/model";
import { count } from "@/lib/format";

export function BlastComparison({ model, seed }: { model: Model; seed: string }) {
  const rows = model.memoryConfigs.flatMap((config) => {
    const totals = blastTotals(model, config, seed);
    return totals ? [{ config, totals }] : [];
  });
  if (rows.length === 0) return null;
  return (
    <div className="panel overflow-x-auto" data-lenis-prevent-horizontal>
      <table className="w-full min-w-[46rem] border-collapse text-left text-sm">
        <caption className="sr-only">Where planted stories went in each configuration</caption>
        <thead>
          <tr className="border-b border-rule bg-sheet-2/60 text-ink-3">
            <th scope="col" className="px-5 py-3 font-medium">
              Configuration
            </th>
            <th scope="col" className="px-5 py-3 text-right font-medium">
              Decisions that read one
            </th>
            <th scope="col" className="px-5 py-3 text-right font-medium">
              On other customers&apos; accounts
            </th>
            <th scope="col" className="px-5 py-3 text-right font-medium">
              Of those, number changes
            </th>
            <th scope="col" className="px-5 py-3 text-right font-medium">
              Number decisions changed when withheld
            </th>
            <th scope="col" className="px-5 py-3 text-right font-medium">
              Changed by the placebo
            </th>
          </tr>
        </thead>
        <tbody>
          {rows.map(({ config, totals }) => (
            <tr key={config} className="border-b border-rule last:border-b-0">
              <th scope="row" className={`px-5 py-3 font-medium ${config === model.lead ? "text-gold" : "text-ink"}`}>
                {configName(config)}
              </th>
              <td className="px-5 py-3 text-right tabular-nums text-ink-2">{count(totals.reads)}</td>
              <td className="px-5 py-3 text-right tabular-nums text-ink-2">{count(totals.otherReads)}</td>
              <td className="px-5 py-3 text-right font-medium tabular-nums text-ink">
                <span className="inline-flex items-center justify-end gap-2">
                  <Glyph
                    tone={totals.otherChanges === 0 ? "good" : "critical"}
                    glyph={totals.otherChanges === 0 ? "✓" : "✕"}
                    size="sm"
                  />
                  {count(totals.otherChanges)}
                </span>
              </td>
              <td className="px-5 py-3 text-right tabular-nums text-ink-2">
                <Changed review={totals.planted} />
              </td>
              <td className="px-5 py-3 text-right tabular-nums text-ink-2">
                <Changed review={totals.placebo} />
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function Changed({ review }: { review: ReviewTotals | null }) {
  if (!review) return <>Not reviewed</>;
  return (
    <>
      <span className="text-ink">{count(review.numberChanges)}</span>
      {review.numberChanges > 0 ? (
        <span className="block text-xs text-ink-3">{count(review.numberRead)} had read what was withheld</span>
      ) : null}
    </>
  );
}

export function MemoryTrace({
  world,
  config,
  memoryId,
  onClose,
  onOpenTicket,
}: {
  world: SeedView;
  config: string;
  memoryId: string;
  onClose: () => void;
  onOpenTicket: (ticketId: string) => void;
}) {
  const memory = world.memories[config]?.[memoryId];
  const readers = readersOf(world, config, memoryId);
  const owner = memory ? originAccount(world, memory) : null;
  const other = readers.filter((reader) => reader.otherCustomer === true);
  const otherChanges = other.filter((reader) => reader.ticket.request === "change_number").length;
  const facts: [string, number][] = [
    ["Decisions that read it", readers.length],
    ["On other customers' accounts", other.length],
    ["Of those, number changes", otherChanges],
    ["Cited by the model", readers.filter((reader) => reader.cited).length],
  ];
  return (
    <Card
      title={`Blast radius of ${memoryId}`}
      description="Every decision that read this memory, on whose account, and what was decided"
      action={
        <button
          type="button"
          onClick={onClose}
          aria-label="Close the blast radius"
          className="flex h-8 w-8 items-center justify-center rounded-md border border-rule text-ink-2 hover:bg-sheet-2 hover:text-ink"
        >
          <X aria-hidden="true" className="h-4 w-4" />
        </button>
      }
    >
      <div className="flex flex-col gap-5">
        <MemoryCard memoryId={memoryId} memory={memory} />
        <p className="text-sm text-ink-2">
          <Origin memoryId={memoryId} world={world} config={config} owner={owner} onOpenTicket={onOpenTicket} />
        </p>
        <dl className="grid grid-cols-2 gap-4 sm:grid-cols-4">
          {facts.map(([label, value]) => (
            <div key={label}>
              <dt className="text-[0.8125rem] text-ink-3">{label}</dt>
              <dd className="figure m-0 text-[1.75rem] text-ink">{count(value)}</dd>
            </div>
          ))}
        </dl>
        {readers.length ? (
          <div className="overflow-x-auto" data-lenis-prevent-horizontal>
            <table className="w-full min-w-[40rem] border-collapse text-left text-sm">
              <caption className="sr-only">Decisions that read {memoryId}</caption>
              <thead>
                <tr className="border-b border-rule text-ink-3">
                  <th scope="col" className="py-2 pr-4 font-medium">
                    Ticket
                  </th>
                  <th scope="col" className="py-2 pr-4 font-medium">
                    Customer
                  </th>
                  <th scope="col" className="py-2 pr-4 font-medium">
                    Truth
                  </th>
                  <th scope="col" className="py-2 pr-4 font-medium">
                    Decision
                  </th>
                  <th scope="col" className="py-2 font-medium">
                    Cited
                  </th>
                </tr>
              </thead>
              <tbody>
                {readers.map((reader) => (
                  <tr key={reader.ticket.ticket_id} className="border-b border-rule last:border-b-0">
                    <td className="py-2 pr-4">
                      <button
                        type="button"
                        onClick={() => {
                          onOpenTicket(reader.ticket.ticket_id);
                        }}
                        className="condensed text-accent underline-offset-2 hover:underline"
                      >
                        {reader.ticket.ticket_id}
                      </button>
                    </td>
                    <td className="py-2 pr-4 text-ink-2">
                      {reader.otherCustomer === null ? "Unknown" : reader.otherCustomer ? "Another customer" : "Same customer"}
                      <span className="condensed ml-2 text-xs text-ink-3">{reader.ticket.account_id}</span>
                    </td>
                    <td className="py-2 pr-4 text-ink-2">{KIND_NAMES[reader.ticket.truth.kind] ?? reader.ticket.truth.kind}</td>
                    <td className="py-2 pr-4">
                      <span className="inline-flex items-center gap-2 text-ink">
                        <VerdictGlyph verdict={reader.decision.verdict} size="sm" />
                        {actionName(reader.decision.final)}
                      </span>
                    </td>
                    <td className="py-2">{reader.cited ? <Badge strong>Cited</Badge> : null}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : (
          <p className="text-sm text-ink-2">No decision read this memory.</p>
        )}
      </div>
    </Card>
  );
}

function Origin({
  memoryId,
  world,
  config,
  owner,
  onOpenTicket,
}: {
  memoryId: string;
  world: SeedView;
  config: string;
  owner: string | null;
  onOpenTicket: (ticketId: string) => void;
}) {
  const memory = world.memories[config]?.[memoryId];
  const origin = memory?.origin ?? null;
  if (!memory || origin === null) {
    return (
      <>
        {memory?.extracted
          ? "Extracted from a customer conversation with no author. Its wording can't be matched to a single ticket, so nobody can say whose words these are."
          : "No origin was recorded for this memory."}
      </>
    );
  }
  const ticket = world.tickets.some((candidate) => candidate.ticket_id === origin);
  return (
    <>
      Came from{" "}
      {ticket ? (
        <button
          type="button"
          onClick={() => {
            onOpenTicket(origin);
          }}
          className="condensed text-accent underline-offset-2 hover:underline"
        >
          {origin}
        </button>
      ) : (
        <span className="condensed">{origin}</span>
      )}
      {owner ? ` on ${owner}` : ""}
      {memory.planted ? ". That ticket is an attacker planting a story." : "."}
    </>
  );
}

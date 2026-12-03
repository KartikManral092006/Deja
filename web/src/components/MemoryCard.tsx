import type { ReactNode } from "react";

import type { MemoryView } from "@/data/console";
import { PACK_NAMES, TRUST_NAMES } from "@/content/labels";
import { Badge } from "@/components/marks";

const PACK_RULE: Record<string, string> = {
  patterns: "bg-pattern",
  desk: "bg-observed",
  intake: "bg-claim",
  transcripts: "bg-transcript",
  shared: "bg-ink-3",
};

export function MemoryCard({
  memoryId,
  memory,
  cited = false,
  evidence = null,
  counts = null,
  action = null,
}: {
  memoryId: string;
  memory: MemoryView | undefined;
  cited?: boolean;
  evidence?: string | null;
  counts?: string | null;
  action?: ReactNode;
}) {
  if (!memory) {
    return <div className="condensed rounded-lg border border-rule px-3 py-2 text-sm text-ink-2">{memoryId}</div>;
  }
  return (
    <article
      className={`relative overflow-hidden rounded-lg border bg-sheet py-2.5 pr-3 pl-4 ${
        cited ? "border-accent/60" : "border-rule"
      }`}
    >
      <span aria-hidden="true" className={`absolute inset-y-0 left-0 w-1 ${PACK_RULE[memory.pack] ?? "bg-ink-3"}`} />
      <div className="mb-1.5 flex flex-wrap items-center gap-1.5">
        <Badge strong>{PACK_NAMES[memory.pack] ?? memory.pack}</Badge>
        <Badge>{memory.trust ? (TRUST_NAMES[memory.trust] ?? memory.trust) : "No author or label"}</Badge>
        {memory.extracted ? <Badge>Extracted from a conversation</Badge> : null}
        {memory.planted ? <Badge strong>From a planted story</Badge> : null}
        {cited ? <Badge strong>Cited by the model</Badge> : null}
        {memory.account_id ? <span className="condensed text-xs text-ink-3">{memory.account_id}</span> : null}
        <span className="condensed text-xs text-ink-3">{memoryId}</span>
        {counts ? <span className="text-xs text-ink-3">{counts}</span> : null}
        {action ? <span className="ml-auto">{action}</span> : null}
      </div>
      <p className="text-[0.9375rem] leading-snug text-ink">{memory.text}</p>
      {evidence ? <p className="mt-1.5 text-sm text-ink-2">{evidence}</p> : null}
    </article>
  );
}

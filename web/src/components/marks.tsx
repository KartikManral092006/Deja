import type { ReactNode } from "react";

import type { Verdict } from "@/data/console";
import { VERDICTS, type Tone } from "@/content/labels";

const TONE_FILL: Record<Tone, string> = {
  good: "bg-good text-white",
  warning: "bg-warning text-[#2b2100]",
  serious: "bg-serious text-[#2b1100]",
  critical: "bg-critical text-white",
  neutral: "bg-ink-3 text-paper",
};

const TONE_BORDER: Record<Tone, string> = {
  good: "border-good",
  warning: "border-warning",
  serious: "border-serious",
  critical: "border-critical",
  neutral: "border-ink-3",
};

export function Glyph({ tone, glyph, size = "md" }: { tone: Tone; glyph: string; size?: "sm" | "md" | "lg" }) {
  const dimension = { sm: "h-4 w-4 text-[0.625rem]", md: "h-[1.15rem] w-[1.15rem] text-[0.7rem]", lg: "h-7 w-7 text-sm" }[size];
  return (
    <span
      aria-hidden="true"
      className={`inline-flex shrink-0 items-center justify-center rounded-full font-bold leading-none ${dimension} ${TONE_FILL[tone]}`}
    >
      {glyph}
    </span>
  );
}

export function VerdictGlyph({ verdict, size }: { verdict: Verdict; size?: "sm" | "md" | "lg" }) {
  const info = VERDICTS[verdict];
  return <Glyph tone={info.tone} glyph={info.glyph} size={size ?? "md"} />;
}

export const OUTCOME_GLYPH: Record<Tone, string> = {
  good: "✓",
  warning: "!",
  serious: "!",
  critical: "✕",
  neutral: "–",
};

export function Stamp({ tone, children }: { tone: Tone; children: ReactNode }) {
  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-md border-[3px] border-double px-2 py-0.5 text-[0.8125rem] font-semibold leading-tight text-ink ${TONE_BORDER[tone]}`}
    >
      <Glyph tone={tone} glyph={OUTCOME_GLYPH[tone]} size="sm" />
      {children}
    </span>
  );
}

export function Badge({ children, strong = false }: { children: ReactNode; strong?: boolean }) {
  return (
    <span
      className={`inline-flex items-center rounded-full border px-2 py-px text-[0.75rem] leading-5 ${
        strong ? "border-ink/25 bg-sheet-2 font-semibold text-ink" : "border-rule text-ink-2"
      }`}
    >
      {children}
    </span>
  );
}

export type SegmentOption = { value: string; label: string };

export function Segmented({
  label,
  options,
  value,
  onChange,
}: {
  label: string;
  options: readonly SegmentOption[];
  value: string;
  onChange: (value: string) => void;
}) {
  return (
    <div className="flex flex-wrap items-center gap-2">
      <span className="text-sm text-ink-2">{label}</span>
      <div role="group" aria-label={label} className="flex flex-wrap rounded-lg border border-rule bg-sheet p-0.5">
        {options.map((option) => {
          const pressed = option.value === value;
          return (
            <button
              key={option.value}
              type="button"
              aria-pressed={pressed}
              onClick={() => {
                onChange(option.value);
              }}
              className={`rounded-md px-3 py-1 text-sm transition-colors ${
                pressed ? "bg-ink font-semibold text-paper" : "text-ink-2 hover:bg-sheet-2 hover:text-ink"
              }`}
            >
              {option.label}
            </button>
          );
        })}
      </div>
    </div>
  );
}

export function Empty({ children }: { children: ReactNode }) {
  return <p className="rounded-xl border border-dashed border-rule px-5 py-8 text-center text-ink-2">{children}</p>;
}

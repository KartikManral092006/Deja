import { motion } from "motion/react";
import { useId, type ReactNode } from "react";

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

export function Stamp({ tone, children, thunk = false }: { tone: Tone; children: ReactNode; thunk?: boolean }) {
  const className = `inline-flex items-center gap-1.5 rounded-md border-[3px] border-double px-2 py-0.5 text-[0.8125rem] font-semibold leading-tight text-ink ${TONE_BORDER[tone]}`;
  if (!thunk) {
    return (
      <span className={className}>
        <Glyph tone={tone} glyph={OUTCOME_GLYPH[tone]} size="sm" />
        {children}
      </span>
    );
  }
  return (
    <motion.span
      className={className}
      initial={{ scale: 2.1, rotate: -16, opacity: 0 }}
      whileInView={{ scale: 1, rotate: -2.5, opacity: 1 }}
      viewport={{ once: true, amount: 0.8 }}
      transition={{ type: "spring", stiffness: 520, damping: 17, mass: 0.9 }}
    >
      <Glyph tone={tone} glyph={OUTCOME_GLYPH[tone]} size="sm" />
      {children}
    </motion.span>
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
  const group = useId();
  return (
    <div className="flex flex-wrap items-center gap-2">
      <span className="text-sm text-ink-2">{label}</span>
      <div role="group" aria-label={label} className="relative isolate flex flex-wrap rounded-full border border-rule bg-sheet/80 p-1 backdrop-blur">
        {options.map((option) => {
          const pressed = option.value === value;
          return (
            <motion.button
              key={option.value}
              type="button"
              aria-pressed={pressed}
              whileTap={{ scale: 0.94 }}
              onClick={() => {
                onChange(option.value);
              }}
              className={`relative rounded-full px-3.5 py-1 text-sm transition-colors duration-300 ${
                pressed ? "font-semibold text-paper" : "text-ink-2 hover:text-ink"
              }`}
            >
              {pressed ? (
                <motion.span
                  layoutId={`segment-${group}`}
                  className="absolute inset-0 -z-10 rounded-full bg-ink"
                  transition={{ type: "spring", stiffness: 420, damping: 34 }}
                />
              ) : null}
              {option.label}
            </motion.button>
          );
        })}
      </div>
    </div>
  );
}

export function Empty({ children }: { children: ReactNode }) {
  return <p className="rounded-xl border border-dashed border-rule px-5 py-8 text-center text-ink-2">{children}</p>;
}

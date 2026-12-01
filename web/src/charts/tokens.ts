import { useEffect, useState } from "react";

import type { Tone } from "@/content/labels";
import type { Theme } from "@/lib/theme";

export type ChartTokens = {
  text: string;
  text2: string;
  text3: string;
  border: string;
  surface: string;
  surface2: string;
  lead: string;
  other: string;
  gold: string;
  tone: Record<Tone, string>;
  trust: { pattern: string; claim: string; observed: string; transcript: string };
  font: string;
};

function read(): ChartTokens {
  const style = getComputedStyle(document.documentElement);
  const value = (name: string, fallback: string) => style.getPropertyValue(name).trim() || fallback;
  return {
    text: value("--text", "#f5f5f4"),
    text2: value("--text-2", "#b5b0aa"),
    text3: value("--text-3", "#8c8680"),
    border: value("--border", "#2a2a2d"),
    surface: value("--surface", "#141415"),
    surface2: value("--surface-2", "#1b1b1d"),
    lead: value("--chart-lead", "#b8932a"),
    other: value("--chart-other", "#57534e"),
    gold: value("--gold", "#d4af37"),
    tone: {
      good: value("--good", "#0aac23"),
      warning: value("--warning", "#fbb315"),
      serious: value("--serious", "#f18a59"),
      critical: value("--critical", "#dc3c3d"),
      neutral: value("--chart-other", "#57534e"),
    },
    trust: {
      pattern: value("--trust-pattern", "#b8932a"),
      claim: value("--trust-claim", "#9b7fd1"),
      observed: value("--trust-observed", "#2fa57f"),
      transcript: value("--trust-transcript", "#57534e"),
    },
    font: "Geist Variable, ui-sans-serif, system-ui, sans-serif",
  };
}

export function useChartTokens(theme: Theme): ChartTokens {
  const [tokens, setTokens] = useState<ChartTokens>(read);
  useEffect(() => {
    const frame = requestAnimationFrame(() => {
      setTokens(read());
    });
    return () => {
      cancelAnimationFrame(frame);
    };
  }, [theme]);
  return tokens;
}

export function tooltipBase(tokens: ChartTokens) {
  return {
    backgroundColor: tokens.surface,
    borderColor: tokens.border,
    borderWidth: 1,
    padding: [10, 14],
    textStyle: { color: tokens.text, fontFamily: tokens.font, fontSize: 13 },
    extraCssText: "border-radius: 12px; box-shadow: 0 12px 32px -12px rgba(0,0,0,0.45);",
  };
}

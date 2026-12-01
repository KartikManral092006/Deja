import { useEffect, useState } from "react";

import type { TrustRing } from "@/lib/guilloche";
import type { Theme } from "@/lib/theme";

export type RingColors = Record<TrustRing, string> & { ink: string; core: string };

export const RING_TOKENS: Record<TrustRing | "ink", string> = {
  patterns: "--trust-pattern",
  observed: "--trust-observed",
  claims: "--trust-claim",
  transcripts: "--trust-transcript",
  ink: "--ink",
};

function read(): RingColors {
  const style = getComputedStyle(document.documentElement);
  const value = (token: string) => style.getPropertyValue(token).trim() || "#888888";
  return {
    patterns: value(RING_TOKENS.patterns),
    observed: value(RING_TOKENS.observed),
    claims: value(RING_TOKENS.claims),
    transcripts: value(RING_TOKENS.transcripts),
    ink: value(RING_TOKENS.ink),
    core: value("--gold"),
  };
}

export function useRingColors(theme: Theme): RingColors {
  const [colors, setColors] = useState<RingColors>(read);
  useEffect(() => {
    const frame = requestAnimationFrame(() => {
      setColors(read());
    });
    return () => {
      cancelAnimationFrame(frame);
    };
  }, [theme]);
  return colors;
}

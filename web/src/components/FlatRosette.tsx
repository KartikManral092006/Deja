import { useMemo } from "react";

import { RINGS, strandPath } from "@/lib/guilloche";
import type { RingColors } from "@/lib/tokens";

export function FlatRosette({ colors }: { colors: RingColors }) {
  const paths = useMemo(
    () =>
      RINGS.map((spec) => ({
        spec,
        strands: Array.from({ length: spec.strands }, (_, index) => strandPath(spec, index, 240, 100)),
      })),
    [],
  );
  return (
    <svg viewBox="-220 -220 440 440" className="h-full w-full" aria-hidden="true">
      {paths.map(({ spec, strands }) => (
        <g key={spec.ring} stroke={colors[spec.ring]} fill="none" strokeWidth={0.6} opacity={0.8}>
          {strands.map((d) => (
            <path key={d} d={d} />
          ))}
        </g>
      ))}
      <circle r={7} fill={colors.core} />
    </svg>
  );
}

export type TrustRing = "patterns" | "observed" | "claims" | "transcripts";

export type RingSpec = {
  ring: TrustRing;
  radius: number;
  swing: number;
  ripple: number;
  petals: number;
  waves: number;
  strands: number;
  speed: number;
};

export const RINGS: readonly RingSpec[] = [
  { ring: "patterns", radius: 0.58, swing: 0.09, ripple: 0.025, petals: 12, waves: 3, strands: 12, speed: 0.05 },
  { ring: "observed", radius: 0.98, swing: 0.1, ripple: 0.03, petals: 18, waves: 4, strands: 14, speed: -0.035 },
  { ring: "claims", radius: 1.4, swing: 0.11, ripple: 0.035, petals: 24, waves: 5, strands: 16, speed: 0.025 },
  { ring: "transcripts", radius: 1.86, swing: 0.12, ripple: 0.04, petals: 30, waves: 6, strands: 18, speed: -0.018 },
];

export function radiusAt(spec: RingSpec, index: number, angle: number): number {
  const phase = (2 * Math.PI * index) / (spec.strands * spec.petals);
  return (
    spec.radius +
    spec.swing * Math.sin(spec.petals * angle + phase * spec.petals) +
    spec.ripple * Math.sin(spec.waves * angle - phase * spec.waves * 0.5)
  );
}

export function strand(spec: RingSpec, index: number, points: number): Float32Array {
  const out = new Float32Array(points * 3);
  for (let step = 0; step < points; step += 1) {
    const angle = (2 * Math.PI * step) / points;
    const radius = radiusAt(spec, index, angle);
    out[step * 3] = radius * Math.cos(angle);
    out[step * 3 + 1] = radius * Math.sin(angle);
    out[step * 3 + 2] = 0;
  }
  return out;
}

export function strandPath(spec: RingSpec, index: number, points: number, scale: number): string {
  const coordinates = strand(spec, index, points);
  const parts: string[] = [];
  for (let step = 0; step < points; step += 1) {
    const x = (coordinates[step * 3] ?? 0) * scale;
    const y = (coordinates[step * 3 + 1] ?? 0) * scale;
    parts.push(`${step === 0 ? "M" : "L"}${x.toFixed(2)} ${y.toFixed(2)}`);
  }
  return `${parts.join("")}Z`;
}

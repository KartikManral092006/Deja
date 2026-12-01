import { describe, expect, it } from "vitest";

import { radiusAt, RINGS, strand, strandPath } from "@/lib/guilloche";

describe("strand", () => {
  it("stays inside its ring so the trust bands never overlap", () => {
    for (const [index, spec] of RINGS.entries()) {
      const points = strand(spec, 3, 720);
      const inner = spec.radius - spec.swing - spec.ripple;
      const outer = spec.radius + spec.swing + spec.ripple;
      for (let step = 0; step < 720; step += 1) {
        const radius = Math.hypot(points[step * 3] ?? 0, points[step * 3 + 1] ?? 0);
        expect(radius).toBeGreaterThanOrEqual(inner - 1e-6);
        expect(radius).toBeLessThanOrEqual(outer + 1e-6);
      }
      const next = RINGS[index + 1];
      if (next) expect(outer).toBeLessThan(next.radius - next.swing - next.ripple);
    }
  });

  it("closes on itself", () => {
    for (const spec of RINGS) {
      for (const index of [0, 5, spec.strands - 1]) {
        expect(radiusAt(spec, index, 2 * Math.PI)).toBeCloseTo(radiusAt(spec, index, 0), 9);
      }
    }
  });
});

describe("strandPath", () => {
  it("draws a closed SVG path", () => {
    const spec = RINGS[1];
    if (!spec) throw new Error("no rings");
    const path = strandPath(spec, 2, 90, 100);
    expect(path.startsWith("M")).toBe(true);
    expect(path.endsWith("Z")).toBe(true);
    expect(path.match(/L/g)).toHaveLength(89);
  });
});

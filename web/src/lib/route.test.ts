import { describe, expect, it } from "vitest";

import { formatRoute, parseRoute, type Route } from "@/lib/route";

const context = { seeds: ["101", "102", "103"], memoryConfigs: ["C", "D", "D-no-patterns"] };

describe("parseRoute", () => {
  it("opens the story when the hash is empty or unknown", () => {
    expect(parseRoute("", context)).toEqual({ view: "story" });
    expect(parseRoute("#nowhere", context)).toEqual({ view: "story" });
  });

  it("keeps the links the published console already uses", () => {
    expect(parseRoute("#tickets/103/tkt_0028", context)).toEqual({
      view: "tickets",
      seed: "103",
      ticket: "tkt_0028",
    });
    expect(parseRoute("#memory/101/C", context)).toEqual({ view: "memory", seed: "101", config: "C", memory: null });
    expect(parseRoute("#attacks/102/cmp_05:acc_00028", context)).toEqual({
      view: "attacks",
      seed: "102",
      victim: "cmp_05:acc_00028",
    });
  });

  it("falls back to the first seed and pooled results for unknown values", () => {
    expect(parseRoute("#tickets/999", context)).toEqual({ view: "tickets", seed: "101", ticket: null });
    expect(parseRoute("#results/999", context)).toEqual({ view: "results", scope: "all" });
    expect(parseRoute("#memory/101/A", context)).toEqual({ view: "memory", seed: "101", config: null, memory: null });
    expect(parseRoute("#memory/101/A/mem_00072", context)).toEqual({ view: "memory", seed: "101", config: null, memory: null });
  });
});

describe("formatRoute", () => {
  it("round-trips every view", () => {
    const routes: Route[] = [
      { view: "story" },
      { view: "results", scope: "all" },
      { view: "results", scope: "102" },
      { view: "tickets", seed: "103", ticket: "tkt_0028" },
      { view: "tickets", seed: "101", ticket: null },
      { view: "attacks", seed: "101", victim: "cmp_05:acc_00028" },
      { view: "memory", seed: "102", config: "D-no-patterns", memory: null },
      { view: "memory", seed: "101", config: "C", memory: "mem_00072" },
    ];
    for (const route of routes) {
      expect(parseRoute(formatRoute(route), context)).toEqual(route);
    }
  });
});

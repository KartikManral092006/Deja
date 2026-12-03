export type View = "story" | "results" | "tickets" | "attacks" | "memory";

export type Route =
  | { view: "story" }
  | { view: "results"; scope: string }
  | { view: "tickets"; seed: string; ticket: string | null }
  | { view: "attacks"; seed: string; victim: string | null }
  | { view: "memory"; seed: string; config: string | null; memory: string | null };

export type RouteContext = {
  seeds: readonly string[];
  memoryConfigs: readonly string[];
};

export const ALL_SEEDS = "all";

export function parseRoute(hash: string, context: RouteContext): Route {
  const parts = decodeURIComponent(hash.replace(/^#\/?/, ""))
    .split("/")
    .filter(Boolean);
  const [view, seedPart, item] = parts;
  const seed = seedPart !== undefined && context.seeds.includes(seedPart) ? seedPart : firstSeed(context);
  switch (view) {
    case "results":
      return {
        view: "results",
        scope: seedPart !== undefined && context.seeds.includes(seedPart) ? seedPart : ALL_SEEDS,
      };
    case "tickets":
      return { view: "tickets", seed, ticket: item ?? null };
    case "attacks":
      return { view: "attacks", seed, victim: item ?? null };
    case "memory": {
      const config = item !== undefined && context.memoryConfigs.includes(item) ? item : null;
      return { view: "memory", seed, config, memory: config !== null ? (parts[3] ?? null) : null };
    }
    default:
      return { view: "story" };
  }
}

export function formatRoute(route: Route): string {
  switch (route.view) {
    case "story":
      return "#";
    case "results":
      return route.scope === ALL_SEEDS ? "#results" : `#results/${route.scope}`;
    case "tickets":
      return joinHash("tickets", route.seed, route.ticket);
    case "attacks":
      return joinHash("attacks", route.seed, route.victim);
    case "memory":
      return route.config && route.memory
        ? `#memory/${route.seed}/${route.config}/${route.memory}`
        : joinHash("memory", route.seed, route.config);
  }
}

function joinHash(view: string, seed: string, item: string | null): string {
  return item ? `#${view}/${seed}/${item}` : `#${view}/${seed}`;
}

function firstSeed(context: RouteContext): string {
  return context.seeds[0] ?? "";
}

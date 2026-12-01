import type { ConsoleData } from "@/data/console";

export const DATA_VERSION = 1;

declare global {
  interface Window {
    DEJA_DATA?: ConsoleData;
  }
}

export type Loaded = { ok: true; data: ConsoleData } | { ok: false; problem: string };

export function loadData(source: Window = window): Loaded {
  const data = source.DEJA_DATA;
  if (!data || typeof data !== "object" || !("worlds" in data)) {
    return {
      ok: false,
      problem:
        "The run data (data.js) is missing. Build it with: make site. For local development, run: uv run deja console --split eval --seed 101 --seed 102 --seed 103 --out web/public",
    };
  }
  if (data.version !== DATA_VERSION) {
    return {
      ok: false,
      problem: `This page reads data version ${DATA_VERSION}, but data.js is version ${data.version}. Rebuild both with: make site.`,
    };
  }
  if (data.configs.length === 0 || data.seeds.length === 0) {
    return { ok: false, problem: "data.js holds no runs. Export saved runs with: uv run deja console." };
  }
  return { ok: true, data };
}

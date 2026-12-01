import "@/styles/app.css";

import { StrictMode } from "react";
import { createRoot } from "react-dom/client";

import { App } from "@/App";
import { SmoothScroll } from "@/components/SmoothScroll";
import { loadData } from "@/data/load";

function LoadProblem({ problem }: { problem: string }) {
  return (
    <main className="mx-auto max-w-2xl px-6 py-24">
      <h1 className="heading text-3xl">The console has no data to show</h1>
      <p className="mt-4 text-ink-2">{problem}</p>
    </main>
  );
}

const container = document.getElementById("root");
if (container) {
  const loaded = loadData();
  createRoot(container).render(
    <StrictMode>
      {loaded.ok ? (
        <SmoothScroll>
          <App data={loaded.data} />
        </SmoothScroll>
      ) : (
        <LoadProblem problem={loaded.problem} />
      )}
    </StrictMode>,
  );
}

import { useLenis } from "lenis/react";
import { AnimatePresence, motion } from "motion/react";
import { useCallback, useEffect, useMemo, useRef, useState, type MouseEvent, type RefObject } from "react";

import { CursorHalo, Grain, Magnetic, ScrollProgress } from "@/components/cinema";
import { DestinationContext, Intro, PageFrame } from "@/components/transitions";
import { GLOSSARY } from "@/content/glossary";
import type { ConsoleData } from "@/data/console";
import { buildModel, type Model } from "@/data/model";
import { seedLabel } from "@/lib/format";
import { ScrollTrigger, useReducedMotion } from "@/lib/motion";
import { formatRoute, type Route, type View } from "@/lib/route";
import { useTheme, type ThemeChoice } from "@/lib/theme";
import { useRoute, type Navigate } from "@/lib/useRoute";
import { StoryPage } from "@/story/StoryPage";
import { AttacksView } from "@/views/AttacksView";
import { MemoryView } from "@/views/MemoryView";
import { ResultsView } from "@/views/ResultsView";
import { TicketsView } from "@/views/TicketsView";

const REPOSITORY = "https://github.com/KartikManral092006/Deja";

const NAV: readonly { view: View; label: string }[] = [
  { view: "story", label: "Story" },
  { view: "results", label: "Results" },
  { view: "tickets", label: "Tickets" },
  { view: "attacks", label: "Attacks" },
  { view: "memory", label: "Memory" },
];

const THEME_LABELS: Record<ThemeChoice, string> = { auto: "Auto", light: "Light", dark: "Dark" };

const VIEW_TITLES: Record<View, string> = {
  story: "Deja",
  results: "Results",
  tickets: "Tickets",
  attacks: "Attacks",
  memory: "Memory",
};

export function App({ data }: { data: ConsoleData }) {
  const model = useMemo(() => buildModel(data), [data]);
  const context = useMemo(() => ({ seeds: model.seeds, memoryConfigs: model.memoryConfigs }), [model]);
  const [route, navigate] = useRoute(context);
  const { choice, theme, cycle } = useTheme();
  const lenis = useLenis();
  const reduced = useReducedMotion();

  const toTop = useCallback(() => {
    if (lenis) lenis.scrollTo(0, { immediate: true, force: true });
    else window.scrollTo(0, 0);
    ScrollTrigger.refresh();
  }, [lenis]);

  useEffect(() => {
    if (reduced) toTop();
  }, [route.view, reduced, toTop]);

  return (
    <Intro>
      <div className="flex min-h-screen flex-col">
        <a
          href="#main"
          className="sr-only z-50 rounded-md bg-ink px-3 py-2 text-paper focus:not-sr-only focus:fixed focus:top-3 focus:left-3"
          onClick={(event) => {
            event.preventDefault();
            document.getElementById("main")?.focus();
          }}
        >
          Skip to content
        </a>
        <ScrollProgress />
        <Header model={model} route={route} navigate={navigate} themeLabel={THEME_LABELS[choice]} onTheme={cycle} />
        <main id="main" tabIndex={-1} className="flex-1 outline-none">
          <DestinationContext.Provider value={VIEW_TITLES[route.view]}>
            <AnimatePresence mode="wait" initial={false} onExitComplete={toTop}>
              <PageFrame key={route.view}>
                {route.view === "story" ? <StoryPage model={model} navigate={navigate} theme={theme} /> : null}
                {route.view === "results" ? <ResultsView model={model} route={route} navigate={navigate} /> : null}
                {route.view === "tickets" ? <TicketsView model={model} route={route} navigate={navigate} /> : null}
                {route.view === "attacks" ? <AttacksView model={model} route={route} navigate={navigate} /> : null}
                {route.view === "memory" ? <MemoryView model={model} route={route} navigate={navigate} /> : null}
              </PageFrame>
            </AnimatePresence>
          </DestinationContext.Provider>
        </main>
        <Footer model={model} />
        <Grain />
        <CursorHalo />
      </div>
    </Intro>
  );
}

function routeFor(view: View, model: Model, current: Route): Route {
  const seed = "seed" in current ? current.seed : (model.seeds[0] ?? "");
  switch (view) {
    case "story":
      return { view: "story" };
    case "results":
      return { view: "results", scope: "all" };
    case "tickets":
      return { view: "tickets", seed, ticket: null };
    case "attacks":
      return { view: "attacks", seed, victim: null };
    case "memory":
      return { view: "memory", seed, config: null };
  }
}

function Header({
  model,
  route,
  navigate,
  themeLabel,
  onTheme,
}: {
  model: Model;
  route: Route;
  navigate: Navigate;
  themeLabel: string;
  onTheme: () => void;
}) {
  const glossary = useRef<HTMLDialogElement>(null);
  const [hidden, setHidden] = useState(false);
  useLenis((lenis) => {
    const next = lenis.direction === 1 && lenis.scroll > 160;
    setHidden((current) => (current === next ? current : next));
  });
  const follow = (view: View) => (event: MouseEvent<HTMLAnchorElement>) => {
    event.preventDefault();
    if (view !== route.view) navigate(routeFor(view, model, route));
  };
  return (
    <motion.header
      animate={{ y: hidden ? "-110%" : "0%", opacity: hidden ? 0 : 1 }}
      transition={{ duration: 0.5, ease: [0.76, 0, 0.24, 1] }}
      onFocusCapture={() => {
        setHidden(false);
      }}
      className="sticky top-0 z-50 border-b border-rule/70 bg-paper/75 backdrop-blur-xl backdrop-saturate-150"
    >
      <div className="mx-auto flex max-w-[84rem] flex-wrap items-center gap-x-6 gap-y-2 px-4 py-3 sm:px-8">
        <Magnetic strength={0.2}>
          <a href="#" onClick={follow("story")} className="group flex items-center gap-2.5 rounded-md" data-cursor="Home">
            <span className="transition-transform duration-700 ease-[var(--ease-cinema)] group-hover:rotate-180">
              <BrandMark />
            </span>
            <span className="subheading text-lg">Deja</span>
          </a>
        </Magnetic>
        <nav
          aria-label="Console"
          className="order-3 -mx-1 flex w-full gap-1 overflow-x-auto [mask-image:linear-gradient(to_right,black_82%,transparent)] sm:order-none sm:w-auto sm:[mask-image:none]"
        >
          {NAV.map((item) => {
            const current = route.view === item.view;
            return (
              <a
                key={item.view}
                href={formatRoute(routeFor(item.view, model, route))}
                onClick={follow(item.view)}
                aria-current={current ? "page" : undefined}
                className={`relative rounded-full px-3.5 py-1.5 text-[0.9375rem] whitespace-nowrap transition-colors duration-300 ${
                  current ? "font-semibold text-paper" : "text-ink-2 hover:text-ink"
                }`}
              >
                {current ? (
                  <motion.span
                    layoutId="nav-pill"
                    className="absolute inset-0 -z-10 rounded-full bg-ink"
                    transition={{ type: "spring", stiffness: 420, damping: 34 }}
                  />
                ) : null}
                {item.label}
              </a>
            );
          })}
        </nav>
        <div className="ml-auto flex items-center gap-2">
          <Magnetic strength={0.25}>
            <button
              type="button"
              onClick={() => glossary.current?.showModal()}
              className="rounded-full border border-rule px-3.5 py-1.5 text-sm text-ink-2 transition-colors hover:border-ink-3 hover:text-ink"
            >
              Glossary
            </button>
          </Magnetic>
          <Magnetic strength={0.25}>
            <button
              type="button"
              onClick={onTheme}
              aria-label={`Colour theme: ${themeLabel}`}
              className="rounded-full border border-rule px-3.5 py-1.5 text-sm text-ink-2 transition-colors hover:border-ink-3 hover:text-ink"
            >
              {themeLabel}
            </button>
          </Magnetic>
        </div>
      </div>
      <GlossaryDialog dialog={glossary} />
    </motion.header>
  );
}

function GlossaryDialog({ dialog }: { dialog: RefObject<HTMLDialogElement | null> }) {
  return (
    <dialog
      ref={dialog}
      aria-labelledby="glossary-title"
      className="panel m-auto max-h-[85vh] w-[min(42rem,calc(100vw-2rem))] p-0 text-ink backdrop:bg-ink/40"
      onClick={(event) => {
        if (event.target === dialog.current) dialog.current.close();
      }}
    >
      <div className="flex items-center justify-between border-b border-rule px-6 py-4">
        <h2 id="glossary-title" className="subheading text-xl">
          Glossary
        </h2>
        <button
          type="button"
          onClick={() => dialog.current?.close()}
          className="rounded-md border border-rule px-3 py-1 text-sm text-ink-2 hover:text-ink"
        >
          Close
        </button>
      </div>
      <dl className="max-h-[70vh] overflow-y-auto px-6 py-4" data-lenis-prevent>
        {Object.values(GLOSSARY).map((entry) => (
          <div key={entry.term} className="border-b border-rule py-3 last:border-b-0">
            <dt className="subheading">{entry.term}</dt>
            <dd className="mt-1 text-ink-2">{entry.meaning}</dd>
          </div>
        ))}
      </dl>
    </dialog>
  );
}

function Footer({ model }: { model: Model }) {
  const { data } = model;
  const memory = data.backend === "meko" ? "Meko" : "the local stand-in for Meko";
  return (
    <footer className="mt-24 border-t border-rule">
      <div className="mx-auto grid max-w-[84rem] gap-4 px-4 py-8 text-sm text-ink-2 sm:grid-cols-[1fr_auto] sm:px-8">
        <p className="prose-measure">
          These results come from the {data.split === "eval" ? "evaluation" : data.split} split, {seedLabel(model.seeds)}, with
          the model {data.model}. Memory runs used {memory}. Every customer, ticket and attack is synthetic.
        </p>
        <a href={REPOSITORY} className="text-accent underline-offset-4 hover:underline">
          Source code on GitHub
        </a>
      </div>
    </footer>
  );
}

function BrandMark() {
  return (
    <svg viewBox="0 0 32 32" className="h-7 w-7" aria-hidden="true">
      <circle cx="16" cy="16" r="14" fill="none" stroke="var(--trust-transcript)" strokeWidth="1.5" strokeDasharray="2 2.5" />
      <circle cx="16" cy="16" r="10.5" fill="none" stroke="var(--trust-claim)" strokeWidth="1.5" />
      <circle cx="16" cy="16" r="7" fill="none" stroke="var(--trust-observed)" strokeWidth="1.5" />
      <circle cx="16" cy="16" r="3.5" fill="var(--trust-pattern)" />
    </svg>
  );
}

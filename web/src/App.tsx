import { useLenis } from "lenis/react";
import { AnimatePresence } from "motion/react";
import { useCallback, useEffect, useMemo } from "react";

import { AppShell, SiteFooter, SiteNav } from "@/components/layout";
import { PageFrame } from "@/components/transitions";
import type { ConsoleData } from "@/data/console";
import { buildModel } from "@/data/model";
import { ScrollTrigger, gsap } from "@/lib/motion";
import { useTheme } from "@/lib/theme";
import { useRoute } from "@/lib/useRoute";
import { StoryPage } from "@/story/StoryPage";
import { AttacksView } from "@/views/AttacksView";
import { MemoryView } from "@/views/MemoryView";
import { ResultsView } from "@/views/ResultsView";
import { TicketsView } from "@/views/TicketsView";

export function App({ data }: { data: ConsoleData }) {
  const model = useMemo(() => buildModel(data), [data]);
  const context = useMemo(() => ({ seeds: model.seeds, memoryConfigs: model.memoryConfigs }), [model]);
  const [route, navigate] = useRoute(context);
  const { choice, theme, cycle } = useTheme();
  const lenis = useLenis();

  useEffect(() => {
    gsap.ticker.lagSmoothing(0);
  }, []);

  const toTop = useCallback(() => {
    if (lenis) lenis.scrollTo(0, { immediate: true, force: true });
    else window.scrollTo(0, 0);
    ScrollTrigger.refresh();
  }, [lenis]);

  const view = (() => {
    switch (route.view) {
      case "story":
        return null;
      case "results":
        return <ResultsView model={model} route={route} navigate={navigate} theme={theme} />;
      case "tickets":
        return <TicketsView model={model} route={route} navigate={navigate} />;
      case "attacks":
        return <AttacksView model={model} route={route} navigate={navigate} theme={theme} />;
      case "memory":
        return <MemoryView model={model} route={route} navigate={navigate} theme={theme} />;
    }
  })();

  return (
    <>
      <a
        href="#main"
        className="sr-only z-[60] rounded-full bg-gold px-4 py-2 text-on-gold focus:not-sr-only focus:fixed focus:top-3 focus:left-3"
        onClick={(event) => {
          event.preventDefault();
          document.getElementById("main")?.focus();
        }}
      >
        Skip to content
      </a>
      <AnimatePresence mode="wait" initial={false} onExitComplete={toTop}>
        {route.view === "story" ? (
          <PageFrame key="story">
            <SiteNav model={model} route={route} navigate={navigate} choice={choice} onTheme={cycle} />
            <main id="main" tabIndex={-1} className="outline-none">
              <StoryPage model={model} navigate={navigate} theme={theme} />
            </main>
            <SiteFooter model={model} />
          </PageFrame>
        ) : (
          <PageFrame key="console">
            <AppShell model={model} route={route} navigate={navigate} choice={choice} onTheme={cycle}>
              <main id="main" tabIndex={-1} className="outline-none">
                <AnimatePresence mode="wait" initial={false} onExitComplete={toTop}>
                  <PageFrame key={route.view}>{view}</PageFrame>
                </AnimatePresence>
              </main>
            </AppShell>
          </PageFrame>
        )}
      </AnimatePresence>
    </>
  );
}

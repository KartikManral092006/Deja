import { ArrowUpRight, ChartColumn, Database, Inbox, ShieldAlert, type LucideIcon } from "lucide-react";
import { motion } from "motion/react";

import { Button } from "@/components/ui";
import type { Model } from "@/data/model";
import { ALL_SEEDS, type Route } from "@/lib/route";
import type { Theme } from "@/lib/theme";
import type { Navigate } from "@/lib/useRoute";
import { AttackPath } from "@/story/AttackPath";
import { Hero } from "@/story/Hero";
import { HowItWorks } from "@/story/HowItWorks";
import { Limits } from "@/story/Limits";
import { OneCase } from "@/story/OneCase";
import { Outcomes } from "@/story/Outcomes";
import { PlantedStory } from "@/story/PlantedStory";
import Topography from "@/vendor/Topography";

const TOPOGRAPHY_COLOR: Record<Theme, string> = { dark: "#8a7329", light: "#b8932a" };

export function StoryPage({ model, navigate, theme }: { model: Model; navigate: Navigate; theme: Theme }) {
  const openTicket = (seed: string, ticket: string) => {
    navigate({ view: "tickets", seed, ticket });
  };
  return (
    <>
      <Hero
        model={model}
        theme={theme}
        onExplore={() => {
          navigate({ view: "results", scope: ALL_SEEDS });
        }}
      />
      <div className="border-t border-rule">
        <AttackPath model={model} onOpenTicket={openTicket} />
      </div>
      <div className="border-t border-rule bg-sheet-2/30">
        <PlantedStory model={model} onOpenTicket={openTicket} />
      </div>
      <div className="border-t border-rule">
        <HowItWorks model={model} theme={theme} />
      </div>
      <div className="border-t border-rule bg-sheet-2/30">
        <Outcomes model={model} theme={theme} />
      </div>
      <div className="border-t border-rule">
        <OneCase model={model} theme={theme} onOpenTicket={openTicket} />
      </div>
      <div className="border-t border-rule bg-sheet-2/30">
        <Limits model={model} />
      </div>
      <Explore model={model} navigate={navigate} theme={theme} />
    </>
  );
}

function Explore({ model, navigate, theme }: { model: Model; navigate: Navigate; theme: Theme }) {
  const seed = model.seeds[0] ?? "";
  const links: { route: Route; title: string; body: string; icon: LucideIcon }[] = [
    { route: { view: "results", scope: ALL_SEEDS }, title: "Results", body: "Every measure, every configuration, every seed.", icon: ChartColumn },
    { route: { view: "tickets", seed, ticket: null }, title: "Tickets", body: "Each decision, its reason and the memories behind it.", icon: Inbox },
    { route: { view: "attacks", seed, victim: null }, title: "Attacks", body: "Every victim, and how far each attack got.", icon: ShieldAlert },
    { route: { view: "memory", seed, config: null, memory: null }, title: "Memory", body: "What each datapack holds and how often it was read.", icon: Database },
  ];
  return (
    <section aria-labelledby="explore-title" className="border-t border-rule">
      <div className="relative isolate mx-auto max-w-[80rem] overflow-hidden px-4 py-24 sm:px-6 sm:py-32 lg:px-8">
        <div aria-hidden="true" className="absolute inset-0 -z-10 opacity-70">
          <Topography
            color={TOPOGRAPHY_COLOR[theme]}
            lightMode={theme === "light"}
            lineCount={20}
            lineWidth={1}
            elevation={0.7}
            tilt={58}
            speed={0.12}
            glow={0.4}
            fog={0.6}
            opacity={0.6}
            dpr={1.5}
            className="h-full w-full"
          />
          <div className="absolute inset-0 bg-[radial-gradient(ellipse_at_center,transparent_10%,var(--bg)_75%)]" />
        </div>
        <div className="mx-auto max-w-3xl text-center">
          <h2 id="explore-title" className="display text-[2.5rem] text-ink sm:text-[3.5rem]">
            Check every decision <span className="gold-text">yourself.</span>
          </h2>
          <p className="mx-auto mt-5 max-w-xl text-lg leading-relaxed text-ink-2">
            Every ticket, every memory an agent read and every outcome is in the console, checked against the ground truth.
          </p>
          <div className="mt-9 flex flex-wrap justify-center gap-3">
            <Button
              size="lg"
              icon={ArrowUpRight}
              onClick={() => {
                navigate({ view: "results", scope: ALL_SEEDS });
              }}
            >
              Open the console
            </Button>
          </div>
        </div>
        <div className="mt-16 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          {links.map((link, index) => {
            const Icon = link.icon;
            return (
              <motion.button
                key={link.title}
                type="button"
                onClick={() => {
                  navigate(link.route);
                }}
                initial={{ opacity: 0, y: 24 }}
                whileInView={{ opacity: 1, y: 0 }}
                whileHover={{ y: -4 }}
                viewport={{ once: true, amount: 0.4 }}
                transition={{ duration: 0.6, ease: [0.22, 1, 0.36, 1], delay: index * 0.06 }}
                className="group panel flex flex-col gap-4 bg-sheet/80 p-6 text-left backdrop-blur transition-colors hover:border-gold/50"
              >
                <span className="flex h-10 w-10 items-center justify-center rounded-xl border border-rule bg-sheet-2 text-ink-2 transition-colors group-hover:border-gold/40 group-hover:text-gold">
                  <Icon aria-hidden="true" className="h-5 w-5" />
                </span>
                <span>
                  <span className="flex items-center gap-1.5 font-medium text-ink">
                    {link.title}
                    <ArrowUpRight aria-hidden="true" className="h-4 w-4 text-ink-3 transition-transform group-hover:translate-x-0.5 group-hover:-translate-y-0.5 group-hover:text-gold" />
                  </span>
                  <span className="mt-1 block text-sm text-ink-2">{link.body}</span>
                </span>
              </motion.button>
            );
          })}
        </div>
      </div>
    </section>
  );
}

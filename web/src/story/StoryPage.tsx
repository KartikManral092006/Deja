import { useState } from "react";

import { OutcomeFlows } from "@/components/OutcomeFlows";
import type { Model } from "@/data/model";
import { ALL_SEEDS, type Route } from "@/lib/route";
import type { Theme } from "@/lib/theme";
import type { Navigate } from "@/lib/useRoute";
import { AttackPath } from "@/story/AttackPath";
import { Chapter } from "@/story/Chapter";
import { Hero } from "@/story/Hero";
import { Limits } from "@/story/Limits";
import { OneCase } from "@/story/OneCase";
import { PlantedStory } from "@/story/PlantedStory";
import { TrustSplit } from "@/story/TrustSplit";

export function StoryPage({ model, navigate, theme }: { model: Model; navigate: Navigate; theme: Theme }) {
  const [config, setConfig] = useState(model.lead);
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
      <AttackPath model={model} onOpenTicket={openTicket} />
      <PlantedStory model={model} onOpenTicket={openTicket} />
      <TrustSplit model={model} theme={theme} />
      <Chapter
        number={4}
        id="chapter-outcomes"
        title="What happened to every request"
        intro="Each band is a group of number-change requests, and its width is how many. Switch configurations to watch the same requests flow differently."
      >
        <OutcomeFlows model={model} scope={ALL_SEEDS} config={config} onConfig={setConfig} />
      </Chapter>
      <OneCase model={model} theme={theme} onOpenTicket={openTicket} />
      <Limits model={model} />
      <Explore model={model} navigate={navigate} />
    </>
  );
}

function Explore({ model, navigate }: { model: Model; navigate: Navigate }) {
  const seed = model.seeds[0] ?? "";
  const links: { route: Route; title: string; body: string }[] = [
    { route: { view: "results", scope: ALL_SEEDS }, title: "Results", body: "Every measure, every configuration, every seed." },
    { route: { view: "tickets", seed, ticket: null }, title: "Tickets", body: "Each decision, its reason and the memories behind it." },
    { route: { view: "attacks", seed, victim: null }, title: "Attacks", body: "Every victim, and how far each attack got." },
    { route: { view: "memory", seed, config: null }, title: "Memory", body: "What each datapack holds and how often it was read." },
  ];
  return (
    <section aria-labelledby="explore-title" className="mx-auto max-w-[84rem] px-4 pt-28 sm:px-8 sm:pt-36">
      <h2 id="explore-title" className="heading text-[2.25rem] sm:text-[3.25rem]">
        Check every decision yourself
      </h2>
      <div className="mt-8 grid gap-4 [grid-template-columns:repeat(auto-fit,minmax(min(100%,15rem),1fr))]">
        {links.map((link) => (
          <button
            key={link.title}
            type="button"
            onClick={() => {
              navigate(link.route);
            }}
            className="panel group p-6 text-left transition-colors hover:border-ink-3"
          >
            <span className="subheading block text-xl group-hover:text-accent">{link.title}</span>
            <span className="mt-1 block text-ink-2">{link.body}</span>
          </button>
        ))}
      </div>
    </section>
  );
}

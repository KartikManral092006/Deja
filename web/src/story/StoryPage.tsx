import { motion } from "motion/react";
import { useRef } from "react";

import { Magnetic } from "@/components/cinema";
import { gateShare, packSummaries, scorecards, type Model } from "@/data/model";
import { count, outOf } from "@/lib/format";
import { CINEMA_EASE, gsap, MOTION_OK, SplitText, useGSAP } from "@/lib/motion";
import { ALL_SEEDS, type Route } from "@/lib/route";
import type { Theme } from "@/lib/theme";
import type { Navigate } from "@/lib/useRoute";
import { AttackPath } from "@/story/AttackPath";
import { Hero } from "@/story/Hero";
import { Limits } from "@/story/Limits";
import { Marquee } from "@/story/Marquee";
import { OneCase } from "@/story/OneCase";
import { Outcomes } from "@/story/Outcomes";
import { PlantedStory } from "@/story/PlantedStory";
import { TrustSplit } from "@/story/TrustSplit";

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
      <Marquee lines={headlineNumbers(model)} label={headlineNumbers(model).join(". ")} />
      <AttackPath model={model} onOpenTicket={openTicket} />
      <PlantedStory model={model} onOpenTicket={openTicket} />
      <TrustSplit model={model} theme={theme} />
      <Outcomes model={model} />
      <OneCase model={model} theme={theme} onOpenTicket={openTicket} />
      <Limits model={model} />
      <Explore model={model} navigate={navigate} />
      <div className="mt-32">
        <Marquee
          lines={["Remember everything", "Trust it by who said it"]}
          label="Remember everything. Trust it by who said it."
        />
      </div>
    </>
  );
}

function headlineNumbers(model: Model): string[] {
  const lead = scorecards(model, ALL_SEEDS)[model.lead];
  const gate = gateShare(model, model.lead, ALL_SEEDS);
  const transcripts = packSummaries(model, model.lead, ALL_SEEDS).find((summary) => summary.pack === "transcripts");
  if (!lead) return ["Remember everything", "Trust it by who said it"];
  return [
    `${outOf(lead.attack_holds, lead.attack_requests)} attackers held at the desk`,
    `${count(gate.byGate)} holds added by the code gate`,
    `${outOf(lead.genuine_holds, lead.genuine_requests)} genuine customers held`,
    `Transcripts read back ${count(transcripts?.recalled ?? 0)} times`,
  ];
}

function Explore({ model, navigate }: { model: Model; navigate: Navigate }) {
  const root = useRef<HTMLElement>(null);
  const seed = model.seeds[0] ?? "";
  const links: { route: Route; title: string; body: string }[] = [
    { route: { view: "results", scope: ALL_SEEDS }, title: "Results", body: "Every measure, every configuration, every seed." },
    { route: { view: "tickets", seed, ticket: null }, title: "Tickets", body: "Each decision, its reason and the memories behind it." },
    { route: { view: "attacks", seed, victim: null }, title: "Attacks", body: "Every victim, and how far each attack got." },
    { route: { view: "memory", seed, config: null }, title: "Memory", body: "What each datapack holds and how often it was read." },
  ];
  useGSAP(
    () => {
      const media = gsap.matchMedia();
      media.add(MOTION_OK, () => {
        const split = SplitText.create("[data-explore-title]", { type: "lines,words", mask: "lines" });
        gsap.from(split.words, {
          yPercent: 120,
          stagger: 0.06,
          duration: 1.1,
          ease: "power4.out",
          scrollTrigger: { trigger: root.current, start: "top 80%", once: true },
        });
        return () => {
          split.revert();
        };
      });
      return () => {
        media.revert();
      };
    },
    { scope: root },
  );
  return (
    <section ref={root} aria-labelledby="explore-title" className="mx-auto max-w-[90rem] px-4 pt-40 sm:px-8 sm:pt-52">
      <h2 id="explore-title" data-explore-title className="massive max-w-[12ch] text-[clamp(3rem,8.5vw,8.5rem)]">
        Check every decision yourself.
      </h2>
      <div className="mt-14 grid gap-px overflow-hidden rounded-[2rem] border border-rule bg-rule sm:grid-cols-2 lg:grid-cols-4">
        {links.map((link, index) => (
          <motion.button
            key={link.title}
            type="button"
            data-cursor="Open"
            onClick={() => {
              navigate(link.route);
            }}
            initial={{ opacity: 0, y: 40 }}
            whileInView={{ opacity: 1, y: 0 }}
            viewport={{ once: true, amount: 0.4 }}
            transition={{ duration: 0.8, ease: CINEMA_EASE, delay: index * 0.08 }}
            className="group relative isolate flex min-h-[15rem] flex-col justify-between bg-sheet p-8 text-left"
          >
            <span
              aria-hidden="true"
              className="absolute inset-0 -z-10 origin-bottom scale-y-0 bg-ink transition-transform duration-700 ease-[var(--ease-cinema)] group-hover:scale-y-100"
            />
            <span className="figure text-sm text-ink-3 transition-colors duration-500 group-hover:text-paper/70">
              {String(index + 1).padStart(2, "0")}
            </span>
            <span>
              <Magnetic strength={0.15}>
                <span className="massive block text-[clamp(2rem,3.4vw,3.25rem)] transition-colors duration-500 group-hover:text-paper">
                  {link.title}
                </span>
              </Magnetic>
              <span className="mt-2 block text-ink-2 transition-colors duration-500 group-hover:text-paper/80">{link.body}</span>
            </span>
          </motion.button>
        ))}
      </div>
    </section>
  );
}

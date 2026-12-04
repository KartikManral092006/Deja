import { Fingerprint, LockKeyhole, ShieldCheck, UserRound, type LucideIcon } from "lucide-react";
import { useRef, useState, type CSSProperties, type ReactNode } from "react";

import type { RosetteState } from "@/components/Rosette";
import { RosetteView } from "@/components/RosetteView";
import { Term } from "@/components/Term";
import type { GlossaryId } from "@/content/glossary";
import { conversationsStored, gateShare, packSummaries, type Model } from "@/data/model";
import { count, times } from "@/lib/format";
import type { TrustRing } from "@/lib/guilloche";
import { gsap, MOTION_OK, useGSAP, useReducedMotion } from "@/lib/motion";
import { ALL_SEEDS } from "@/lib/route";
import type { Theme } from "@/lib/theme";
import { useRingColors } from "@/lib/tokens";
import { Chapter } from "@/story/Chapter";
import SpotlightCard from "@/vendor/SpotlightCard";

type Ring = { ring: TrustRing; pack: string; name: string; term: GlossaryId; swatch: string; body: string };

const RINGS: readonly Ring[] = [
  {
    ring: "patterns",
    pack: "patterns",
    name: "Confirmed patterns",
    term: "pattern",
    swatch: "bg-pattern",
    body: "Scams an analyst confirmed, shown only when they share a detail with the request.",
  },
  {
    ring: "observed",
    pack: "desk",
    name: "Bank observations",
    term: "observation",
    swatch: "bg-observed",
    body: "What the bank's own systems recorded, filed by account. A number change reads its own account's file.",
  },
  {
    ring: "claims",
    pack: "intake",
    name: "Customer claims",
    term: "claim",
    swatch: "bg-claim",
    body: "What customers said, labelled with their account. Never enough to approve.",
  },
  {
    ring: "transcripts",
    pack: "transcripts",
    name: "Transcripts",
    term: "transcript",
    swatch: "bg-transcript",
    body: "Every conversation, kept for audit in a datapack no agent reads.",
  },
];

export function HowItWorks({ model, theme }: { model: Model; theme: Theme }) {
  const colors = useRingColors(theme);
  const reduced = useReducedMotion();
  const stage = useRef<HTMLDivElement>(null);
  const state = useRef<RosetteState>({ spread: 0.9, focus: -1 });
  const [hovered, setHovered] = useState<TrustRing | null>(null);
  const packs = new Map(packSummaries(model, model.lead, ALL_SEEDS).map((summary) => [summary.pack, summary]));
  const conversations = conversationsStored(model, model.lead, ALL_SEEDS);
  const gate = gateShare(model, model.lead, ALL_SEEDS);
  const transcripts = packs.get("transcripts");
  const patterns = packs.get("patterns");

  useGSAP(
    () => {
      const media = gsap.matchMedia();
      media.add(MOTION_OK, () => {
        state.current = { spread: 0, focus: -1 };
        gsap.to(state.current, {
          spread: 0.9,
          ease: "power2.inOut",
          scrollTrigger: { trigger: stage.current, start: "top 85%", end: "center 45%", scrub: 0.8 },
        });
        gsap.from("[data-bento]", {
          y: 32,
          opacity: 0,
          duration: 0.9,
          ease: "power3.out",
          stagger: 0.08,
          scrollTrigger: { trigger: stage.current, start: "top 80%", once: true },
        });
        return () => {
          state.current = { spread: 0.9, focus: -1 };
        };
      });
      return () => {
        media.revert();
      };
    },
    { scope: stage },
  );

  const stat = (ring: Ring) => {
    const summary = packs.get(ring.pack);
    if (ring.pack === "transcripts") return `${count(conversations)} stored, read ${times(summary?.recalled ?? 0)}`;
    return `${count(summary?.stored ?? 0)} stored, recalled ${times(summary?.recalled ?? 0)}`;
  };

  return (
    <Chapter
      number={3}
      kicker="The design"
      id="how-it-works"
      title="Memory filed by who said it"
      intro={
        <>
          Deja&apos;s shared memory is split into four Meko <Term id="datapack">datapacks</Term> by trust, with ordinary code
          guarding every risky action. The closer a ring sits to the centre, the more the bank can rely on it.
        </>
      }
    >
      <div ref={stage} className="grid gap-5 lg:grid-cols-6">
        <article data-bento className="panel-raised relative min-h-[36rem] overflow-hidden lg:col-span-4 lg:row-span-2">
          <div className="absolute inset-0">
            <RosetteView
              colors={colors}
              state={state}
              reducedMotion={reduced}
              interactive
              onHoverRing={setHovered}
              offsetX={1.15}
              className="h-full w-full"
              fallbackClassName="absolute top-1/2 right-[-14%] aspect-square h-[90%] -translate-y-1/2"
              label="The four memory rings pulled apart in depth: confirmed patterns nearest, then bank observations and customer claims, with transcripts pushed back and dimmed. Point at a ring to highlight it."
            />
          </div>
          <div className="pointer-events-none relative flex h-full max-w-[22rem] flex-col p-7 sm:p-8">
            <p className="text-sm font-medium text-gold">Four datapacks, one memory</p>
            <h3 className="heading mt-2 text-[1.75rem] text-ink">Every memory carries who said it</h3>
            <ul className="pointer-events-auto mt-auto flex flex-col gap-2 pt-10">
              {RINGS.map((ring) => {
                const active = hovered === ring.ring;
                return (
                  <li
                    key={ring.ring}
                    className={`rounded-2xl border p-3.5 backdrop-blur-md transition-all duration-300 ${
                      active ? "border-gold/60 bg-sheet/90 shadow-[var(--shadow)]" : hovered ? "border-rule bg-sheet/50 opacity-60" : "border-rule bg-sheet/75"
                    }`}
                  >
                    <p className="flex items-center gap-2 text-sm font-medium text-ink">
                      <span aria-hidden="true" className={`h-2.5 w-2.5 rounded-full ${ring.swatch}`} />
                      <Term id={ring.term}>{ring.name}</Term>
                    </p>
                    <p className="mt-1 text-[0.8125rem] leading-snug text-ink-2">{ring.body}</p>
                    <p className="mt-1.5 text-[0.8125rem] font-medium text-gold">{stat(ring)}</p>
                  </li>
                );
              })}
            </ul>
          </div>
        </article>
        <Feature
          icon={ShieldCheck}
          title={
            <>
              A <Term id="gate">code gate</Term> before every number change
            </>
          }
          figure={count(gate.byGate)}
          figureNote={`of ${count(gate.attackerHolds)} attacker holds came from the gate`}
          theme={theme}
          className="lg:col-span-2"
        >
          A risk signal the bank saw on the same account, or a watchlisted number or device, forces a hold, whatever the model
          said. It held {gate.genuineByGate === 0 ? "no genuine customers" : `${count(gate.genuineByGate)} genuine customers`}.
        </Feature>
        <Feature
          icon={LockKeyhole}
          title="Transcripts are quarantined"
          figure={count(transcripts?.recalled ?? 0)}
          figureNote={`reads of ${count(conversations)} stored conversations`}
          theme={theme}
          className="lg:col-span-2"
        >
          A planted story has nowhere to come back from: conversations are kept for audit, never recalled by an agent.
        </Feature>
        <Feature icon={UserRound} title="A claim can never approve" theme={theme} className="lg:col-span-3">
          What a customer says is stored as a claim, labelled with their account. It can inform a decision, but a risky change
          always needs the bank&apos;s own evidence or a step-up check.
        </Feature>
        <Feature
          icon={Fingerprint}
          title="Scam patterns shared on a match"
          figure={count(patterns?.recalled ?? 0)}
          figureNote="times a confirmed pattern reached an agent"
          theme={theme}
          className="lg:col-span-3"
        >
          When an analyst confirms a scam, its numbers, devices and payees become a pattern every agent can see, but only when a
          request shares one of those details, and the shared detail is spelled out.
        </Feature>
      </div>
    </Chapter>
  );
}

function Feature({
  icon: Icon,
  title,
  figure,
  figureNote,
  children,
  theme,
  className = "",
}: {
  icon: LucideIcon;
  title: ReactNode;
  figure?: string;
  figureNote?: string;
  children: ReactNode;
  theme: Theme;
  className?: string;
}) {
  return (
    <div data-bento className={`flex ${className}`}>
      <SpotlightCard
        theme={theme}
        spotlightColor="rgba(212, 175, 55, 0.22)"
        intensity={0.5}
        borderGlow={0.5}
        className="flex w-full flex-col !rounded-[20px] !p-7"
        style={
          {
            "--spotlight-card-surface": "var(--surface)",
            "--spotlight-card-border": "var(--border)",
            "--spotlight-card-shadow": "var(--shadow)",
          } as CSSProperties
        }
      >
        <span className="flex h-10 w-10 items-center justify-center rounded-xl border border-gold/30 bg-gold/10 text-gold">
          <Icon aria-hidden="true" className="h-5 w-5" />
        </span>
        <h3 className="subheading mt-5 text-lg text-ink">{title}</h3>
        {figure ? (
          <p className="mt-4 flex items-baseline gap-2">
            <span className="figure gold-text text-[2.5rem]">{figure}</span>
            <span className="text-sm text-ink-3">{figureNote}</span>
          </p>
        ) : null}
        <p className="mt-3 text-sm leading-relaxed text-ink-2">{children}</p>
      </SpotlightCard>
    </div>
  );
}

import { useRef, type ReactNode } from "react";

import { gsap, MOTION_OK, SplitText, useGSAP } from "@/lib/motion";

export function Chapter({
  number,
  kicker,
  title,
  intro,
  children,
  id,
}: {
  number: number;
  kicker: string;
  title: string;
  intro?: ReactNode;
  children: ReactNode;
  id: string;
}) {
  return (
    <section id={id} aria-labelledby={`${id}-title`} className="relative mx-auto max-w-[80rem] scroll-mt-20 px-4 py-24 sm:px-6 sm:py-32 lg:px-8">
      <ChapterTitle number={number} kicker={kicker} title={title} intro={intro} id={id} />
      <div className="mt-14">{children}</div>
    </section>
  );
}

export function ChapterTitle({
  number,
  kicker,
  title,
  intro,
  id,
  align = "left",
}: {
  number: number;
  kicker: string;
  title: string;
  intro?: ReactNode;
  id: string;
  align?: "left" | "center";
}) {
  const root = useRef<HTMLElement>(null);
  useGSAP(
    () => {
      const media = gsap.matchMedia();
      media.add(MOTION_OK, () => {
        const split = SplitText.create("[data-chapter-title]", { type: "lines,words", mask: "lines" });
        const timeline = gsap.timeline({ scrollTrigger: { trigger: root.current, start: "top 80%", once: true } });
        timeline
          .from("[data-chapter-kicker]", { y: 12, opacity: 0, duration: 0.6, ease: "power3.out" })
          .from(split.words, { yPercent: 110, duration: 0.9, ease: "power4.out", stagger: 0.035 }, 0.05)
          .from("[data-chapter-intro]", { y: 16, opacity: 0, duration: 0.8, ease: "power3.out" }, 0.35);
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
  const centered = align === "center";
  return (
    <header ref={root} className={centered ? "mx-auto max-w-3xl text-center" : "max-w-3xl"}>
      <p data-chapter-kicker className={`inline-flex items-center gap-2.5 text-sm font-medium text-gold ${centered ? "justify-center" : ""}`}>
        <span className="flex h-6 w-6 items-center justify-center rounded-md border border-gold/40 bg-gold/10 font-mono text-[0.6875rem]">
          {String(number).padStart(2, "0")}
        </span>
        {kicker}
      </p>
      <h2 id={`${id}-title`} data-chapter-title className="heading mt-4 text-[2.25rem] text-ink sm:text-[3rem]">
        {title}
      </h2>
      {intro ? (
        <div data-chapter-intro className={`prose-measure mt-5 text-[1.0625rem] leading-relaxed text-ink-2 sm:text-lg ${centered ? "mx-auto" : ""}`}>
          {intro}
        </div>
      ) : null}
    </header>
  );
}

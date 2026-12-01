import { useRef, type ReactNode } from "react";

import { gsap, MOTION_OK, SplitText, useGSAP } from "@/lib/motion";

export function Chapter({
  number,
  title,
  intro,
  children,
  id,
}: {
  number: number;
  title: string;
  intro?: ReactNode;
  children: ReactNode;
  id: string;
}) {
  return (
    <section id={id} aria-labelledby={`${id}-title`} className="relative mx-auto max-w-[90rem] px-4 pt-32 sm:px-8 sm:pt-44">
      <ChapterTitle number={number} title={title} intro={intro} id={id} />
      <div className="mt-14">{children}</div>
    </section>
  );
}

export function ChapterTitle({
  number,
  title,
  intro,
  id,
}: {
  number: number;
  title: string;
  intro?: ReactNode;
  id: string;
}) {
  const root = useRef<HTMLElement>(null);
  useGSAP(
    () => {
      const media = gsap.matchMedia();
      media.add(MOTION_OK, () => {
        const split = SplitText.create("[data-chapter-title]", { type: "lines,words", mask: "lines" });
        gsap.from(split.words, {
          yPercent: 115,
          rotate: 4,
          ease: "power3.out",
          stagger: 0.05,
          duration: 1,
          scrollTrigger: { trigger: root.current, start: "top 82%", once: true },
        });
        gsap.fromTo(
          "[data-chapter-number]",
          { yPercent: 35 },
          { yPercent: -35, ease: "none", scrollTrigger: { trigger: root.current, start: "top bottom", end: "bottom top", scrub: true } },
        );
        gsap.from("[data-chapter-rule]", {
          scaleX: 0,
          transformOrigin: "left",
          duration: 1.4,
          ease: "power3.inOut",
          scrollTrigger: { trigger: root.current, start: "top 85%", once: true },
        });
        const intro = root.current?.querySelector("[data-chapter-intro]");
        const words = intro ? SplitText.create(intro, { type: "words" }) : null;
        if (intro && words) {
          gsap.fromTo(
            words.words,
            { opacity: 0.16 },
            {
              opacity: 1,
              stagger: 0.03,
              ease: "none",
              scrollTrigger: { trigger: intro, start: "top 85%", end: "bottom 55%", scrub: true },
            },
          );
        }
        return () => {
          split.revert();
          words?.revert();
        };
      });
      return () => {
        media.revert();
      };
    },
    { scope: root },
  );
  return (
    <header ref={root} className="relative">
      <span
        data-chapter-number
        aria-hidden="true"
        className="massive outline-type pointer-events-none absolute -top-[0.42em] right-0 text-[clamp(7rem,22vw,22rem)] text-rule select-none"
      >
        {String(number).padStart(2, "0")}
      </span>
      <div className="relative">
        <span data-chapter-rule aria-hidden="true" className="mb-6 block h-px w-full max-w-[38rem] bg-ink-3/50" />
        <h2 id={`${id}-title`} data-chapter-title className="massive max-w-[15ch] text-[clamp(2.6rem,6.4vw,6.25rem)]">
          {title}
        </h2>
        {intro ? (
          <div data-chapter-intro className="prose-measure mt-7 text-[1.25rem] leading-relaxed text-ink sm:text-[1.375rem]">
            {intro}
          </div>
        ) : null}
      </div>
    </header>
  );
}

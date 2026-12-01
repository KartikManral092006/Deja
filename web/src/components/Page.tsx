import { useRef, type ReactNode } from "react";

import { gsap, MOTION_OK, SplitText, useGSAP } from "@/lib/motion";

export function Page({ children }: { children: ReactNode }) {
  return <div className="mx-auto max-w-[90rem] px-4 pt-12 pb-6 sm:px-8 sm:pt-20">{children}</div>;
}

export function PageIntro({ title, children }: { title: string; children: ReactNode }) {
  const root = useRef<HTMLDivElement>(null);
  useGSAP(
    () => {
      const media = gsap.matchMedia();
      media.add(MOTION_OK, () => {
        const split = SplitText.create("[data-page-title]", { type: "chars", mask: "chars" });
        gsap.from(split.chars, { yPercent: 120, duration: 1.1, ease: "power4.out", stagger: 0.035, delay: 0.55 });
        gsap.from("[data-page-lede]", { y: 24, opacity: 0, duration: 1, ease: "power3.out", delay: 0.85 });
        gsap.from("[data-page-rule]", { scaleX: 0, transformOrigin: "left", duration: 1.4, ease: "power3.inOut", delay: 0.6 });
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
    <div ref={root} className="mb-12">
      <h1 data-page-title className="massive text-[clamp(3.5rem,11vw,10rem)]">
        {title}
      </h1>
      <span data-page-rule aria-hidden="true" className="mt-6 block h-px w-full bg-rule" />
      <div data-page-lede className="prose-measure mt-6 text-[1.1875rem] leading-relaxed text-ink-2">
        {children}
      </div>
    </div>
  );
}

export function Section({ title, intro, children, id }: { title: string; intro?: ReactNode; children: ReactNode; id?: string }) {
  return (
    <section className="mt-20" aria-labelledby={id}>
      <h2 id={id} className="massive text-[clamp(2.25rem,4.4vw,3.75rem)]">
        {title}
      </h2>
      {intro ? <div className="prose-measure mt-3 text-[1.0625rem] text-ink-2">{intro}</div> : null}
      <div className="mt-8">{children}</div>
    </section>
  );
}

export function Filters({ children }: { children: ReactNode }) {
  return <div className="mb-10 flex flex-wrap items-center gap-x-6 gap-y-3">{children}</div>;
}

import { useRef, useState } from "react";

import { configName } from "@/content/labels";
import { gsap, prefersReducedMotion, useGSAP } from "@/lib/motion";

export type Bar = { key: string; value: number; label: string; detail: string };

export function BarChart({
  title,
  better,
  bars,
  max,
  lead,
}: {
  title: string;
  better: string;
  bars: readonly Bar[];
  max: number;
  lead: string;
}) {
  const root = useRef<HTMLElement>(null);
  const [active, setActive] = useState<string | null>(null);

  useGSAP(
    () => {
      if (prefersReducedMotion()) return;
      gsap.from("[data-fill]", {
        scaleX: 0,
        duration: 0.9,
        ease: "power3.out",
        stagger: 0.07,
        scrollTrigger: { trigger: root.current, start: "top 88%", once: true },
      });
    },
    { scope: root },
  );

  const shown = bars.find((bar) => bar.key === active);
  return (
    <figure ref={root} className="panel m-0 min-w-0 p-5">
      <figcaption className="mb-4 flex flex-wrap items-baseline justify-between gap-x-4 gap-y-1">
        <span className="subheading text-[1.0625rem]">{title}</span>
        <span className="text-sm text-ink-3">{better}</span>
      </figcaption>
      <div className="flex flex-col gap-2.5">
        {bars.map((bar) => {
          const share = max > 0 ? Math.min(1, bar.value / max) : 0;
          return (
            <div
              key={bar.key}
              tabIndex={0}
              role="img"
              aria-label={`${bar.key}, ${configName(bar.key)}: ${bar.label}. ${bar.detail}`}
              onPointerEnter={() => {
                setActive(bar.key);
              }}
              onPointerLeave={() => {
                setActive(null);
              }}
              onFocus={() => {
                setActive(bar.key);
              }}
              onBlur={() => {
                setActive(null);
              }}
              className="grid grid-cols-[minmax(6.5rem,10rem)_1fr] items-center gap-3 rounded-md py-0.5 outline-offset-4"
            >
              <span className="flex min-w-0 items-baseline gap-1.5 text-[0.9375rem]">
                <span className="font-semibold">{bar.key.length === 1 ? bar.key : ""}</span>
                <span className={`truncate ${bar.key === lead ? "font-semibold text-ink" : "text-ink-2"}`}>
                  {configName(bar.key)}
                </span>
              </span>
              <span className="relative block h-4">
                <span
                  data-fill
                  className={`absolute inset-y-0 left-0 block origin-left rounded-r-[4px] transition-[width] duration-700 ease-out ${
                    bar.key === lead ? "bg-bar-lead" : "bg-bar"
                  }`}
                  style={{ width: `calc((100% - 3.5rem) * ${share.toFixed(4)})`, minWidth: share > 0 ? 2 : 0 }}
                />
                <span
                  className="figure absolute top-1/2 -translate-y-1/2 pl-2 text-[0.9375rem] transition-[left] duration-700 ease-out"
                  style={{ left: `calc((100% - 3.5rem) * ${share.toFixed(4)})` }}
                >
                  {bar.label}
                </span>
              </span>
            </div>
          );
        })}
      </div>
      <p aria-live="polite" className="mt-4 min-h-[2.75rem] border-t border-rule pt-3 text-sm text-ink-2">
        {shown ? (
          <>
            <span className="font-semibold text-ink">{configName(shown.key)}: </span>
            {shown.detail}
          </>
        ) : (
          "Point at a bar for the counts behind it."
        )}
      </p>
    </figure>
  );
}

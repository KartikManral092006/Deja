import { useReducedMotion } from "@/lib/motion";
import ScrollVelocity from "@/vendor/ScrollVelocity";

export function Marquee({ lines, label }: { lines: readonly string[]; label: string }) {
  const reduced = useReducedMotion();
  return (
    <div className="relative overflow-hidden border-y border-rule py-5 sm:py-7">
      <p className="sr-only">{label}</p>
      <div aria-hidden="true" className="text-ink">
        <ScrollVelocity
          texts={[...lines]}
          velocity={reduced ? 0 : 40}
          numCopies={4}
          className="massive px-6 leading-[1.08]"
          fontSize="clamp(2.25rem, 6.5vw, 6rem)"
          separator={<Separator />}
          outlineAlternate
          fadeEdges
          skewWithVelocity={reduced ? 0 : 6}
          velocityMapping={{ input: [0, 1200], output: [0, 6] }}
        />
      </div>
    </div>
  );
}

function Separator() {
  return (
    <svg viewBox="0 0 32 32" className="mx-6 inline-block h-[0.5em] w-[0.5em] align-middle" aria-hidden="true">
      <circle cx="16" cy="16" r="14" fill="none" stroke="var(--trust-transcript)" strokeWidth="2" />
      <circle cx="16" cy="16" r="9.5" fill="none" stroke="var(--trust-claim)" strokeWidth="2" />
      <circle cx="16" cy="16" r="5" fill="none" stroke="var(--trust-observed)" strokeWidth="2" />
      <circle cx="16" cy="16" r="2" fill="var(--trust-pattern)" />
    </svg>
  );
}

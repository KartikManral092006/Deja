import { useLenis } from "lenis/react";
import { motion, useSpring } from "motion/react";
import { useEffect, useRef, useState, type PointerEvent, type ReactNode } from "react";

import { gsap, useFinePointer, useReducedMotion } from "@/lib/motion";

export function Grain() {
  return <div aria-hidden="true" className="grain" />;
}

export function ScrollProgress() {
  const bar = useRef<HTMLDivElement>(null);
  useLenis((lenis) => {
    if (bar.current) bar.current.style.transform = `scaleX(${lenis.progress.toFixed(4)})`;
  });
  return (
    <div aria-hidden="true" className="pointer-events-none fixed inset-x-0 top-0 z-[60] h-0.5">
      <div ref={bar} className="h-full origin-left scale-x-0 bg-gradient-to-r from-claim via-observed to-pattern" />
    </div>
  );
}

export function CursorHalo() {
  const fine = useFinePointer();
  const reduced = useReducedMotion();
  const ring = useRef<HTMLDivElement>(null);
  const dot = useRef<HTMLDivElement>(null);
  const [label, setLabel] = useState("");
  const [active, setActive] = useState(false);
  const [shown, setShown] = useState(false);

  useEffect(() => {
    if (!fine || reduced || !ring.current || !dot.current) return undefined;
    const ringX = gsap.quickTo(ring.current, "x", { duration: 0.5, ease: "power3.out" });
    const ringY = gsap.quickTo(ring.current, "y", { duration: 0.5, ease: "power3.out" });
    const dotX = gsap.quickTo(dot.current, "x", { duration: 0.1, ease: "power2.out" });
    const dotY = gsap.quickTo(dot.current, "y", { duration: 0.1, ease: "power2.out" });
    const move = (event: globalThis.PointerEvent) => {
      ringX(event.clientX);
      ringY(event.clientY);
      dotX(event.clientX);
      dotY(event.clientY);
      setShown(true);
    };
    const over = (event: globalThis.PointerEvent) => {
      const target = event.target instanceof Element ? event.target.closest("a, button, input, label, [data-cursor]") : null;
      setActive(target !== null);
      setLabel(target?.getAttribute("data-cursor") ?? "");
    };
    const leave = () => {
      setShown(false);
    };
    window.addEventListener("pointermove", move, { passive: true });
    window.addEventListener("pointerover", over, { passive: true });
    document.documentElement.addEventListener("pointerleave", leave);
    return () => {
      window.removeEventListener("pointermove", move);
      window.removeEventListener("pointerover", over);
      document.documentElement.removeEventListener("pointerleave", leave);
    };
  }, [fine, reduced]);

  if (!fine || reduced) return null;
  return (
    <div
      aria-hidden="true"
      className={`pointer-events-none fixed inset-0 z-[95] text-white mix-blend-difference transition-opacity duration-300 ${shown ? "opacity-100" : "opacity-0"}`}
    >
      <div ref={ring} className="absolute top-0 left-0">
        <div className="cursor-ring flex -translate-x-1/2 -translate-y-1/2 items-center justify-center" data-active={active || label !== ""}>
          {label ? <span className="text-[0.6875rem] font-semibold tracking-wide whitespace-nowrap">{label}</span> : null}
        </div>
      </div>
      <div ref={dot} className="absolute top-0 left-0">
        <div className="h-1.5 w-1.5 -translate-x-1/2 -translate-y-1/2 rounded-full bg-current" />
      </div>
    </div>
  );
}

export function Magnetic({ children, strength = 0.3, className = "" }: { children: ReactNode; strength?: number; className?: string }) {
  const reduced = useReducedMotion();
  const x = useSpring(0, { stiffness: 240, damping: 16, mass: 0.4 });
  const y = useSpring(0, { stiffness: 240, damping: 16, mass: 0.4 });
  const pull = (event: PointerEvent<HTMLSpanElement>) => {
    if (reduced || event.pointerType !== "mouse") return;
    const box = event.currentTarget.getBoundingClientRect();
    x.set((event.clientX - (box.left + box.width / 2)) * strength);
    y.set((event.clientY - (box.top + box.height / 2)) * strength);
  };
  const release = () => {
    x.set(0);
    y.set(0);
  };
  return (
    <motion.span style={{ x, y }} onPointerMove={pull} onPointerLeave={release} className={`inline-flex ${className}`}>
      {children}
    </motion.span>
  );
}

export function RollText({ children }: { children: string }) {
  return (
    <span className="relative block overflow-hidden">
      <span className="block transition-transform duration-500 ease-[var(--ease-cinema)] group-hover:-translate-y-full">{children}</span>
      <span aria-hidden="true" className="absolute inset-0 block translate-y-full transition-transform duration-500 ease-[var(--ease-cinema)] group-hover:translate-y-0">
        {children}
      </span>
    </span>
  );
}

export function CinemaButton({
  children,
  onClick,
  href,
  variant = "primary",
  cursor,
}: {
  children: string;
  onClick?: () => void;
  href?: string;
  variant?: "primary" | "ghost";
  cursor?: string;
}) {
  const look =
    variant === "primary"
      ? "bg-ink text-paper before:bg-accent"
      : "border border-rule bg-sheet/70 text-ink backdrop-blur before:bg-ink/8";
  const className = `group relative isolate inline-flex overflow-hidden rounded-full px-6 py-3.5 text-[0.9375rem] font-semibold before:absolute before:inset-0 before:-z-10 before:origin-bottom before:scale-y-0 before:rounded-full before:transition-transform before:duration-500 before:ease-[var(--ease-cinema)] hover:before:scale-y-100 ${look}`;
  return (
    <Magnetic>
      {href ? (
        <a href={href} onClick={onClick} className={className} data-cursor={cursor}>
          <RollText>{children}</RollText>
        </a>
      ) : (
        <button type="button" onClick={onClick} className={className} data-cursor={cursor}>
          <RollText>{children}</RollText>
        </button>
      )}
    </Magnetic>
  );
}

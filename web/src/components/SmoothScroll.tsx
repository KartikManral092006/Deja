import { ReactLenis, useLenis, type LenisRef } from "lenis/react";
import { useEffect, useRef, type ReactNode } from "react";

import { gsap, ScrollTrigger } from "@/lib/motion";

export function SmoothScroll({ children }: { children: ReactNode }) {
  const lenis = useRef<LenisRef>(null);

  useEffect(() => {
    const update = (time: number) => {
      lenis.current?.lenis?.raf(time * 1000);
    };
    gsap.ticker.add(update);
    gsap.ticker.lagSmoothing(0);
    return () => {
      gsap.ticker.remove(update);
    };
  }, []);

  return (
    <ReactLenis root ref={lenis} options={{ autoRaf: false, lerp: 0.11, anchors: false }}>
      <ScrollSync />
      {children}
    </ReactLenis>
  );
}

function ScrollSync() {
  useLenis(() => {
    ScrollTrigger.update();
  });
  return null;
}

export function useScrollToTop(key: string): void {
  const lenis = useLenis();
  useEffect(() => {
    if (lenis) lenis.scrollTo(0, { immediate: true, force: true });
    else window.scrollTo(0, 0);
    ScrollTrigger.refresh();
  }, [key, lenis]);
}

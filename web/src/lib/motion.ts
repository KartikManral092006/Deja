import { useGSAP } from "@gsap/react";
import gsap from "gsap";
import { ScrollTrigger } from "gsap/ScrollTrigger";
import { SplitText } from "gsap/SplitText";
import { useSyncExternalStore } from "react";

gsap.registerPlugin(ScrollTrigger, SplitText, useGSAP);

export const CINEMA_EASE = [0.76, 0, 0.24, 1] as const;

const REDUCE_QUERY = "(prefers-reduced-motion: reduce)";
const FINE_QUERY = "(pointer: fine) and (hover: hover)";
const WIDE_QUERY = "(min-width: 1024px)";

function subscribeTo(query: string) {
  return (onChange: () => void) => {
    const media = window.matchMedia(query);
    media.addEventListener("change", onChange);
    return () => {
      media.removeEventListener("change", onChange);
    };
  };
}

const subscribeReduce = subscribeTo(REDUCE_QUERY);
const subscribeFine = subscribeTo(FINE_QUERY);
const subscribeWide = subscribeTo(WIDE_QUERY);

export function prefersReducedMotion(): boolean {
  return window.matchMedia(REDUCE_QUERY).matches;
}

export function useReducedMotion(): boolean {
  return useSyncExternalStore(subscribeReduce, prefersReducedMotion);
}

export function useFinePointer(): boolean {
  return useSyncExternalStore(subscribeFine, () => window.matchMedia(FINE_QUERY).matches);
}

export function useWideScreen(): boolean {
  return useSyncExternalStore(subscribeWide, () => window.matchMedia(WIDE_QUERY).matches);
}

export const CINEMATIC = `${WIDE_QUERY} and (prefers-reduced-motion: no-preference)`;
export const MOTION_OK = "(prefers-reduced-motion: no-preference)";

export { gsap, ScrollTrigger, SplitText, useGSAP };

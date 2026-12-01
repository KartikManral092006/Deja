import { motion } from "motion/react";
import type { ReactNode } from "react";

import { ScrollTrigger, useReducedMotion } from "@/lib/motion";

const EASE = [0.22, 1, 0.36, 1] as const;

export function PageFrame({ children }: { children: ReactNode }) {
  const reduced = useReducedMotion();
  if (reduced) return <>{children}</>;
  return (
    <motion.div
      initial={{ opacity: 0, y: 12 }}
      animate={{ opacity: 1, y: 0, transition: { duration: 0.5, ease: EASE } }}
      exit={{ opacity: 0, y: -8, transition: { duration: 0.25, ease: EASE } }}
      onAnimationComplete={() => {
        ScrollTrigger.refresh();
      }}
    >
      {children}
    </motion.div>
  );
}

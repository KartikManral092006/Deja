import { lazy, Suspense } from "react";

import { FlatRosette } from "@/components/FlatRosette";
import type { RosetteProps } from "@/components/Rosette";

const loadRosette = () => import("@/components/Rosette");
const WebGLRosette = lazy(loadRosette);

export function prefetchRosette(): void {
  void loadRosette();
}

export function RosetteView(props: RosetteProps) {
  return (
    <Suspense
      fallback={
        <div className={props.className} role="img" aria-label={props.label}>
          <div className={props.fallbackClassName ?? "h-full w-full"}>
            <FlatRosette colors={props.colors} />
          </div>
        </div>
      }
    >
      <WebGLRosette {...props} />
    </Suspense>
  );
}

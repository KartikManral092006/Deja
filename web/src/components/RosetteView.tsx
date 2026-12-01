import { lazy, Suspense } from "react";

import { FlatRosette } from "@/components/FlatRosette";
import type { RosetteProps } from "@/components/Rosette";

const WebGLRosette = lazy(() => import("@/components/Rosette"));

export function RosetteView(props: RosetteProps) {
  return (
    <Suspense
      fallback={
        <div className={props.className} role="img" aria-label={props.label}>
          <FlatRosette colors={props.colors} />
        </div>
      }
    >
      <WebGLRosette {...props} />
    </Suspense>
  );
}

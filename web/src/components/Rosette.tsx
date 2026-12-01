import { Canvas, useFrame } from "@react-three/fiber";
import { useEffect, useMemo, useRef, useState, type RefObject } from "react";
import { BufferAttribute, BufferGeometry, type Group, LineBasicMaterial, LineLoop } from "three";

import { FlatRosette } from "@/components/FlatRosette";
import { RINGS, strand, type RingSpec, type TrustRing } from "@/lib/guilloche";
import type { RingColors } from "@/lib/tokens";

export type RosetteState = { spread: number; focus: number };

export type RosetteProps = {
  colors: RingColors;
  state: RefObject<RosetteState>;
  reducedMotion: boolean;
  label: string;
  className?: string;
};

const POINTS = 540;
const SPREAD_DEPTH: Record<TrustRing, number> = { patterns: 0.9, observed: 0.3, claims: -0.3, transcripts: -1.4 };
const FOCUS_ORDER: readonly TrustRing[] = ["transcripts", "claims", "observed", "patterns"];

export default function Rosette({ colors, state, reducedMotion, label, className = "" }: RosetteProps) {
  const host = useRef<HTMLDivElement>(null);
  const visible = useVisible(host);
  return (
    <div ref={host} className={`relative ${className}`} role="img" aria-label={label}>
      <Canvas
        dpr={[1, 2]}
        camera={{ position: [0, 0, 5.4], fov: 42 }}
        gl={{ antialias: true, alpha: true, powerPreference: "low-power" }}
        frameloop={visible ? "always" : "demand"}
        fallback={<FlatRosette colors={colors} />}
      >
        <RosetteScene colors={colors} state={state} reducedMotion={reducedMotion} />
      </Canvas>
    </div>
  );
}

function RosetteScene({ colors, state, reducedMotion }: Omit<RosetteProps, "label" | "className">) {
  const whole = useRef<Group>(null);
  const rings = useRef<(Group | null)[]>([]);
  const lines = useMemo(() => RINGS.map((spec) => buildRing(spec)), []);

  useEffect(() => {
    for (const [index, spec] of RINGS.entries()) {
      for (const line of strandsOf(rings.current[index])) line.material.color.set(colors[spec.ring]);
    }
  }, [colors]);

  useEffect(
    () => () => {
      for (const ring of rings.current) {
        for (const line of strandsOf(ring)) {
          line.geometry.dispose();
          line.material.dispose();
        }
      }
    },
    [],
  );

  useFrame(({ clock, pointer }, delta) => {
    const { spread, focus } = state.current;
    const time = reducedMotion ? 0 : clock.elapsedTime;
    const ease = reducedMotion ? 1 : 1 - Math.exp(-delta * 4);
    for (const [index, spec] of RINGS.entries()) {
      const ring = rings.current[index];
      if (!ring) continue;
      ring.rotation.z = time * spec.speed;
      ring.position.z += (spread * SPREAD_DEPTH[spec.ring] - ring.position.z) * ease;
      const focusIndex = FOCUS_ORDER.indexOf(spec.ring);
      const distance = focus < 0 ? 0 : Math.min(1, Math.abs(focus - focusIndex));
      const quarantine = spec.ring === "transcripts" ? spread * 0.35 : 0;
      const target = Math.max(0.1, (0.62 - quarantine) * (1 - distance * 0.75));
      for (const line of strandsOf(ring)) {
        line.material.opacity += (target - line.material.opacity) * ease;
      }
    }
    const group = whole.current;
    if (group) {
      const tiltX = -spread * 0.95 + (reducedMotion ? 0 : pointer.y * 0.12);
      const tiltY = spread * 0.35 + (reducedMotion ? 0 : pointer.x * 0.18);
      group.rotation.x += (tiltX - group.rotation.x) * ease;
      group.rotation.y += (tiltY - group.rotation.y) * ease;
      const scale = 1 - spread * 0.2;
      group.scale.setScalar(group.scale.x + (scale - group.scale.x) * ease);
    }
  });

  return (
    <group ref={whole}>
      {RINGS.map((spec, index) => (
        <group
          key={spec.ring}
          ref={(node) => {
            rings.current[index] = node;
          }}
        >
          {(lines[index] ?? []).map((line) => (
            <primitive key={line.uuid} object={line} />
          ))}
        </group>
      ))}
      <mesh>
        <circleGeometry args={[0.07, 48]} />
        <meshBasicMaterial color={colors.ink} />
      </mesh>
    </group>
  );
}

type Strand = LineLoop<BufferGeometry, LineBasicMaterial>;

function strandsOf(ring: Group | null | undefined): Strand[] {
  return (ring?.children ?? []).filter((child): child is Strand => child instanceof LineLoop);
}

function buildRing(spec: RingSpec): Strand[] {
  return Array.from({ length: spec.strands }, (_, index) => {
    const geometry = new BufferGeometry();
    geometry.setAttribute("position", new BufferAttribute(strand(spec, index, POINTS), 3));
    const material = new LineBasicMaterial({ transparent: true, opacity: 0.62, depthWrite: false });
    return new LineLoop(geometry, material);
  });
}

function useVisible(target: RefObject<HTMLElement | null>): boolean {
  const [visible, setVisible] = useState(false);
  useEffect(() => {
    const node = target.current;
    if (!node) return undefined;
    const observer = new IntersectionObserver(
      (entries) => {
        setVisible(entries.some((entry) => entry.isIntersecting));
      },
      { rootMargin: "120px" },
    );
    observer.observe(node);
    return () => {
      observer.disconnect();
    };
  }, [target]);
  return visible;
}

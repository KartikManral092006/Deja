import { Canvas, useFrame, type ThreeEvent } from "@react-three/fiber";
import { useEffect, useMemo, useRef, useState, type RefObject } from "react";
import { BufferAttribute, BufferGeometry, type Group, LineBasicMaterial, LineLoop, type MeshBasicMaterial, Vector3 } from "three";

import { FlatRosette } from "@/components/FlatRosette";
import { RINGS, strand, type RingSpec, type TrustRing } from "@/lib/guilloche";
import { gsap } from "@/lib/motion";
import type { RingColors } from "@/lib/tokens";

export type RosetteState = { spread: number; focus: number; zoom?: number };

export type RosetteProps = {
  colors: RingColors;
  state: RefObject<RosetteState>;
  reducedMotion: boolean;
  label: string;
  className?: string;
  interactive?: boolean;
  onHoverRing?: (ring: TrustRing | null) => void;
  offsetX?: number;
  fallbackClassName?: string;
};

type Drag = { active: boolean; x: number; y: number; lastX: number; lastY: number };

const POINTS = 540;
const CAMERA_Z = 5.4;
const SPREAD_DEPTH: Record<TrustRing, number> = { patterns: 0.9, observed: 0.3, claims: -0.3, transcripts: -1.4 };
const FOCUS_ORDER: readonly TrustRing[] = ["transcripts", "claims", "observed", "patterns"];

export default function Rosette({
  colors,
  state,
  reducedMotion,
  label,
  className = "",
  interactive = false,
  onHoverRing,
  offsetX = 0,
  fallbackClassName = "h-full w-full",
}: RosetteProps) {
  const host = useRef<HTMLDivElement>(null);
  const drag = useRef<Drag>({ active: false, x: 0, y: 0, lastX: 0, lastY: 0 });
  const visible = useVisible(host);
  return (
    <div
      ref={host}
      className={`relative ${interactive ? "cursor-grab touch-pan-y active:cursor-grabbing" : ""} ${className}`}
      role="img"
      aria-label={label}
      data-cursor={interactive ? "Drag" : undefined}
      onPointerDown={(event) => {
        if (!interactive || event.pointerType !== "mouse") return;
        gsap.killTweensOf(drag.current);
        drag.current = { ...drag.current, active: true, lastX: event.clientX, lastY: event.clientY };
        event.currentTarget.setPointerCapture(event.pointerId);
      }}
      onPointerMove={(event) => {
        const current = drag.current;
        if (!current.active) return;
        current.x += (event.clientX - current.lastX) * 0.006;
        current.y += (event.clientY - current.lastY) * 0.006;
        current.lastX = event.clientX;
        current.lastY = event.clientY;
      }}
      onPointerUp={() => {
        release(drag.current);
      }}
      onPointerCancel={() => {
        release(drag.current);
      }}
    >
      <Canvas
        dpr={[1, 2]}
        camera={{ position: [0, 0, CAMERA_Z], fov: 42 }}
        gl={{ antialias: true, alpha: true, powerPreference: "high-performance" }}
        frameloop={visible ? "always" : "demand"}
        fallback={
          <div className={fallbackClassName}>
            <FlatRosette colors={colors} />
          </div>
        }
      >
        <RosetteScene
          colors={colors}
          state={state}
          reducedMotion={reducedMotion}
          drag={drag}
          interactive={interactive}
          onHoverRing={onHoverRing}
          offsetX={offsetX}
        />
      </Canvas>
    </div>
  );
}

function RosetteScene({
  colors,
  state,
  reducedMotion,
  drag,
  interactive,
  onHoverRing,
  offsetX,
}: {
  colors: RingColors;
  state: RefObject<RosetteState>;
  reducedMotion: boolean;
  drag: RefObject<Drag>;
  interactive: boolean;
  onHoverRing: ((ring: TrustRing | null) => void) | undefined;
  offsetX: number;
}) {
  const stage = useRef<Group>(null);
  const whole = useRef<Group>(null);
  const rings = useRef<(Group | null)[]>([]);
  const hovered = useRef(-1);
  const core = useRef<MeshBasicMaterial>(null);
  const lines = useMemo(() => RINGS.map((spec) => buildRing(spec)), []);
  const probe = useMemo(() => new Vector3(), []);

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

  const hover = (event: ThreeEvent<PointerEvent> | ThreeEvent<MouseEvent>) => {
    if (!interactive || !whole.current) return;
    const local = whole.current.worldToLocal(probe.copy(event.point));
    const radius = Math.hypot(local.x, local.y);
    const ring = RINGS.find((spec) => Math.abs(radius - spec.radius) <= spec.swing + spec.ripple + 0.06);
    const index = ring ? FOCUS_ORDER.indexOf(ring.ring) : -1;
    if (index !== hovered.current) {
      hovered.current = index;
      onHoverRing?.(ring?.ring ?? null);
    }
  };

  useFrame(({ clock, pointer }, delta) => {
    const { spread, focus, zoom = 0 } = state.current;
    const time = reducedMotion ? 0 : clock.elapsedTime;
    const ease = reducedMotion ? 1 : 1 - Math.exp(-delta * 4);
    const activeFocus = hovered.current >= 0 ? hovered.current : focus;
    for (const [index, spec] of RINGS.entries()) {
      const ring = rings.current[index];
      if (!ring) continue;
      ring.rotation.z = time * spec.speed * (1 + zoom * 6);
      ring.position.z += (spread * SPREAD_DEPTH[spec.ring] - ring.position.z) * ease;
      const focusIndex = FOCUS_ORDER.indexOf(spec.ring);
      const distance = activeFocus < 0 ? 0 : Math.min(1, Math.abs(activeFocus - focusIndex));
      const quarantine = spec.ring === "transcripts" ? spread * 0.35 : 0;
      const target = Math.max(0.08, (0.62 - quarantine) * (1 - distance * 0.8));
      for (const line of strandsOf(ring)) {
        line.material.opacity += (target - line.material.opacity) * ease;
      }
    }
    const turn = drag.current;
    const group = whole.current;
    if (group) {
      const tiltX = -spread * 0.95 + (reducedMotion ? 0 : pointer.y * 0.12) + turn.y;
      const tiltY = spread * 0.35 + (reducedMotion ? 0 : pointer.x * 0.18) + turn.x;
      group.rotation.x += (tiltX - group.rotation.x) * ease;
      group.rotation.y += (tiltY - group.rotation.y) * ease;
      const scale = 1 - spread * 0.2;
      group.scale.setScalar(group.scale.x + (scale - group.scale.x) * ease);
      const depth = zoom * 3.1;
      group.position.z += (depth - group.position.z) * (reducedMotion ? 1 : 1 - Math.exp(-delta * 8));
    }
    if (core.current) core.current.opacity = Math.max(0, 1 - zoom * 3);
    if (stage.current) stage.current.position.x = offsetX * (1 - zoom);
  });

  return (
    <group ref={stage}>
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
        <meshBasicMaterial ref={core} color={colors.ink} transparent />
      </mesh>
      {interactive ? (
        <mesh
          onPointerMove={hover}
          onClick={hover}
          onPointerOut={() => {
            if (hovered.current !== -1) {
              hovered.current = -1;
              onHoverRing?.(null);
            }
          }}
        >
          <circleGeometry args={[2.2, 64]} />
          <meshBasicMaterial transparent opacity={0} depthWrite={false} />
        </mesh>
      ) : null}
    </group>
    </group>
  );
}

function release(drag: Drag): void {
  drag.active = false;
  gsap.to(drag, { x: 0, y: 0, duration: 1.6, ease: "elastic.out(1, 0.45)" });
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

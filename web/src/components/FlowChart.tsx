import { useEffect, useRef, useState, type RefObject } from "react";

import type { Tone } from "@/content/labels";
import { Glyph, OUTCOME_GLYPH } from "@/components/marks";
import { count, percent } from "@/lib/format";
import { gsap, useGSAP, useReducedMotion } from "@/lib/motion";

export type FlowNode = { id: string; label: string; value: number; tone: Tone; children?: FlowNode[] };

type Placed = { node: FlowNode; depth: number; x: number; y: number; height: number };
type Link = { id: string; tone: Tone; path: string };
type Label = { id: string; x: number; y: number; width: number; align: "left" | "right"; value: number; text: string };

const NODE_WIDTH = 10;
const GAP = 22;
const ROOT_LABEL = 156;
const LEAF_LABEL = 196;
const LABEL_HEIGHT = 42;
const TOP_PAD = 40;
const COMPACT_BELOW = 760;

const TONE_FILL: Record<Tone, string> = {
  good: "var(--good)",
  warning: "var(--warning)",
  serious: "var(--serious)",
  critical: "var(--critical)",
  neutral: "var(--ink-3)",
};

export function FlowChart({ root, caption, height = 320 }: { root: FlowNode; caption: string; height?: number }) {
  const host = useRef<HTMLDivElement>(null);
  const width = useWidth(host);
  const reduced = useReducedMotion();
  const shown = useTweenedTree(root, reduced);
  const compact = width > 0 && width < COMPACT_BELOW;

  useGSAP(
    () => {
      if (reduced || compact || width === 0) return;
      gsap.from("[data-flow-reveal]", {
        clipPath: "inset(0 100% 0 0)",
        duration: 1.5,
        ease: "power2.inOut",
        scrollTrigger: { trigger: host.current, start: "top 85%", once: true },
      });
    },
    { scope: host, dependencies: [compact, width === 0] },
  );

  const endings = leaves(root);
  return (
    <figure className="m-0 min-w-0">
      <div ref={host} className="w-full">
        {width === 0 ? null : compact ? (
          <CompactFlow root={root} endings={endings} />
        ) : (
          <FlowSvg tree={shown} width={width} height={height} caption={caption} />
        )}
      </div>
      <table className="sr-only">
        <caption>{caption}</caption>
        <thead>
          <tr>
            <th scope="col">Ending</th>
            <th scope="col">Count</th>
          </tr>
        </thead>
        <tbody>
          {endings.map((node) => (
            <tr key={node.id}>
              <th scope="row">{node.label}</th>
              <td>{count(node.value)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </figure>
  );
}

function FlowSvg({ tree, width, height, caption }: { tree: FlowNode; width: number; height: number; caption: string }) {
  const { placed, links, labels } = layout(tree, width, height);
  return (
    <svg width={width} height={height + TOP_PAD} role="img" aria-label={caption} className="block overflow-visible">
      <g data-flow-reveal>
        {links.map((link) => (
          <path key={link.id} d={link.path} fill={TONE_FILL[link.tone]} opacity={0.24} />
        ))}
        {placed.map(({ node, x, y, height: nodeHeight }) => (
          <rect key={node.id} x={x} y={y} width={NODE_WIDTH} height={Math.max(2, nodeHeight)} rx={2} fill={TONE_FILL[node.tone]} />
        ))}
      </g>
      {labels.map((label) => (
        <foreignObject key={label.id} x={label.x} y={label.y} width={label.width} height={LABEL_HEIGHT}>
          <div className={`flex h-full flex-col justify-center ${label.align === "right" ? "items-end text-right" : "items-start"}`}>
            <div className="max-w-full rounded-md bg-sheet/85 px-1.5 py-0.5 leading-tight">
              <span className="figure block text-[1.0625rem]">{count(Math.round(label.value))}</span>
              <span className="block truncate text-[0.8125rem] text-ink-2">{label.text}</span>
            </div>
          </div>
        </foreignObject>
      ))}
    </svg>
  );
}

function CompactFlow({ root, endings }: { root: FlowNode; endings: FlowNode[] }) {
  return (
    <div>
      <p className="mb-2 text-[0.9375rem] text-ink-2">
        <span className="figure text-ink">{count(root.value)}</span> {root.label.toLowerCase()}
      </p>
      <div className="flex h-4 w-full overflow-hidden rounded-[4px]" aria-hidden="true">
        {endings.map((node) => (
          <span
            key={node.id}
            className="h-full border-r-2 border-sheet last:border-r-0"
            style={{ width: `${(100 * node.value) / Math.max(1, root.value)}%`, background: TONE_FILL[node.tone] }}
          />
        ))}
      </div>
      <ul className="mt-3 flex flex-col gap-2">
        {endings.map((node) => (
          <li key={node.id} className="flex items-center gap-2.5 text-[0.9375rem]">
            <Glyph tone={node.tone} glyph={OUTCOME_GLYPH[node.tone]} size="sm" />
            <span className="figure w-10 shrink-0 text-right">{count(node.value)}</span>
            <span className="text-ink-2">
              {node.label} <span className="text-ink-3">({percent(node.value, root.value)})</span>
            </span>
          </li>
        ))}
      </ul>
    </div>
  );
}

function layout(root: FlowNode, width: number, height: number): { placed: Placed[]; links: Link[]; labels: Label[] } {
  const depth = maxDepth(root);
  const column = depth > 0 ? (width - ROOT_LABEL - LEAF_LABEL - NODE_WIDTH) / depth : 0;
  const bottomAt = (scale: number) => Math.max(...arrange(root, scale, column).placed.map((item) => item.y + item.height));
  const slope = bottomAt(2) - bottomAt(1);
  const scale = slope > 0 ? (height - (bottomAt(1) - slope)) / slope : 0;
  const { placed, links } = arrange(root, Math.max(0, scale), column);
  return { placed, links, labels: spread(placed) };
}

function arrange(root: FlowNode, scale: number, column: number): { placed: Placed[]; links: Link[] } {
  const placed: Placed[] = [];
  const links: Link[] = [];
  const place = (node: FlowNode, level: number, top: number) => {
    const x = ROOT_LABEL + level * column;
    const children = node.children ?? [];
    placed.push({ node, depth: level, x, y: top, height: node.value * scale });
    let childTop = top;
    let outgoing = top;
    for (const child of children) {
      const childHeight = child.value * scale;
      if (child.value > 0) {
        links.push({ id: `${node.id}-${child.id}`, tone: child.tone, path: band(x + NODE_WIDTH, outgoing, x + column, childTop, childHeight) });
      }
      place(child, level + 1, childTop);
      outgoing += childHeight;
      childTop += childHeight + GAP;
    }
  };
  place(root, 0, TOP_PAD);
  return { placed, links };
}

function spread(placed: Placed[]): Label[] {
  const byDepth = new Map<number, Label[]>();
  const labels = placed.map(({ node, depth, x, y, height }) => {
    const middle = y + Math.max(2, height) / 2 - LABEL_HEIGHT / 2;
    const label: Label =
      depth === 0
        ? { id: node.id, x: 0, y: middle, width: ROOT_LABEL - 12, align: "right", value: node.value, text: node.label }
        : { id: node.id, x: x + NODE_WIDTH + 8, y: middle, width: LEAF_LABEL - 12, align: "left", value: node.value, text: node.label };
    byDepth.set(depth, [...(byDepth.get(depth) ?? []), label]);
    return label;
  });
  for (const column of byDepth.values()) {
    column.sort((left, right) => left.y - right.y);
    for (let index = 1; index < column.length; index += 1) {
      const previous = column[index - 1];
      const current = column[index];
      if (previous && current && current.y < previous.y + LABEL_HEIGHT) current.y = previous.y + LABEL_HEIGHT;
    }
  }
  return labels;
}

function band(x0: number, y0: number, x1: number, y1: number, thickness: number): string {
  const middle = (x0 + x1) / 2;
  return [
    `M${x0} ${y0}`,
    `C${middle} ${y0} ${middle} ${y1} ${x1} ${y1}`,
    `L${x1} ${y1 + thickness}`,
    `C${middle} ${y1 + thickness} ${middle} ${y0 + thickness} ${x0} ${y0 + thickness}`,
    "Z",
  ].join("");
}

function maxDepth(node: FlowNode): number {
  const children = node.children ?? [];
  return children.length ? 1 + Math.max(...children.map(maxDepth)) : 0;
}

export function leaves(node: FlowNode): FlowNode[] {
  const children = node.children ?? [];
  return children.length ? children.flatMap(leaves) : [node];
}

function flatten(node: FlowNode, into: Record<string, number> = {}): Record<string, number> {
  into[node.id] = node.value;
  for (const child of node.children ?? []) flatten(child, into);
  return into;
}

function withValues(node: FlowNode, values: Record<string, number>): FlowNode {
  return { ...node, value: values[node.id] ?? node.value, children: node.children?.map((child) => withValues(child, values)) };
}

function useTweenedTree(root: FlowNode, reduced: boolean): FlowNode {
  const key = JSON.stringify(flatten(root));
  const [values, setValues] = useState<Record<string, number>>(() => flatten(root));
  const shown = useRef(values);

  useEffect(() => {
    if (reduced) return undefined;
    const goal = JSON.parse(key) as Record<string, number>;
    const state: Record<string, number> = { ...goal, ...shown.current };
    const tween = gsap.to(state, {
      ...goal,
      duration: 0.8,
      ease: "power2.inOut",
      onUpdate: () => {
        shown.current = { ...state };
        setValues({ ...state });
      },
    });
    return () => {
      tween.kill();
    };
  }, [key, reduced]);

  return reduced ? root : withValues(root, values);
}

function useWidth(target: RefObject<HTMLElement | null>): number {
  const [width, setWidth] = useState(0);
  useEffect(() => {
    const node = target.current;
    if (!node) return undefined;
    const observer = new ResizeObserver(([entry]) => {
      if (entry) setWidth(Math.floor(entry.contentRect.width));
    });
    observer.observe(node);
    return () => {
      observer.disconnect();
    };
  }, [target]);
  return width;
}

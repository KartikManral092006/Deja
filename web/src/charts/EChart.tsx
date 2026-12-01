import type { EChartsCoreOption as ChartOption, ECharts } from "echarts/core";
import { useEffect, useRef, useState } from "react";

import { useReducedMotion } from "@/lib/motion";

export function EChart({
  option,
  height,
  label,
  className = "",
}: {
  option: ChartOption;
  height: number;
  label: string;
  className?: string;
}) {
  const host = useRef<HTMLDivElement>(null);
  const chart = useRef<ECharts | null>(null);
  const [seen, setSeen] = useState(false);
  const [ready, setReady] = useState(false);
  const reduced = useReducedMotion();

  useEffect(() => {
    const node = host.current;
    if (!node) return undefined;
    const observer = new IntersectionObserver(
      (entries) => {
        if (entries.some((entry) => entry.isIntersecting)) {
          setSeen(true);
          observer.disconnect();
        }
      },
      { rootMargin: "0px 0px -12% 0px" },
    );
    observer.observe(node);
    return () => {
      observer.disconnect();
    };
  }, []);

  useEffect(() => {
    const node = host.current;
    if (!node || !seen) return undefined;
    let cancelled = false;
    let resize: ResizeObserver | null = null;
    void import("@/charts/echarts").then(({ echarts }) => {
      if (cancelled) return;
      const instance = echarts.init(node, undefined, { renderer: "svg" });
      chart.current = instance;
      resize = new ResizeObserver(() => {
        instance.resize();
      });
      resize.observe(node);
      setReady(true);
    });
    return () => {
      cancelled = true;
      resize?.disconnect();
      chart.current?.dispose();
      chart.current = null;
      setReady(false);
    };
  }, [seen]);

  useEffect(() => {
    if (!ready) return;
    chart.current?.setOption({ animation: !reduced, aria: { enabled: true, label: { description: label } }, ...option });
  }, [option, reduced, label, ready]);

  return <div ref={host} role="img" aria-label={label} className={`w-full ${className}`} style={{ height }} />;
}

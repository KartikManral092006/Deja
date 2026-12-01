import * as echarts from "echarts";
import "echarts-gl";
import { useEffect, useRef } from "react";

import { tooltipBase, type ChartTokens } from "@/charts/tokens";

export type ScoreCell = { config: string; measure: string; value: number; lead: boolean };

export default function Scoreboard3D({
  tokens,
  configs,
  measures,
  cells,
  reduced,
  label,
}: {
  tokens: ChartTokens;
  configs: readonly string[];
  measures: readonly string[];
  cells: readonly ScoreCell[];
  reduced: boolean;
  label: string;
}) {
  const host = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const node = host.current;
    if (!node) return undefined;
    const chart = echarts.init(node, undefined, { renderer: "canvas" });
    const axisText = { color: tokens.text2, fontFamily: tokens.font, fontSize: 11 };
    chart.setOption({
      tooltip: {
        ...tooltipBase(tokens),
        formatter: (params: { dataIndex: number }) => {
          const cell = cells[params.dataIndex];
          return cell ? `<b>${cell.config}</b><br/>${cell.measure}: <b>${Math.round(cell.value)}%</b>` : "";
        },
      },
      xAxis3D: { type: "category", data: [...configs], name: "", axisLabel: { textStyle: axisText, interval: 0 } },
      yAxis3D: { type: "category", data: [...measures], name: "", axisLabel: { textStyle: axisText, interval: 0 } },
      zAxis3D: { type: "value", max: 100, name: "", axisLabel: { textStyle: axisText, formatter: "{value}%" } },
      grid3D: {
        boxWidth: 150,
        boxDepth: 95,
        boxHeight: 70,
        environment: "none",
        axisLine: { lineStyle: { color: tokens.border } },
        axisTick: { lineStyle: { color: tokens.border } },
        splitLine: { lineStyle: { color: tokens.border, opacity: 0.6 } },
        axisPointer: { show: false },
        light: {
          main: { intensity: 1.15, shadow: true, shadowQuality: "high", alpha: 45, beta: 35 },
          ambient: { intensity: 0.45 },
        },
        viewControl: {
          autoRotate: !reduced,
          autoRotateSpeed: 5,
          autoRotateAfterStill: 4,
          distance: 235,
          alpha: 24,
          beta: 34,
          zoomSensitivity: 0,
          panSensitivity: 0,
          animation: !reduced,
        },
      },
      series: [
        {
          type: "bar3D",
          shading: "lambert",
          bevelSize: 0.25,
          bevelSmoothness: 4,
          barSize: 11,
          data: cells.map((cell) => ({
            value: [configs.indexOf(cell.config), measures.indexOf(cell.measure), cell.value],
            itemStyle: { color: cell.lead ? tokens.lead : tokens.other },
          })),
          emphasis: {
            itemStyle: { color: tokens.gold },
            label: { show: false },
          },
          animationDurationUpdate: reduced ? 0 : 900,
        },
      ],
    });
    const resize = new ResizeObserver(() => {
      chart.resize();
    });
    resize.observe(node);
    return () => {
      resize.disconnect();
      chart.dispose();
    };
  }, [tokens, configs, measures, cells, reduced]);

  return <div ref={host} role="img" aria-label={label} className="h-full w-full cursor-grab active:cursor-grabbing" />;
}

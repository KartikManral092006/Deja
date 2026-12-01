import type { EChartsCoreOption as ChartOption } from "echarts/core";

import { tooltipBase, type ChartTokens } from "@/charts/tokens";
import type { Tone } from "@/content/labels";

export type FlowNode = { id: string; label: string; value: number; tone: Tone; children?: FlowNode[] };

export type BarRow = { name: string; value: number; label: string; detail: string; lead: boolean; color?: string };

export function leaves(node: FlowNode): FlowNode[] {
  const children = node.children ?? [];
  return children.length ? children.flatMap(leaves) : [node];
}

export function barOption(tokens: ChartTokens, rows: readonly BarRow[], max: number): ChartOption {
  return {
    grid: { left: 0, right: 56, top: 4, bottom: 4, containLabel: true },
    xAxis: { type: "value", max, show: false },
    yAxis: {
      type: "category",
      inverse: true,
      data: rows.map((row) => row.name),
      axisLine: { show: false },
      axisTick: { show: false },
      axisLabel: { color: tokens.text2, fontFamily: tokens.font, fontSize: 13, margin: 14 },
    },
    tooltip: {
      ...tooltipBase(tokens),
      trigger: "item",
      formatter: (params: { dataIndex: number }) => {
        const row = rows[params.dataIndex];
        return row ? `<b>${row.name}</b><br/>${row.detail}` : "";
      },
    },
    series: [
      {
        type: "bar",
        barMaxWidth: 16,
        showBackground: true,
        backgroundStyle: { color: tokens.surface2, borderRadius: [0, 4, 4, 0] },
        data: rows.map((row) => ({
          value: row.value,
          itemStyle: { color: row.color ?? (row.lead ? tokens.lead : tokens.other), borderRadius: [0, 4, 4, 0] },
        })),
        label: {
          show: true,
          position: "right",
          distance: 10,
          color: tokens.text,
          fontFamily: tokens.font,
          fontWeight: 600,
          fontSize: 13,
          formatter: (params: { dataIndex: number }) => rows[params.dataIndex]?.label ?? "",
        },
        emphasis: { itemStyle: { color: tokens.gold } },
        animationDuration: 1000,
        animationEasing: "cubicOut",
        animationDelay: (index: number) => index * 70,
      },
    ],
  };
}

export function sankeyOption(tokens: ChartTokens, root: FlowNode, compact: boolean): ChartOption {
  const nodes: { name: string; value: number; itemStyle: { color: string }; label?: { position: string } }[] = [];
  const links: { source: string; target: string; value: number }[] = [];
  const walk = (node: FlowNode, depth: number) => {
    nodes.push({
      name: node.label,
      value: node.value,
      itemStyle: { color: tokens.tone[node.tone] },
      ...(depth === 0 ? { label: { position: "left" } } : {}),
    });
    for (const child of node.children ?? []) {
      if (child.value <= 0) continue;
      links.push({ source: node.label, target: child.label, value: child.value });
      walk(child, depth + 1);
    }
  };
  walk(root, 0);
  return {
    tooltip: { ...tooltipBase(tokens), trigger: "item" },
    series: [
      {
        type: "sankey",
        left: compact ? 70 : 150,
        right: compact ? 120 : 200,
        top: 16,
        bottom: 16,
        nodeWidth: 12,
        nodeGap: 22,
        nodeAlign: "left",
        layoutIterations: 0,
        draggable: false,
        emphasis: { focus: "adjacency" },
        itemStyle: { borderWidth: 0, borderRadius: 3 },
        lineStyle: { color: "gradient", curveness: 0.5, opacity: 0.28 },
        label: {
          color: tokens.text2,
          fontFamily: tokens.font,
          fontSize: compact ? 11 : 13,
          formatter: "{value|{c}}\n{b}",
          rich: { value: { color: tokens.text, fontFamily: tokens.font, fontSize: compact ? 14 : 17, fontWeight: 600, lineHeight: 24 } },
        },
        data: nodes,
        links,
        animationDuration: 1200,
        animationEasing: "cubicInOut",
      },
    ],
  };
}

export type StackRow = { name: string; segments: { label: string; tone: Tone; value: number }[] };

export function stackOption(tokens: ChartTokens, rows: readonly StackRow[]): ChartOption {
  const labels = rows[0]?.segments.map((segment) => ({ label: segment.label, tone: segment.tone })) ?? [];
  return {
    grid: { left: 0, right: 8, top: 44, bottom: 4, containLabel: true },
    legend: {
      top: 0,
      left: 0,
      itemWidth: 10,
      itemHeight: 10,
      itemGap: 18,
      icon: "roundRect",
      textStyle: { color: tokens.text2, fontFamily: tokens.font, fontSize: 12 },
    },
    tooltip: {
      ...tooltipBase(tokens),
      trigger: "axis",
      axisPointer: { type: "shadow" },
      formatter: (params: { dataIndex: number; seriesIndex: number; marker: string; seriesName: string }[]) => {
        const row = rows[params[0]?.dataIndex ?? 0];
        if (!row) return "";
        const total = row.segments.reduce((sum, item) => sum + item.value, 0);
        const lines = params.map((param) => {
          const segment = row.segments[param.seriesIndex];
          const value = segment?.value ?? 0;
          return `${param.marker}${param.seriesName}: <b>${value}</b> (${total ? Math.round((100 * value) / total) : 0}%)`;
        });
        return [`<b>${row.name}</b>`, ...lines].join("<br/>");
      },
    },
    xAxis: { type: "value", max: 100, show: false },
    yAxis: {
      type: "category",
      inverse: true,
      data: rows.map((row) => row.name),
      axisLine: { show: false },
      axisTick: { show: false },
      axisLabel: {
        color: tokens.text2,
        fontFamily: tokens.font,
        fontSize: 13,
        margin: 14,
        formatter: (value: string) => value,
      },
    },
    series: labels.map((segment, index) => ({
      type: "bar",
      name: segment.label,
      stack: "outcomes",
      barMaxWidth: 22,
      itemStyle: { color: tokens.tone[segment.tone], borderColor: tokens.surface, borderWidth: 1.5 },
      label: {
        show: true,
        color: segment.tone === "warning" ? "#2b2100" : "#ffffff",
        fontFamily: tokens.font,
        fontSize: 11,
        fontWeight: 600,
        formatter: (params: { value: number }) => (params.value >= 7 ? `${Math.round(params.value)}%` : ""),
      },
      data: rows.map((row) => {
        const total = row.segments.reduce((sum, item) => sum + item.value, 0);
        const value = row.segments[index]?.value ?? 0;
        return total ? (100 * value) / total : 0;
      }),
      animationDuration: 900,
      animationDelay: index * 120,
    })),
  };
}

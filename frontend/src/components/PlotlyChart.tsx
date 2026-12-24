import React, { useEffect, useRef } from "react";
// @ts-ignore
import Plotly from "plotly.js-dist-min";

interface PlotlyChartProps {
  data: any[];
  layout?: Record<string, any>;
  config?: Record<string, any>;
  className?: string;
  height?: number;
}

export const DARK_LAYOUT_DEFAULTS = {
  paper_bgcolor: "rgba(0,0,0,0)",
  plot_bgcolor: "rgba(9,10,13,0.45)",
  font: {
    family: "JetBrains Mono, Consolas, monospace",
    size: 11,
    color: "#a1a1aa",
  },
  margin: { t: 28, r: 16, b: 36, l: 48 },
  xaxis: {
    gridcolor: "rgba(37,43,56,0.55)",
    zerolinecolor: "rgba(52,61,79,0.7)",
    tickfont: { size: 10 },
  },
  yaxis: {
    gridcolor: "rgba(37,43,56,0.55)",
    zerolinecolor: "rgba(52,61,79,0.7)",
    tickfont: { size: 10 },
  },
  legend: {
    orientation: "h",
    y: 1.15,
    x: 0,
    font: { size: 10, color: "#d4d4d8" },
  },
};

export function PlotlyChart({
  data,
  layout = {},
  config = {},
  className = "",
  height = 260,
}: PlotlyChartProps) {
  const ref = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const el = ref.current;
    if (!el) return;
    const mergedLayout = {
      ...DARK_LAYOUT_DEFAULTS,
      ...layout,
      xaxis: { ...DARK_LAYOUT_DEFAULTS.xaxis, ...(layout.xaxis || {}) },
      yaxis: { ...DARK_LAYOUT_DEFAULTS.yaxis, ...(layout.yaxis || {}) },
      legend: { ...DARK_LAYOUT_DEFAULTS.legend, ...(layout.legend || {}) },
      margin: { ...DARK_LAYOUT_DEFAULTS.margin, ...(layout.margin || {}) },
      height,
    };
    const mergedConfig = {
      displayModeBar: false,
      responsive: true,
      ...config,
    };
    Plotly.react(el, data, mergedLayout, mergedConfig);
  }, [data, layout, config, height]);

  useEffect(() => {
    const el = ref.current;
    if (!el) return;
    const onResize = () => Plotly.Plots.resize(el);
    window.addEventListener("resize", onResize);
    return () => {
      window.removeEventListener("resize", onResize);
      Plotly.purge(el);
    };
  }, []);

  return <div ref={ref} className={`w-full ${className}`} style={{ height }} />;
}

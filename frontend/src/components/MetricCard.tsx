import React from "react";

interface MetricCardProps {
  label: string;
  value: string | number;
  unit?: string;
  sub?: string;
  accent?: "default" | "red" | "emerald" | "amber" | "cyan";
  icon?: React.ReactNode;
}

const ACCENTS = {
  default: "text-zinc-100",
  red: "text-red-400",
  emerald: "text-emerald-400",
  amber: "text-amber-300",
  cyan: "text-cyan-300",
};

export function MetricCard({
  label,
  value,
  unit,
  sub,
  accent = "default",
  icon,
}: MetricCardProps) {
  return (
    <div className="rg-panel p-3.5 flex flex-col justify-between">
      <div className="flex items-center justify-between gap-2 mb-1.5">
        <span className="text-[10px] font-mono uppercase tracking-[0.14em] text-zinc-400">
          {label}
        </span>
        {icon && <span className="text-zinc-500">{icon}</span>}
      </div>
      <div className="flex items-baseline gap-1.5">
        <span className={`text-2xl font-mono font-bold tabular-nums ${ACCENTS[accent]}`}>
          {value}
        </span>
        {unit && <span className="text-xs font-mono text-zinc-500">{unit}</span>}
      </div>
      {sub && <div className="mt-1 text-[11px] font-mono text-zinc-500 truncate">{sub}</div>}
    </div>
  );
}

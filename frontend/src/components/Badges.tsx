import React from "react";

const RISK_STYLES: Record<string, string> = {
  CRITICAL: "bg-crimson-600/20 text-red-400 border-crimson-600/50",
  HIGH: "bg-orange-500/15 text-orange-400 border-orange-500/40",
  MEDIUM: "bg-amber-500/15 text-amber-300 border-amber-500/40",
  LOW: "bg-emerald-500/15 text-emerald-400 border-emerald-500/40",
  IMMEDIATE: "bg-crimson-600/20 text-red-400 border-crimson-600/50",
  NEXT_STOP: "bg-orange-500/15 text-orange-400 border-orange-500/40",
  MONITOR: "bg-amber-500/15 text-amber-300 border-amber-500/40",
  ROUTINE: "bg-emerald-500/15 text-emerald-400 border-emerald-500/40",
  PHYSICAL_ANOMALY: "bg-amber-500/15 text-amber-300 border-amber-500/40",
  CYBER_SUSPECTED: "bg-crimson-600/20 text-red-400 border-crimson-600/50",
  CYBER_INCIDENT: "bg-crimson-600/20 text-red-400 border-crimson-600/50",
  SENSOR_FAULT: "bg-cyan-500/15 text-cyan-300 border-cyan-500/40",
  NOMINAL: "bg-emerald-500/15 text-emerald-400 border-emerald-500/40",
  WATCH: "bg-cyan-500/15 text-cyan-300 border-cyan-500/40",
  WARNING: "bg-amber-500/15 text-amber-300 border-amber-500/40",
  OPEN: "bg-crimson-600/15 text-red-300 border-crimson-600/40",
  INVESTIGATING: "bg-amber-500/15 text-amber-300 border-amber-500/40",
  ACKNOWLEDGED: "bg-cyan-500/15 text-cyan-300 border-cyan-500/40",
  MITIGATED: "bg-emerald-500/15 text-emerald-400 border-emerald-500/40",
  RESOLVED: "bg-zinc-700/40 text-zinc-300 border-zinc-600/60",
};

export function StatusBadge({ value }: { value: string }) {
  const key = (value || "LOW").toUpperCase();
  const cls = RISK_STYLES[key] || "bg-zinc-800 text-zinc-300 border-zinc-700";
  return (
    <span
      className={`inline-flex items-center px-2 py-0.5 rounded text-[10px] font-mono font-semibold tracking-wider border uppercase ${cls}`}
    >
      {value.replace(/_/g, " ")}
    </span>
  );
}

export function SimulatedBanner({ compact = false }: { compact?: boolean }) {
  if (compact) {
    return (
      <span className="inline-flex items-center gap-1.5 px-2 py-0.5 rounded bg-amber-500/10 border border-amber-500/35 text-amber-300 text-[10px] font-mono font-semibold tracking-wider uppercase">
        <span className="w-1.5 h-1.5 rounded-full bg-amber-400" />
        Simulated Data
      </span>
    );
  }
  return (
    <div className="px-3 py-1.5 rounded border border-amber-500/30 bg-amber-500/5 text-amber-200/90 text-[11px] font-mono flex items-center gap-2">
      <span className="w-2 h-2 rounded-full bg-amber-400 shrink-0" />
      <span>
        <strong>SIMULATED TELEMETRY &amp; SYNTHETIC MODELS:</strong> Data and predictions are generated for engineering demonstration only — not validated real F1 telemetry or confirmed mechanical failures.
      </span>
    </div>
  );
}

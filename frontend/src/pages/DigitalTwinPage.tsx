import React, { useEffect, useState } from "react";
import { RotateCcw, Sliders } from "lucide-react";
import { apiRequest } from "../api/client";
import { SimulatedBanner, StatusBadge } from "../components/Badges";
import { PlotlyChart } from "../components/PlotlyChart";

const SLIDERS = [
  { key: "engine_temp_delta", label: "Engine Temp Delta (°C)", min: -10, max: 35, step: 1 },
  { key: "coolant_temp_delta", label: "Coolant Temp Delta (°C)", min: -10, max: 30, step: 1 },
  { key: "oil_pressure_delta", label: "Oil Pressure Drop (bar)", min: -3.0, max: 1.0, step: 0.1 },
  { key: "vibration_delta", label: "Vibration Increase (g)", min: -0.5, max: 5.5, step: 0.1 },
  { key: "brake_temp_delta", label: "Brake Temp Delta (°C)", min: -100, max: 450, step: 10 },
  { key: "hydraulic_pressure_delta", label: "Hydraulic Drop (bar)", min: -85, max: 20, step: 2 },
  { key: "battery_voltage_delta", label: "Battery Voltage Delta (V)", min: -3.0, max: 0.8, step: 0.1 },
  { key: "operating_hours_delta", label: "Advance Operating Hours (h)", min: 0, max: 75, step: 2 },
];

const ZERO_DELTAS = Object.fromEntries(SLIDERS.map((s) => [s.key, 0]));

export function DigitalTwinPage() {
  const [baseline, setBaseline] = useState<any>(null);
  const [presets, setPresets] = useState<any[]>([]);
  const [deltas, setDeltas] = useState<Record<string, number>>({ ...ZERO_DELTAS });
  const [result, setResult] = useState<any>(null);

  useEffect(() => {
    apiRequest("/api/digital-twin/baseline").then((res) => {
      setBaseline(res.baseline);
      setPresets(res.presets || []);
      return runSim(res.baseline, { ...ZERO_DELTAS });
    });
  }, []);

  const runSim = async (baseObj: any, deltaObj: Record<string, number>) => {
    const res = await apiRequest("/api/digital-twin/simulate", {
      method: "POST",
      body: JSON.stringify({ baseline: baseObj, deltas: deltaObj }),
    });
    setResult(res);
  };

  const applyDeltas = (next: Record<string, number>) => {
    setDeltas(next);
    if (baseline) runSim(baseline, next).catch(() => {});
  };

  const comps = result?.subsystem_comparison || [];

  return (
    <div className="space-y-4">
      <SimulatedBanner />

      <div className="grid grid-cols-1 xl:grid-cols-3 gap-4">
        {/* Controls */}
        <div className="rg-panel p-4 space-y-4">
          <div className="flex items-center justify-between border-b border-carbon-700 pb-2.5">
            <h2 className="text-xs font-mono font-semibold uppercase tracking-wider text-zinc-200 flex items-center gap-1.5">
              <Sliders size={14} className="text-crimson-500" />
              Twin Scenario Controls
            </h2>
            <button
              onClick={() => applyDeltas({ ...ZERO_DELTAS })}
              className="inline-flex items-center gap-1 text-[10px] font-mono text-zinc-400 hover:text-white"
            >
              <RotateCcw size={12} /> Reset
            </button>
          </div>

          <div className="space-y-1.5">
            <div className="text-[10px] font-mono uppercase text-zinc-500">Quick Presets</div>
            <div className="grid grid-cols-1 gap-1.5">
              {presets.map((p) => (
                <button
                  key={p.id}
                  onClick={() => applyDeltas({ ...ZERO_DELTAS, ...(p.deltas || {}) })}
                  className="text-left px-2.5 py-1.5 rounded bg-carbon-950/80 border border-carbon-700 hover:border-crimson-500/60 transition"
                >
                  <div className="text-[11px] font-mono font-semibold text-zinc-200">{p.name}</div>
                  <div className="text-[10px] text-zinc-500 truncate">{p.description}</div>
                </button>
              ))}
            </div>
          </div>

          <div className="space-y-2.5 pt-2 border-t border-carbon-700">
            {SLIDERS.map((s) => (
              <div key={s.key} className="space-y-1">
                <div className="flex justify-between text-[11px] font-mono">
                  <span className="text-zinc-400">{s.label}</span>
                  <span className={deltas[s.key] !== 0 ? "text-crimson-400 font-semibold" : "text-zinc-500"}>
                    {deltas[s.key] > 0 ? `+${deltas[s.key]}` : deltas[s.key]}
                  </span>
                </div>
                <input
                  type="range"
                  min={s.min}
                  max={s.max}
                  step={s.step}
                  value={deltas[s.key] ?? 0}
                  onChange={(e) => {
                    const next = { ...deltas, [s.key]: parseFloat(e.target.value) };
                    setDeltas(next);
                  }}
                  onMouseUp={() => baseline && runSim(baseline, deltas)}
                  onTouchEnd={() => baseline && runSim(baseline, deltas)}
                  className="w-full accent-crimson-500"
                />
              </div>
            ))}
            <button
              onClick={() => baseline && runSim(baseline, deltas)}
              className="w-full mt-2 py-2 rounded bg-crimson-600 hover:bg-crimson-500 text-xs font-mono font-bold uppercase tracking-wider text-white"
            >
              Run Scenario Simulation
            </button>
          </div>
        </div>

        {/* Comparison Results */}
        <div className="xl:col-span-2 space-y-4">
          {result && (
            <>
              <div className="grid grid-cols-3 gap-3">
                <div className="rg-panel p-3.5">
                  <div className="text-[10px] font-mono uppercase text-zinc-500">Baseline Health</div>
                  <div className="text-2xl font-mono font-bold text-emerald-400 tabular-nums">
                    {result.overall_health.baseline.toFixed(1)}%
                  </div>
                </div>
                <div className="rg-panel p-3.5">
                  <div className="text-[10px] font-mono uppercase text-zinc-500">Simulated Health</div>
                  <div
                    className={`text-2xl font-mono font-bold tabular-nums ${
                      result.overall_health.simulated >= 75
                        ? "text-emerald-400"
                        : result.overall_health.simulated >= 52
                        ? "text-amber-300"
                        : "text-red-400"
                    }`}
                  >
                    {result.overall_health.simulated.toFixed(1)}%
                  </div>
                </div>
                <div className="rg-panel p-3.5">
                  <div className="text-[10px] font-mono uppercase text-zinc-500">Health Impact</div>
                  <div
                    className={`text-2xl font-mono font-bold tabular-nums ${
                      result.overall_health.delta < 0 ? "text-red-400" : "text-emerald-400"
                    }`}
                  >
                    {result.overall_health.delta > 0 ? "+" : ""}
                    {result.overall_health.delta.toFixed(1)}%
                  </div>
                </div>
              </div>

              <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
                <div className="rg-panel p-4">
                  <h3 className="text-xs font-mono font-semibold uppercase tracking-wider text-zinc-200 mb-1">
                    Baseline vs. Scenario Health (%)
                  </h3>
                  <PlotlyChart
                    height={250}
                    data={[
                      {
                        x: comps.map((c: any) => c.subsystem.replace("_system", "").replace("_sensors", "")),
                        y: comps.map((c: any) => c.baseline_health),
                        name: "Baseline",
                        type: "bar",
                        marker: { color: "#06b6d4" },
                      },
                      {
                        x: comps.map((c: any) => c.subsystem.replace("_system", "").replace("_sensors", "")),
                        y: comps.map((c: any) => c.simulated_health),
                        name: "Simulated",
                        type: "bar",
                        marker: { color: "#ef233c" },
                      },
                    ]}
                    layout={{ barmode: "group", yaxis: { range: [0, 105] } }}
                  />
                </div>

                <div className="rg-panel p-4">
                  <h3 className="text-xs font-mono font-semibold uppercase tracking-wider text-zinc-200 mb-1">
                    Subsystem Health Radar
                  </h3>
                  <PlotlyChart
                    height={250}
                    data={[
                      {
                        type: "scatterpolar",
                        r: [...comps.map((c: any) => c.baseline_health), comps[0]?.baseline_health ?? 0],
                        theta: [...comps.map((c: any) => c.subsystem), comps[0]?.subsystem ?? ""],
                        fill: "toself",
                        name: "Baseline",
                        line: { color: "#06b6d4" },
                        fillcolor: "rgba(6,182,212,0.18)",
                      },
                      {
                        type: "scatterpolar",
                        r: [...comps.map((c: any) => c.simulated_health), comps[0]?.simulated_health ?? 0],
                        theta: [...comps.map((c: any) => c.subsystem), comps[0]?.subsystem ?? ""],
                        fill: "toself",
                        name: "Simulated",
                        line: { color: "#ef233c" },
                        fillcolor: "rgba(239,35,60,0.2)",
                      },
                    ]}
                    layout={{
                      polar: {
                        bgcolor: "rgba(9,10,13,0.45)",
                        radialaxis: { visible: true, range: [0, 100], gridcolor: "#252b38" },
                        angularaxis: { gridcolor: "#252b38" },
                      },
                      margin: { t: 24, r: 36, b: 24, l: 36 },
                    }}
                  />
                </div>
              </div>

              <div className="rg-panel p-4">
                <h3 className="text-xs font-mono font-semibold uppercase tracking-wider text-zinc-200 mb-3">
                  Scenario Comparison Matrix
                </h3>
                <div className="overflow-x-auto">
                  <table className="w-full text-xs font-mono">
                    <thead>
                      <tr className="text-[10px] uppercase text-zinc-500 border-b border-carbon-700 text-left">
                        <th className="pb-2">Subsystem</th>
                        <th className="pb-2">Health Δ</th>
                        <th className="pb-2">Fail Prob Δ</th>
                        <th className="pb-2">RUL (Base → Sim)</th>
                        <th className="pb-2">Risk</th>
                        <th className="pb-2">Priority</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-carbon-800">
                      {comps.map((c: any) => (
                        <tr key={c.subsystem}>
                          <td className="py-2 pr-2 font-semibold text-zinc-200">{c.subsystem}</td>
                          <td className={`py-2 pr-2 tabular-nums ${c.health_delta < 0 ? "text-red-400" : "text-emerald-400"}`}>
                            {c.health_delta > 0 ? "+" : ""}{c.health_delta.toFixed(1)}%
                          </td>
                          <td className={`py-2 pr-2 tabular-nums ${c.failure_prob_delta > 0 ? "text-red-400" : "text-emerald-400"}`}>
                            {c.failure_prob_delta > 0 ? "+" : ""}{(c.failure_prob_delta * 100).toFixed(1)}%
                          </td>
                          <td className="py-2 pr-2 tabular-nums">
                            {c.baseline_rul_hours.toFixed(1)}h → <span className="text-zinc-100">{c.simulated_rul_hours.toFixed(1)}h</span>
                          </td>
                          <td className="py-2 pr-2"><StatusBadge value={c.simulated_risk} /></td>
                          <td className="py-2"><StatusBadge value={c.inspection_priority} /></td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
                <p className="mt-3 text-[10px] font-mono text-zinc-500">{result.disclaimer}</p>
              </div>
            </>
          )}
        </div>
      </div>
    </div>
  );
}

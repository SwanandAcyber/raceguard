import React, { useEffect, useState } from "react";
import {
  AlertTriangle,
  Gauge,
  Play,
  ShieldAlert,
  Square,
  StepForward,
  Thermometer,
  Zap,
} from "lucide-react";
import { apiRequest } from "../api/client";
import { SimulatedBanner, StatusBadge } from "../components/Badges";
import { MetricCard } from "../components/MetricCard";
import { PlotlyChart } from "../components/PlotlyChart";
import { useAuth } from "../context/AuthContext";

interface Props {
  onSimStatusChange: (running: boolean) => void;
  refreshSignal: number;
}

export function OverviewPage({ onSimStatusChange, refreshSignal }: Props) {
  const { hasRole } = useAuth();
  const [data, setData] = useState<any>(null);
  const [simStatus, setSimStatus] = useState<any>(null);
  const [scenario, setScenario] = useState("normal");
  const [track, setTrack] = useState("race_pace");
  const [severity, setSeverity] = useState(0.68);
  const [busy, setBusy] = useState(false);

  const load = async () => {
    const [ov, ss] = await Promise.all([
      apiRequest("/api/overview"),
      apiRequest("/api/simulator/status"),
    ]);
    setData(ov);
    setSimStatus(ss);
    setScenario(ss.scenario);
    setTrack(ss.track_condition);
    setSeverity(ss.fault_severity);
    onSimStatusChange(Boolean(ss.running));
  };

  useEffect(() => {
    load().catch(() => {});
    const t = setInterval(() => load().catch(() => {}), 3500);
    return () => clearInterval(t);
  }, [refreshSignal]);

  const canSimulate = hasRole("admin", "race_engineer");

  const handleSimAction = async (action: "start" | "stop" | "step" | "configure") => {
    setBusy(true);
    try {
      if (action === "configure") {
        await apiRequest("/api/simulator/configure", {
          method: "POST",
          body: JSON.stringify({
            scenario,
            track_condition: track,
            fault_severity: severity,
          }),
        });
      } else {
        await apiRequest(`/api/simulator/${action}`, { method: "POST" });
      }
      await load();
    } finally {
      setBusy(false);
    }
  };

  if (!data) {
    return (
      <div className="rg-panel p-8 text-center font-mono text-xs text-zinc-400">
        Loading RG-01 live telemetry stream...
      </div>
    );
  }

  const tel = data.latest_telemetry || {};
  const hist = data.recent_telemetry || [];
  const xs = hist.map((r: any) => `#${r.sequence_number}`);
  const healthAccent =
    data.overall_health >= 78
      ? "emerald"
      : data.overall_health >= 55
      ? "amber"
      : "red";

  return (
    <div className="space-y-4">
      <SimulatedBanner />

      {/* Top KPI Row */}
      <div className="grid grid-cols-2 lg:grid-cols-6 gap-3">
        <MetricCard
          label="Vehicle Health"
          value={data.overall_health.toFixed(1)}
          unit="%"
          accent={healthAccent}
          sub={`${data.active_warnings.length} active warning(s)`}
          icon={<Gauge size={14} />}
        />
        <MetricCard
          label="Engine Temp"
          value={(tel.engine_temp ?? 0).toFixed(1)}
          unit="°C"
          accent={(tel.engine_temp ?? 0) > 108 ? "red" : "default"}
          sub={`Coolant ${(tel.coolant_temp ?? 0).toFixed(1)}°C`}
          icon={<Thermometer size={14} />}
        />
        <MetricCard
          label="Oil Pressure"
          value={(tel.oil_pressure ?? 0).toFixed(2)}
          unit="bar"
          accent={(tel.oil_pressure ?? 5) < 2.6 ? "red" : "default"}
          sub={`RPM ${(tel.rpm ?? 0).toFixed(0)}`}
        />
        <MetricCard
          label="Vibration"
          value={(tel.vibration ?? 0).toFixed(2)}
          unit="g"
          accent={(tel.vibration ?? 0) > 4.2 ? "amber" : "default"}
          sub={`Speed ${(tel.vehicle_speed ?? 0).toFixed(0)} km/h`}
        />
        <MetricCard
          label="Hydraulic / Brake"
          value={(tel.hydraulic_pressure ?? 0).toFixed(0)}
          unit="bar"
          accent={(tel.hydraulic_pressure ?? 180) < 145 ? "red" : "default"}
          sub={`Brake ${(tel.brake_temp ?? 0).toFixed(0)}°C`}
        />
        <MetricCard
          label="Security Alerts"
          value={data.counts.open_security_incidents}
          unit="open"
          accent={data.counts.open_security_incidents > 0 ? "red" : "emerald"}
          sub={`Batt ${(tel.battery_voltage ?? 0).toFixed(2)}V`}
          icon={<ShieldAlert size={14} />}
        />
      </div>

      {/* Simulator Control Bar */}
      <div className="rg-panel p-3.5 flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap items-center gap-3">
          <span className="text-[10px] font-mono uppercase tracking-[0.14em] text-zinc-400">
            Telemetry Simulator
          </span>
          <select
            value={scenario}
            disabled={!canSimulate}
            onChange={(e) => setScenario(e.target.value)}
            className="px-2.5 py-1.5 rounded bg-carbon-950 border border-carbon-700 text-xs font-mono text-zinc-200 focus:border-crimson-500 outline-none"
          >
            {(simStatus?.available_scenarios || []).map((s: string) => (
              <option key={s} value={s}>
                {s.replace(/_/g, " ")}
              </option>
            ))}
          </select>
          <select
            value={track}
            disabled={!canSimulate}
            onChange={(e) => setTrack(e.target.value)}
            className="px-2.5 py-1.5 rounded bg-carbon-950 border border-carbon-700 text-xs font-mono text-zinc-200 focus:border-crimson-500 outline-none"
          >
            {(simStatus?.available_track_conditions || []).map((c: string) => (
              <option key={c} value={c}>
                {c.replace(/_/g, " ")}
              </option>
            ))}
          </select>
          <div className="flex items-center gap-2 text-[11px] font-mono text-zinc-400">
            <span>Severity</span>
            <input
              type="range"
              min={0.2}
              max={1.0}
              step={0.05}
              disabled={!canSimulate}
              value={severity}
              onChange={(e) => setSeverity(parseFloat(e.target.value))}
              className="w-20 accent-crimson-500"
            />
            <span className="text-zinc-200 tabular-nums w-8">{severity.toFixed(2)}</span>
          </div>
          {canSimulate && (
            <button
              disabled={busy}
              onClick={() => handleSimAction("configure")}
              className="px-2.5 py-1.5 rounded bg-carbon-800 hover:bg-carbon-700 border border-carbon-600 text-[11px] font-mono text-zinc-100"
            >
              Apply Config
            </button>
          )}
        </div>

        <div className="flex items-center gap-2">
          {canSimulate ? (
            <>
              <button
                disabled={busy}
                onClick={() => handleSimAction("step")}
                className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded bg-carbon-800 hover:bg-carbon-700 border border-carbon-600 text-[11px] font-mono text-zinc-100"
              >
                <StepForward size={13} /> Step +1
              </button>
              {simStatus?.running ? (
                <button
                  disabled={busy}
                  onClick={() => handleSimAction("stop")}
                  className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded bg-amber-500/20 hover:bg-amber-500/30 border border-amber-500/50 text-[11px] font-mono text-amber-300 font-semibold"
                >
                  <Square size={12} /> Stop Stream
                </button>
              ) : (
                <button
                  disabled={busy}
                  onClick={() => handleSimAction("start")}
                  className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded bg-crimson-600 hover:bg-crimson-500 text-[11px] font-mono text-white font-semibold"
                >
                  <Play size={12} /> Start Live Stream
                </button>
              )}
            </>
          ) : (
            <span className="text-[10px] font-mono text-zinc-500">
              Read-only role (control restricted to Admin / Race Engineer)
            </span>
          )}
        </div>
      </div>

      {/* Live Telemetry Charts */}
      <div className="grid grid-cols-1 xl:grid-cols-2 gap-4">
        <div className="rg-panel p-4">
          <div className="flex items-center justify-between mb-1">
            <h2 className="text-xs font-mono font-semibold uppercase tracking-wider text-zinc-200">
              Thermal Profile (Engine &amp; Coolant °C)
            </h2>
            <span className="text-[10px] font-mono text-zinc-500">LAST {hist.length} FRAMES</span>
          </div>
          <PlotlyChart
            height={235}
            data={[
              {
                x: xs,
                y: hist.map((r: any) => r.engine_temp),
                name: "Engine °C",
                type: "scatter",
                mode: "lines",
                line: { color: "#ef233c", width: 2 },
              },
              {
                x: xs,
                y: hist.map((r: any) => r.coolant_temp),
                name: "Coolant °C",
                type: "scatter",
                mode: "lines",
                line: { color: "#06b6d4", width: 2 },
              },
            ]}
          />
        </div>

        <div className="rg-panel p-4">
          <div className="flex items-center justify-between mb-1">
            <h2 className="text-xs font-mono font-semibold uppercase tracking-wider text-zinc-200">
              Mechanical Stress (Oil bar · Vibration g)
            </h2>
            <span className="text-[10px] font-mono text-zinc-500">HMAC-VERIFIED</span>
          </div>
          <PlotlyChart
            height={235}
            data={[
              {
                x: xs,
                y: hist.map((r: any) => r.oil_pressure),
                name: "Oil Pressure (bar)",
                type: "scatter",
                mode: "lines",
                line: { color: "#10b981", width: 2 },
              },
              {
                x: xs,
                y: hist.map((r: any) => r.vibration),
                name: "Vibration (g)",
                type: "scatter",
                mode: "lines",
                line: { color: "#f59e0b", width: 2 },
              },
            ]}
          />
        </div>

        <div className="rg-panel p-4">
          <div className="flex items-center justify-between mb-1">
            <h2 className="text-xs font-mono font-semibold uppercase tracking-wider text-zinc-200">
              Braking &amp; Hydraulic Telemetry
            </h2>
          </div>
          <PlotlyChart
            height={220}
            data={[
              {
                x: xs,
                y: hist.map((r: any) => r.brake_temp),
                name: "Brake Temp (°C)",
                type: "scatter",
                mode: "lines",
                line: { color: "#f97316", width: 2 },
              },
              {
                x: xs,
                y: hist.map((r: any) => r.hydraulic_pressure),
                name: "Hydraulic (bar)",
                type: "scatter",
                mode: "lines",
                yaxis: "y2",
                line: { color: "#8b5cf6", width: 2 },
              },
            ]}
            layout={{
              yaxis2: {
                overlaying: "y",
                side: "right",
                gridcolor: "rgba(0,0,0,0)",
                tickfont: { size: 10, color: "#a78bfa" },
              },
            }}
          />
        </div>

        <div className="rg-panel p-4">
          <div className="flex items-center justify-between mb-1">
            <h2 className="text-xs font-mono font-semibold uppercase tracking-wider text-zinc-200">
              Power Unit Speed (RPM) &amp; Bus Voltage
            </h2>
            <Zap size={13} className="text-amber-400" />
          </div>
          <PlotlyChart
            height={220}
            data={[
              {
                x: xs,
                y: hist.map((r: any) => r.rpm),
                name: "RPM",
                type: "scatter",
                mode: "lines",
                line: { color: "#38bdf8", width: 2 },
              },
              {
                x: xs,
                y: hist.map((r: any) => r.battery_voltage),
                name: "Battery (V)",
                type: "scatter",
                mode: "lines",
                yaxis: "y2",
                line: { color: "#eab308", width: 1.8 },
              },
            ]}
            layout={{
              yaxis2: {
                overlaying: "y",
                side: "right",
                gridcolor: "rgba(0,0,0,0)",
                tickfont: { size: 10, color: "#eab308" },
              },
            }}
          />
        </div>
      </div>

      {/* Component Health Matrix + Recent Warnings */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
        <div className="lg:col-span-2 rg-panel p-4">
          <div className="flex items-center justify-between mb-3">
            <h2 className="text-xs font-mono font-semibold uppercase tracking-wider text-zinc-200">
              Monitored Subsystems Status
            </h2>
            <span className="text-[10px] font-mono text-zinc-500">
              CHASSIS {data.vehicle.code} · {data.vehicle.total_operating_hours}h
            </span>
          </div>
          <div className="overflow-x-auto">
            <table className="w-full text-xs font-mono">
              <thead>
                <tr className="text-[10px] uppercase text-zinc-500 border-b border-carbon-700 text-left">
                  <th className="pb-2">Component</th>
                  <th className="pb-2">Health</th>
                  <th className="pb-2">Fail Prob</th>
                  <th className="pb-2">Est. RUL</th>
                  <th className="pb-2">Risk</th>
                  <th className="pb-2">Priority</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-carbon-800">
                {data.components.map((c: any) => (
                  <tr key={c.id} className="hover:bg-carbon-800/40">
                    <td className="py-2.5 pr-3">
                      <div className="text-zinc-100 font-semibold">{c.name}</div>
                      <div className="text-[10px] text-zinc-500">{c.subsystem}</div>
                    </td>
                    <td className="py-2.5 pr-3">
                      <div className="flex items-center gap-2">
                        <div className="w-16 h-1.5 bg-carbon-950 rounded-full overflow-hidden">
                          <div
                            className={`h-full rounded-full ${
                              c.health_score >= 78
                                ? "bg-emerald-500"
                                : c.health_score >= 55
                                ? "bg-amber-400"
                                : "bg-crimson-500"
                            }`}
                            style={{ width: `${Math.max(4, Math.min(100, c.health_score))}%` }}
                          />
                        </div>
                        <span className="tabular-nums">{c.health_score.toFixed(1)}%</span>
                      </div>
                    </td>
                    <td className="py-2.5 pr-3 tabular-nums">
                      {(c.failure_probability * 100).toFixed(1)}%
                    </td>
                    <td className="py-2.5 pr-3 tabular-nums">{c.rul_hours.toFixed(1)}h</td>
                    <td className="py-2.5 pr-3">
                      <StatusBadge value={c.risk_class} />
                    </td>
                    <td className="py-2.5">
                      <StatusBadge value={c.inspection_priority} />
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>

        <div className="rg-panel p-4 space-y-3">
          <div className="flex items-center gap-2">
            <AlertTriangle size={14} className="text-amber-400" />
            <h2 className="text-xs font-mono font-semibold uppercase tracking-wider text-zinc-200">
              Active Alerts Feed
            </h2>
          </div>
          <div className="space-y-2 max-h-64 overflow-y-auto pr-1">
            {(data.recent_anomalies || []).slice(0, 4).map((a: any) => (
              <div
                key={`a-${a.id}`}
                className="p-2.5 rounded bg-carbon-950/70 border border-carbon-700 space-y-1"
              >
                <div className="flex items-center justify-between gap-2">
                  <StatusBadge value={a.classification} />
                  <span className="text-[10px] font-mono text-zinc-500">
                    score {a.anomaly_score.toFixed(2)}
                  </span>
                </div>
                <div className="text-[11px] text-zinc-300 leading-snug line-clamp-2">
                  {a.description}
                </div>
              </div>
            ))}
            {(data.recent_incidents || []).slice(0, 3).map((inc: any) => (
              <div
                key={`i-${inc.id}`}
                className="p-2.5 rounded bg-crimson-600/10 border border-crimson-600/35 space-y-1"
              >
                <div className="flex items-center justify-between gap-2">
                  <StatusBadge value={inc.severity} />
                  <span className="text-[10px] font-mono text-red-300">
                    {inc.incident_type}
                  </span>
                </div>
                <div className="text-[11px] text-zinc-300 leading-snug line-clamp-2">
                  {inc.description}
                </div>
              </div>
            ))}
            {data.recent_anomalies.length === 0 && data.recent_incidents.length === 0 && (
              <div className="text-xs font-mono text-zinc-500 py-4 text-center">
                No active anomalies or security alerts.
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}

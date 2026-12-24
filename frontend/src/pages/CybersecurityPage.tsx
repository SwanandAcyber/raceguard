import React, { useEffect, useState } from "react";
import { ShieldAlert, Zap, Terminal, Lock } from "lucide-react";
import { apiRequest } from "../api/client";
import { StatusBadge } from "../components/Badges";
import { MetricCard } from "../components/MetricCard";
import { PlotlyChart } from "../components/PlotlyChart";
import { useAuth } from "../context/AuthContext";

export function CybersecurityPage({ refreshSignal }: { refreshSignal: number }) {
  const { hasRole } = useAuth();
  const [overview, setOverview] = useState<any>(null);
  const [incidents, setIncidents] = useState<any[]>([]);
  const [anomalies, setAnomalies] = useState<any[]>([]);
  const [auditLogs, setAuditLogs] = useState<any[]>([]);
  const [simResult, setSimResult] = useState<any>(null);
  const [busyAttack, setBusyAttack] = useState<string | null>(null);
  const [tab, setTab] = useState<"incidents" | "anomalies" | "audit">("incidents");

  const canSimulateAttack = hasRole("admin", "security_analyst", "race_engineer");
  const canTriage = hasRole("admin", "security_analyst");

  const load = async () => {
    const [ov, inc, anom] = await Promise.all([
      apiRequest("/api/security/overview"),
      apiRequest("/api/security/incidents?limit=60"),
      apiRequest("/api/security/anomalies?limit=60"),
    ]);
    setOverview(ov);
    setIncidents(inc.incidents || []);
    setAnomalies(anom.anomalies || []);
    if (canTriage) {
      const al = await apiRequest("/api/audit-logs?limit=60").catch(() => ({ audit_logs: [] }));
      setAuditLogs(al.audit_logs || []);
    }
  };

  useEffect(() => {
    load().catch(() => {});
  }, [refreshSignal]);

  const runAttack = async (attackType: string) => {
    setBusyAttack(attackType);
    setSimResult(null);
    try {
      const res = await apiRequest("/api/security/simulate-attack", {
        method: "POST",
        body: JSON.stringify({ attack_type: attackType }),
      });
      setSimResult(res);
      await load();
    } catch (err: any) {
      setSimResult({ error: err.message });
    } finally {
      setBusyAttack(null);
    }
  };

  const triage = async (id: number, status: string) => {
    await apiRequest(`/api/security/incidents/${id}`, {
      method: "PATCH",
      body: JSON.stringify({ status }),
    });
    await load();
  };

  if (!overview) {
    return (
      <div className="rg-panel p-8 text-center font-mono text-xs text-zinc-400">
        Loading cybersecurity telemetry engine...
      </div>
    );
  }

  const totals = overview.totals;
  const typeKeys = Object.keys(overview.incidents_by_type || {});
  const typeVals = Object.values(overview.incidents_by_type || {}) as number[];

  return (
    <div className="space-y-4">
      {/* KPI Row */}
      <div className="grid grid-cols-2 lg:grid-cols-5 gap-3">
        <MetricCard
          label="Total Incidents"
          value={totals.incidents}
          accent="red"
          sub={`${totals.open_incidents} open`}
          icon={<ShieldAlert size={14} />}
        />
        <MetricCard
          label="Critical Alerts"
          value={totals.critical_incidents}
          accent={totals.critical_incidents > 0 ? "red" : "emerald"}
          sub="HMAC / Auth / Spoof"
        />
        <MetricCard
          label="Physical Anomalies"
          value={totals.physical_anomalies}
          accent="amber"
          sub="Continuous wear/drift"
        />
        <MetricCard
          label="Cyber Suspected"
          value={totals.cyber_suspected_anomalies}
          accent="red"
          sub="Impossible physics / spoof"
        />
        <MetricCard
          label="Integrity Gate"
          value="ACTIVE"
          accent="emerald"
          sub="HMAC-SHA256 + Replay"
          icon={<Lock size={14} />}
        />
      </div>

      {/* Charts + Controlled Attack Simulator */}
      <div className="grid grid-cols-1 xl:grid-cols-3 gap-4">
        <div className="rg-panel p-4">
          <h2 className="text-xs font-mono font-semibold uppercase tracking-wider text-zinc-200 mb-1">
            Incidents by Attack Vector
          </h2>
          <PlotlyChart
            height={230}
            data={[
              {
                x: typeKeys.length ? typeKeys : ["NONE"],
                y: typeVals.length ? typeVals : [0],
                type: "bar",
                marker: { color: "#ef233c" },
              },
            ]}
            layout={{ xaxis: { tickangle: -20 }, margin: { t: 18, r: 12, b: 68, l: 36 } }}
          />
        </div>

        <div className="rg-panel p-4">
          <h2 className="text-xs font-mono font-semibold uppercase tracking-wider text-zinc-200 mb-1">
            Physical vs. Cyber Classification
          </h2>
          <PlotlyChart
            height={230}
            data={[
              {
                labels: ["Physical Anomaly", "Cyber Suspected", "Sensor Fault"],
                values: [
                  totals.physical_anomalies || 0,
                  totals.cyber_suspected_anomalies || 0,
                  totals.sensor_faults || 0,
                ],
                type: "pie",
                hole: 0.56,
                marker: { colors: ["#f59e0b", "#ef233c", "#06b6d4"] },
                textinfo: "value+percent",
                textfont: { color: "#fff", size: 10 },
              },
            ]}
            layout={{ margin: { t: 16, r: 16, b: 16, l: 16 }, showlegend: true }}
          />
        </div>

        <div className="rg-panel p-4 space-y-2.5">
          <div className="flex items-center justify-between">
            <h2 className="text-xs font-mono font-semibold uppercase tracking-wider text-zinc-200 flex items-center gap-1.5">
              <Zap size={13} className="text-crimson-500" />
              Controlled Attack Simulator
            </h2>
            <span className="text-[10px] font-mono text-emerald-400">LOCAL ONLY</span>
          </div>
          <p className="text-[11px] text-zinc-400 leading-snug">
            Safely injects malformed, replayed, forged, or spoofed telemetry into the local ingestion gate to verify detection.
          </p>
          <div className="grid grid-cols-1 gap-1.5 max-h-44 overflow-y-auto pr-1">
            {(overview.attack_scenarios || []).map((a: any) => (
              <button
                key={a.id}
                disabled={!canSimulateAttack || busyAttack !== null}
                onClick={() => runAttack(a.id)}
                className="text-left px-2.5 py-2 rounded bg-carbon-950/80 border border-carbon-700 hover:border-crimson-500/70 disabled:opacity-45 transition"
              >
                <div className="flex items-center justify-between">
                  <span className="text-[11px] font-mono font-semibold text-zinc-100">
                    {a.name}
                  </span>
                  <span className="text-[10px] font-mono text-crimson-400">
                    {busyAttack === a.id ? "RUNNING..." : "TEST →"}
                  </span>
                </div>
                <div className="text-[10px] text-zinc-500 truncate">{a.description}</div>
              </button>
            ))}
          </div>
          {simResult && (
            <div className="p-2 rounded bg-carbon-950 border border-crimson-500/40 text-[10px] font-mono text-zinc-200">
              {simResult.error ? (
                <span className="text-red-400">Error: {simResult.error}</span>
              ) : (
                <>
                  <span className="text-emerald-400 font-bold">
                    {simResult.blocked_at_gate ? "BLOCKED AT GATE" : "FLAGGED AS ANOMALY"}
                  </span>{" "}
                  · HTTP {simResult.ingestion_status_code} ·{" "}
                  {simResult.result?.code || simResult.result?.anomaly?.classification || "LOGGED"}
                </>
              )}
            </div>
          )}
        </div>
      </div>

      {/* Tabs: Incidents / Anomalies / Audit Logs */}
      <div className="rg-panel p-4 space-y-3">
        <div className="flex items-center justify-between border-b border-carbon-700 pb-2.5">
          <div className="flex items-center gap-2">
            {[
              { id: "incidents", label: `Security Incidents (${incidents.length})` },
              { id: "anomalies", label: `Anomaly Classification (${anomalies.length})` },
              ...(canTriage ? [{ id: "audit", label: `Audit Logs (${auditLogs.length})` }] : []),
            ].map((t) => (
              <button
                key={t.id}
                onClick={() => setTab(t.id as any)}
                className={`px-3 py-1 rounded text-[11px] font-mono font-semibold border transition ${
                  tab === t.id
                    ? "bg-crimson-600/20 border-crimson-500/60 text-white"
                    : "border-transparent text-zinc-400 hover:text-zinc-200"
                }`}
              >
                {t.label}
              </button>
            ))}
          </div>
          <Terminal size={14} className="text-zinc-500" />
        </div>

        {tab === "incidents" && (
          <div className="overflow-x-auto">
            <table className="w-full text-xs font-mono">
              <thead>
                <tr className="text-[10px] uppercase text-zinc-500 border-b border-carbon-700 text-left">
                  <th className="pb-2">ID</th>
                  <th className="pb-2">Type</th>
                  <th className="pb-2">Severity</th>
                  <th className="pb-2">Source</th>
                  <th className="pb-2">Description</th>
                  <th className="pb-2">Status</th>
                  {canTriage && <th className="pb-2">Triage</th>}
                </tr>
              </thead>
              <tbody className="divide-y divide-carbon-800">
                {incidents.map((inc) => (
                  <tr key={inc.id} className="hover:bg-carbon-800/40">
                    <td className="py-2 pr-2 text-zinc-400">#{inc.id}</td>
                    <td className="py-2 pr-2 font-semibold text-red-300">{inc.incident_type}</td>
                    <td className="py-2 pr-2"><StatusBadge value={inc.severity} /></td>
                    <td className="py-2 pr-2 text-zinc-400">{inc.source_identifier}</td>
                    <td className="py-2 pr-3 text-zinc-300 max-w-md truncate">{inc.description}</td>
                    <td className="py-2 pr-2"><StatusBadge value={inc.status} /></td>
                    {canTriage && (
                      <td className="py-2">
                        {inc.status !== "resolved" && (
                          <button
                            onClick={() => triage(inc.id, inc.status === "open" ? "mitigated" : "resolved")}
                            className="text-[10px] px-2 py-0.5 rounded bg-emerald-500/15 border border-emerald-500/40 text-emerald-300"
                          >
                            {inc.status === "open" ? "Mitigate" : "Resolve"}
                          </button>
                        )}
                      </td>
                    )}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}

        {tab === "anomalies" && (
          <div className="overflow-x-auto">
            <table className="w-full text-xs font-mono">
              <thead>
                <tr className="text-[10px] uppercase text-zinc-500 border-b border-carbon-700 text-left">
                  <th className="pb-2">ID</th>
                  <th className="pb-2">Classification</th>
                  <th className="pb-2">Type</th>
                  <th className="pb-2">Score</th>
                  <th className="pb-2">Severity</th>
                  <th className="pb-2">Description</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-carbon-800">
                {anomalies.map((a) => (
                  <tr key={a.id} className="hover:bg-carbon-800/40">
                    <td className="py-2 pr-2 text-zinc-400">#{a.id}</td>
                    <td className="py-2 pr-2"><StatusBadge value={a.classification} /></td>
                    <td className="py-2 pr-2 text-zinc-200">{a.anomaly_type}</td>
                    <td className="py-2 pr-2 tabular-nums">{a.anomaly_score.toFixed(3)}</td>
                    <td className="py-2 pr-2"><StatusBadge value={a.severity} /></td>
                    <td className="py-2 text-zinc-300 max-w-lg truncate">{a.description}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}

        {tab === "audit" && canTriage && (
          <div className="overflow-x-auto">
            <table className="w-full text-xs font-mono">
              <thead>
                <tr className="text-[10px] uppercase text-zinc-500 border-b border-carbon-700 text-left">
                  <th className="pb-2">Time</th>
                  <th className="pb-2">Actor</th>
                  <th className="pb-2">Role</th>
                  <th className="pb-2">Action</th>
                  <th className="pb-2">Resource</th>
                  <th className="pb-2">Status</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-carbon-800">
                {auditLogs.map((l) => (
                  <tr key={l.id} className="hover:bg-carbon-800/40">
                    <td className="py-2 pr-2 text-zinc-500">{(l.created_at || "").slice(11, 19)}</td>
                    <td className="py-2 pr-2 text-zinc-200">{l.username}</td>
                    <td className="py-2 pr-2 text-crimson-400">{l.role_name}</td>
                    <td className="py-2 pr-2 text-zinc-100">{l.action}</td>
                    <td className="py-2 pr-2 text-zinc-400">{l.resource}</td>
                    <td className="py-2"><StatusBadge value={l.status} /></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
}

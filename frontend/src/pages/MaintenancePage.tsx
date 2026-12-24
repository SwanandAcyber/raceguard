import React, { useEffect, useState } from "react";
import { apiRequest } from "../api/client";
import { SimulatedBanner, StatusBadge } from "../components/Badges";
import { PlotlyChart } from "../components/PlotlyChart";
import { MetricCard } from "../components/MetricCard";
import { useAuth } from "../context/AuthContext";

interface MaintenanceProps {
  refreshSignal: number;
}

export function MaintenancePage({ refreshSignal }: MaintenanceProps) {
  const { hasRole } = useAuth();
  const [summary, setSummary] = useState<any>(null);
  const [metrics, setMetrics] = useState<any>(null);
  const canEdit = hasRole("admin", "race_engineer");

  const load = async () => {
    const [s, m] = await Promise.all([
      apiRequest("/api/maintenance/summary"),
      apiRequest("/api/ml/metrics"),
    ]);
    setSummary(s);
    setMetrics(m);
  };

  useEffect(() => {
    load().catch(() => {});
  }, []);

  const updateRec = async (id: number, status: string) => {
    await apiRequest(`/api/maintenance/recommendations/${id}`, {
      method: "PATCH",
      body: JSON.stringify({ status }),
    });
    await load();
  };

  if (!summary) {
    return (
      <div className="rg-panel p-8 bg-carbon-950/90 border border-carbon-700 rounded-xl text-center font-mono text-xs text-zinc-400">
        <div className="w-20 h-20 rounded-full bg-crimson-600/15 border border-crimson-500/60 mx-auto mb-4 flex items-center justify-center">
          <svg className="w-10 h-10 text-crimson-400" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
            <path d="M12 2L2 7l10 5 10-5-10-5z" />
            <path d="M2 7l10 5 10-5" />
            <path d="M7 10l5 10 5-10" />
            <path d="M12 22l5-5 5 5" />
          </svg>
        </div>
        <p>Loading predictive maintenance &amp; RUL models...</p>
      </div>
    );
  }

  const comps = summary.components || [];
  const names = comps.map((c: any) => c.component.name.split(" ").slice(0, 2).join(" "));
  const probs = comps.map((c: any) => (c.failure_prediction?.failure_probability ?? 0) * 100);
  const ruls = comps.map((c: any) => c.rul_prediction?.rul_hours ?? 0);
  const rulErr = comps.map((c: any) => (c.rul_prediction?.uncertainty_std_hours ?? 0) * 1.64);

  const predComp = metrics?.predictive?.overall_comparison || {};
  const rulComp = metrics?.rul?.overall_comparison || {};
  const bestModel = metrics?.predictive?.best_overall_model;
  const cm = bestModel ? predComp[bestModel]?.confusion_matrix : null;
  const topFeats = bestModel ? predComp[bestModel]?.top_features || [] : [];

  return (
    <div className="space-y-4">
      <SimulatedBanner />

      {/* Failure Prob & RUL with Uncertainty */}
      <div className="grid grid-cols-1 xl:grid-cols-2 gap-4">
        <div className="rg-panel p-4">
          <div className="flex items-center justify-between mb-1">
            <h2 className="text-xs font-mono font-semibold uppercase tracking-wider text-zinc-200">
              Component Failure Probability (%)
            </h2>
            <span className="text-[10px] font-mono text-zinc-500">SYNTHETIC MODELS</span>
          </div>
          <PlotlyChart
            height={250}
            data={[
              {
                x: names,
                y: probs,
                type: "bar",
                marker: {
                  color: probs.map((p: number) =>
                    p >= 75 ? "#ef233c" : p >= 50 ? "#f97316" : p >= 28 ? "#f59e0b" : "#10b981"
                  ),
                },
                text: probs.map((p: number) => `${p.toFixed(1)}%`),
                textposition: "auto",
                textfont: { color: "#fff", size: 10 },
              },
            ]}
            layout={{ yaxis: { range: [0, 105], title: "%" } }}
          />
        </div>

        <div className="rg-panel p-4">
          <div className="flex items-center justify-between mb-1">
            <h2 className="text-xs font-mono font-semibold uppercase tracking-wider text-zinc-200">
              Remaining Useful Life (RUL) ± 90% Interval
            </h2>
            <span className="text-[10px] font-mono text-zinc-500">RF + XGBOOST ENSEMBLE</span>
          </div>
          <PlotlyChart
            height={250}
            data={[
              {
                x: names,
                y: ruls,
                error_y: {
                  type: "data",
                  array: rulErr,
                  visible: true,
                  color: "#a1a1aa",
                  thickness: 1.5,
                },
                type: "bar",
                marker: { color: "#06b6d4" },
                text: ruls.map((r: number) => `${r.toFixed(1)}h`),
                textposition: "inside",
                textfont: { color: "#090a0d", size: 10 },
              },
            ]}
            layout={{ yaxis: { title: "Hours Remaining" } }}
          />
        </div>
      </div>

      {/* ML Model Benchmarks */}
      {metrics?.loaded && (
        <div className="grid grid-cols-1 xl:grid-cols-3 gap-4">
          <div className="rg-panel p-4 xl:col-span-2 space-y-4">
            <div>
              <div className="flex items-center justify-between mb-2">
                <h2 className="text-xs font-mono font-semibold uppercase tracking-wider text-zinc-200">
                  Classifier Benchmark (Held-Out Chronological Test Set)
                </h2>
                <span className="text-[10px] font-mono text-emerald-400">
                  BEST: {bestModel}
                </span>
              </div>
              <table className="w-full text-xs font-mono">
                <thead>
                  <tr className="text-[10px] uppercase text-zinc-500 border-b border-carbon-700 text-left">
                    <th className="pb-2">Model</th>
                    <th className="pb-2">Precision</th>
                    <th className="pb-2">Recall</th>
                    <th className="pb-2">F1-Score</th>
                    <th className="pb-2">ROC-AUC</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-carbon-800">
                  {Object.entries(predComp).map(([name, m]: any) => (
                    <tr key={name} className={name === bestModel ? "bg-crimson-600/10" : ""}>
                      <td className="py-2 font-semibold text-zinc-100">{name}</td>
                      <td className="py-2 tabular-nums">{m.precision.toFixed(4)}</td>
                      <td className="py-2 tabular-nums">{m.recall.toFixed(4)}</td>
                      <td className="py-2 tabular-nums text-emerald-400">{m.f1_score.toFixed(4)}</td>
                      <td className="py-2 tabular-nums">{m.roc_auc.toFixed(4)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>

            <div>
              <div className="flex items-center justify-between mb-2">
                <h2 className="text-xs font-mono font-semibold uppercase tracking-wider text-zinc-200">
                  RUL Regressor Benchmark (incl. PyTorch LSTM)
                </h2>
                <span className="text-[10px] font-mono text-cyan-300">
                  BEST: {metrics.rul.best_overall_model}
                </span>
              </div>
              <table className="w-full text-xs font-mono">
                <thead>
                  <tr className="text-[10px] uppercase text-zinc-500 border-b border-carbon-700 text-left">
                    <th className="pb-2">Model</th>
                    <th className="pb-2">MAE (hours)</th>
                    <th className="pb-2">RMSE (hours)</th>
                    <th className="pb-2">R² Score</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-carbon-800">
                  {Object.entries(rulComp).map(([name, m]: any) => (
                    <tr key={name} className={name === "pytorch_lstm" ? "bg-cyan-500/5" : ""}>
                      <td className="py-2 font-semibold text-zinc-100">{name}</td>
                      <td className="py-2 tabular-nums">{m.mae_hours.toFixed(3)}</td>
                      <td className="py-2 tabular-nums">{m.rmse_hours.toFixed(3)}</td>
                      <td className="py-2 tabular-nums text-cyan-300">{m.r2_score.toFixed(4)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>

          <div className="rg-panel p-4">
            <h2 className="text-xs font-mono font-semibold uppercase tracking-wider text-zinc-200 mb-1">
              Confusion Matrix ({bestModel})
            </h2>
            {cm ? (
              <PlotlyChart
                height={230}
                data={[
                  {
                    z: cm,
                    x: ["Pred Healthy", "Pred Risk"],
                    y: ["Actual Healthy", "Actual Risk"],
                    type: "heatmap",
                    colorscale: [
                      [0, "#14171f"],
                      [1, "#dc2626"],
                    ],
                    showscale: false,
                    text: cm.map((row: number[]) => row.map((v) => String(v))),
                    texttemplate: "%{text}",
                    textfont: { color: "#fff", size: 15 },
                  },
                ]}
                layout={{ margin: { t: 18, r: 18, b: 36, l: 88 } }}
              />
            ) : (
              <div className="text-xs font-mono text-zinc-500">No confusion matrix available.</div>
            )}
          </div>
        </div>
      )}

      {/* Top Feature Importance + Recommendations */}
      <div className="grid grid-cols-1 xl:grid-cols-2 gap-4">
        <div className="rg-panel p-4">
          <h2 className="text-xs font-mono font-semibold uppercase tracking-wider text-zinc-200 mb-1">
            Contributing Telemetry Features ({bestModel})
          </h2>
          <PlotlyChart
            height={250}
            data={[
              {
                y: topFeats.map((f: any) => f.feature).reverse(),
                x: topFeats.map((f: any) => f.importance).reverse(),
                type: "bar",
                orientation: "h",
                marker: { color: "#ef233c" },
              },
            ]}
            layout={{ margin: { t: 18, r: 16, b: 32, l: 138 } }}
          />
        </div>

        <div className="rg-panel p-4 space-y-3">
          <div className="flex items-center justify-between">
            <h2 className="text-xs font-mono font-semibold uppercase tracking-wider text-zinc-200">
              Evidence-Based Maintenance Queue
            </h2>
            <span className="text-[10px] font-mono text-zinc-500">
              {(summary.recommendations || []).length} ITEMS
            </span>
          </div>
          <div className="space-y-2.5 max-h-60 overflow-y-auto pr-1">
            {(summary.recommendations || []).map((rec: any) => (
              <div
                key={rec.id}
                className="p-3 rounded bg-carbon-950/75 border border-carbon-700 space-y-1.5"
              >
                <div className="flex items-center justify-between gap-2">
                  <div className="flex items-center gap-2">
                    <StatusBadge value={rec.priority} />
                    <StatusBadge value={rec.status} />
                  </div>
                  {canEdit && rec.status !== "resolved" && (
                    <div className="flex items-center gap-1.5">
                      {rec.status === "open" && (
                        <button
                          onClick={() => updateRec(rec.id, "acknowledged")}
                          className="text-[10px] font-mono px-2 py-0.5 rounded bg-cyan-500/15 border border-cyan-500/40 text-cyan-300"
                        >
                          Ack
                        </button>
                      )}
                      <button
                        onClick={() => updateRec(rec.id, "resolved")}
                        className="text-[10px] font-mono px-2 py-0.5 rounded bg-emerald-500/15 border border-emerald-500/40 text-emerald-300"
                      >
                        Resolve
                      </button>
                    </div>
                  )}
                </div>
                <div className="text-xs font-semibold text-zinc-100">{rec.title}</div>
                <div className="text-[11px] text-zinc-400 leading-relaxed">{rec.rationale}</div>
              </div>
            ))}
            {(summary.recommendations || []).length === 0 && (
              <div className="text-xs font-mono text-zinc-500 text-center py-6">
                All components operating within nominal synthetic thresholds.
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}

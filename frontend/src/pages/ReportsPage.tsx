import React, { useEffect, useState } from "react";
import { Download, FileText } from "lucide-react";
import { apiRequest, downloadPdf } from "../api/client";
import { SimulatedBanner } from "../components/Badges";

export function ReportsPage() {
  const [summary, setSummary] = useState<any>(null);
  const [downloading, setDownloading] = useState<string | null>(null);
  const [error, setError] = useState("");

  useEffect(() => {
    apiRequest("/api/reports/summary").then(setSummary).catch(() => {});
  }, []);

  const handleDownload = async (type: string) => {
    setError("");
    setDownloading(type);
    try {
      await downloadPdf(type);
    } catch (err: any) {
      setError(err.message);
    } finally {
      setDownloading(null);
    }
  };

  return (
    <div className="space-y-4">
      <SimulatedBanner />

      {error && (
        <div className="p-3 rounded border border-crimson-500/50 bg-crimson-600/15 text-xs font-mono text-red-300">
          {error}
        </div>
      )}

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
        {(summary?.available_reports || []).map((r: any) => (
          <div key={r.type} className="rg-panel p-5 flex flex-col justify-between space-y-4">
            <div className="space-y-2">
              <div className="flex items-center gap-2 text-crimson-400">
                <FileText size={18} />
                <span className="text-[10px] font-mono uppercase tracking-widest">
                  PDF Deliverable · {r.type}
                </span>
              </div>
              <h3 className="text-sm font-semibold text-zinc-100">{r.title}</h3>
              <p className="text-xs text-zinc-400 leading-relaxed">{r.description}</p>
            </div>
            <button
              onClick={() => handleDownload(r.type)}
              disabled={downloading !== null}
              className="w-full inline-flex items-center justify-center gap-2 py-2.5 rounded bg-crimson-600 hover:bg-crimson-500 disabled:opacity-50 text-xs font-mono font-bold uppercase tracking-wider text-white transition"
            >
              <Download size={14} />
              {downloading === r.type ? "Generating PDF..." : "Export PDF Report"}
            </button>
          </div>
        ))}
      </div>

      {summary?.metrics_snapshot && (
        <div className="rg-panel p-4">
          <h2 className="text-xs font-mono font-semibold uppercase tracking-wider text-zinc-200 mb-3">
            Current Report Data Coverage
          </h2>
          <div className="grid grid-cols-2 md:grid-cols-3 lg:grid-cols-6 gap-3 text-center">
            {Object.entries(summary.metrics_snapshot).map(([k, v]: any) => (
              <div key={k} className="p-3 rounded bg-carbon-950/75 border border-carbon-700">
                <div className="text-[10px] font-mono uppercase text-zinc-500">
                  {k.replace(/_/g, " ")}
                </div>
                <div className="mt-1 text-lg font-mono font-bold text-zinc-100 tabular-nums">
                  {typeof v === "boolean" ? (v ? "READY" : "NO") : v}
                </div>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}

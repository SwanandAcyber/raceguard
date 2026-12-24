import React, { useState } from "react";
import { ShieldCheck, AlertCircle } from "lucide-react";
import { useAuth } from "../context/AuthContext";
import { SimulatedBanner } from "../components/Badges";

const DEMO_ACCOUNTS = [
  { user: "admin", pass: "Admin@2026!", role: "ADMIN", desc: "Full access" },
  { user: "engineer", pass: "Engineer@2026!", role: "RACE ENGINEER", desc: "Sim, ML, Twin" },
  { user: "analyst", pass: "Analyst@2026!", role: "CYBER ANALYST", desc: "IDS, Attacks, Audit" },
  { user: "viewer", pass: "Viewer@2026!", role: "VIEWER", desc: "Read-only ops" },
];

export function LoginPage() {
  const { login } = useAuth();
  const [username, setUsername] = useState("admin");
  const [password, setPassword] = useState("Admin@2026!");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError("");
    setBusy(true);
    try {
      await login(username, password);
    } catch (err: any) {
      setError(err.message || "Authentication failed");
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="min-h-screen bg-carbon-950 rg-grid-bg flex flex-col items-center justify-center p-4">
      <div className="w-full max-w-md space-y-5">
        <div className="text-center space-y-2">
          <div className="inline-flex items-center justify-center w-12 h-12 rounded-lg bg-crimson-600/15 border border-crimson-500/60 shadow-[0_0_24px_rgba(239,35,60,0.2)]">
            <ShieldCheck className="text-crimson-500" size={26} />
          </div>
          <h1 className="font-mono text-2xl font-bold tracking-[0.2em] text-white">
            RACE<span className="text-crimson-500">GUARD</span>
          </h1>
          <p className="text-xs font-mono uppercase tracking-[0.16em] text-zinc-400">
            AI Motorsport Reliability &amp; Cybersecurity Platform
          </p>
        </div>

        <form onSubmit={handleSubmit} className="rg-panel p-6 space-y-4">
          <div className="flex items-center justify-between border-b border-carbon-700 pb-3">
            <span className="text-xs font-mono uppercase tracking-wider text-zinc-300">
              Operations Console Sign-In
            </span>
            <span className="text-[10px] font-mono text-emerald-400">JWT · RBAC</span>
          </div>

          {error && (
            <div className="flex items-center gap-2 p-2.5 rounded bg-crimson-600/15 border border-crimson-500/50 text-red-300 text-xs font-mono">
              <AlertCircle size={15} className="shrink-0" />
              <span>{error}</span>
            </div>
          )}

          <div className="space-y-1.5">
            <label className="block text-[10px] font-mono uppercase tracking-wider text-zinc-400">
              Username
            </label>
            <input
              type="text"
              value={username}
              onChange={(e) => setUsername(e.target.value)}
              className="w-full px-3 py-2 rounded bg-carbon-950 border border-carbon-700 text-sm font-mono text-zinc-100 focus:outline-none focus:border-crimson-500"
              required
            />
          </div>

          <div className="space-y-1.5">
            <label className="block text-[10px] font-mono uppercase tracking-wider text-zinc-400">
              Password
            </label>
            <input
              type="password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              className="w-full px-3 py-2 rounded bg-carbon-950 border border-carbon-700 text-sm font-mono text-zinc-100 focus:outline-none focus:border-crimson-500"
              required
            />
          </div>

          <button
            type="submit"
            disabled={busy}
            className="w-full py-2.5 rounded bg-crimson-600 hover:bg-crimson-500 disabled:opacity-50 text-white font-mono text-xs font-bold uppercase tracking-[0.16em] transition"
          >
            {busy ? "Authenticating..." : "Enter Operations Centre"}
          </button>

          <div className="pt-2 border-t border-carbon-700 space-y-2">
            <div className="text-[10px] font-mono uppercase tracking-wider text-zinc-500">
              Local Demo Role Credentials (Click to Fill)
            </div>
            <div className="grid grid-cols-2 gap-2">
              {DEMO_ACCOUNTS.map((acc) => (
                <button
                  type="button"
                  key={acc.user}
                  onClick={() => {
                    setUsername(acc.user);
                    setPassword(acc.pass);
                  }}
                  className="text-left p-2 rounded bg-carbon-950/80 border border-carbon-700 hover:border-crimson-500/60 transition"
                >
                  <div className="text-[10px] font-mono font-bold text-crimson-400">
                    {acc.role}
                  </div>
                  <div className="text-[11px] font-mono text-zinc-200">{acc.user}</div>
                  <div className="text-[10px] text-zinc-500">{acc.desc}</div>
                </button>
              ))}
            </div>
          </div>
        </form>

        <SimulatedBanner />
      </div>
    </div>
  );
}

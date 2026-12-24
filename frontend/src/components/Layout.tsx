import React from "react";
import {
  Activity,
  Bot,
  Cpu,
  FileText,
  Home,
  LogOut,
  ShieldAlert,
  Wrench,
  Radio,
} from "lucide-react";
import { useAuth } from "../context/AuthContext";
import { SimulatedBanner } from "./Badges";

export type NavKey =
  | "landing"
  | "overview"
  | "maintenance"
  | "security"
  | "twin"
  | "assistant"
  | "reports";

const NAV_ITEMS: { key: NavKey; label: string; sub: string; icon: React.ReactNode }[] = [
  { key: "landing", label: "Landing", sub: "Cinematic overview", icon: <Home size={17} /> },
  { key: "maintenance", label: "Predictive Maint.", sub: "ML & RUL Engine", icon: <Wrench size={17} /> },
  { key: "security", label: "Cybersecurity", sub: "IDS & HMAC Gate", icon: <ShieldAlert size={17} /> },
  { key: "twin", label: "Digital Twin", sub: "What-If Model", icon: <Cpu size={17} /> },
  { key: "assistant", label: "AI Assistant", sub: "Grounded RAG", icon: <Bot size={17} /> },
  { key: "reports", label: "Reports", sub: "PDF Exports", icon: <FileText size={17} /> },
];

interface LayoutProps {
  active: NavKey;
  onSelect: (k: NavKey) => void;
  wsConnected: boolean;
  simRunning: boolean;
  children: React.ReactNode;
}

export function Layout({ active, onSelect, wsConnected, simRunning, children }: LayoutProps) {
  const { user, logout } = useAuth();

  return (
    <div className="min-h-screen flex bg-carbon-950 text-zinc-100 rg-grid-bg">
      {/* Sidebar */}
      <aside className="w-60 shrink-0 bg-carbon-900/95 border-r border-carbon-700 flex flex-col">
        <div className="px-4 py-4 border-b border-carbon-700">
          <div className="flex items-center gap-2.5">
            <div className="w-8 h-8 rounded bg-crimson-600/20 border border-crimson-500/60 flex items-center justify-center">
              <div className="w-3 h-3 rounded-sm bg-crimson-500 shadow-[0_0_12px_#ef233c]" />
            </div>
            <div>
              <div className="font-mono font-bold tracking-[0.16em] text-sm text-white">
                RACE<span className="text-crimson-500">GUARD</span>
              </div>
              <div className="text-[10px] font-mono text-zinc-500 tracking-wider">
                RELIABILITY · CYBER OPS
              </div>
            </div>
          </div>
        </div>

        <nav className="flex-1 p-2.5 space-y-1">
          {NAV_ITEMS.map((item) => {
            const isActive = active === item.key;
            return (
              <button
                key={item.key}
                onClick={() => onSelect(item.key)}
                className={`w-full flex items-center gap-3 px-3 py-2.5 rounded-md text-left transition border ${
                  isActive
                    ? "bg-crimson-600/15 border-crimson-500/50 text-white"
                    : "border-transparent text-zinc-400 hover:text-zinc-100 hover:bg-carbon-800/80"
                }`}
              >
                <span className={isActive ? "text-crimson-500" : "text-zinc-500"}>
                  {item.icon}
                </span>
                <div className="min-w-0">
                  <div className="text-xs font-semibold tracking-wide truncate">
                    {item.label}
                  </div>
                  <div className="text-[10px] font-mono text-zinc-500 truncate">
                    {item.sub}
                  </div>
                </div>
              </button>
            );
          })}
        </nav>

        {/* System Link Status */}
        <div className="p-3 border-t border-carbon-700 space-y-2.5">
          <div className="px-2.5 py-2 rounded bg-carbon-950/70 border border-carbon-700 text-[10px] font-mono space-y-1.5">
            <div className="flex items-center justify-between">
              <span className="text-zinc-500">WS STREAM</span>
              <span className={wsConnected ? "text-emerald-400 flex items-center gap-1" : "text-amber-400"}>
                <Radio size={11} />
                {wsConnected ? "ONLINE" : "POLLING"}
              </span>
            </div>
            <div className="flex items-center justify-between">
              <span className="text-zinc-500">SIMULATOR</span>
              <span className={simRunning ? "text-crimson-400 font-semibold" : "text-zinc-400"}>
                {simRunning ? "● EMITTING" : "STANDBY"}
              </span>
            </div>
            <div className="flex items-center justify-between">
              <span className="text-zinc-500">CHASSIS</span>
              <span className="text-zinc-200">RG-01</span>
            </div>
          </div>

          <div className="flex items-center justify-between px-1">
            <div className="min-w-0">
              <div className="text-xs font-semibold text-zinc-200 truncate">
                {user?.full_name || user?.username}
              </div>
              <div className="text-[10px] font-mono uppercase text-crimson-400">
                {user?.role?.replace(/_/g, " ")}
              </div>
            </div>
            <button
              onClick={logout}
              title="Sign out"
              className="p-1.5 rounded text-zinc-400 hover:text-white hover:bg-carbon-800 border border-transparent hover:border-carbon-600"
            >
              <LogOut size={15} />
            </button>
          </div>
        </div>
      </aside>

      {/* Main Content */}
      <main className="flex-1 min-w-0 flex flex-col">
        <header className="h-12 px-5 border-b border-carbon-700 bg-carbon-900/80 backdrop-blur flex items-center justify-between gap-4 shrink-0">
          <div className="flex items-center gap-3 min-w-0">
            <span className="h-4 w-1 bg-crimson-500 rounded-full" />
            <h1 className="text-sm font-mono font-bold tracking-[0.12em] uppercase text-zinc-100 truncate">
              {NAV_ITEMS.find((n) => n.key === active)?.label}
            </h1>
            <span className="hidden md:inline text-[11px] font-mono text-zinc-500">
              // RG-01 OPERATIONS CONSOLE
            </span>
          </div>
          <div className="flex items-center gap-3 shrink-0">
            <SimulatedBanner compact />
            <span className="text-[10px] font-mono text-zinc-500 hidden sm:inline">
              HMAC-SHA256 · JWT · RBAC
            </span>
          </div>
        </header>

        <div className="flex-1 overflow-y-auto p-5 space-y-4">{children}</div>
      </main>
    </div>
  );
}

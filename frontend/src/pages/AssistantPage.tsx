import React, { useEffect, useState } from "react";
import { Bot, Database, Send } from "lucide-react";
import { apiRequest } from "../api/client";

interface Message {
  role: "user" | "assistant";
  content: string;
  mode?: string;
  citations?: { source_table: string; record_id: number; timestamp: string; summary: string }[];
}

export function AssistantPage() {
  const [status, setStatus] = useState<any>(null);
  const [input, setInput] = useState("");
  const [busy, setBusy] = useState(false);
  const [messages, setMessages] = useState<Message[]>([
    {
      role: "assistant",
      mode: "system",
      content:
        "I am the RaceGuard Grounded AI Engineering Assistant. Ask about component failure risk, cooling/vibration alerts, RUL priorities, or whether recent anomalies are mechanical faults vs. cybersecurity incidents. Every answer cites stored database records.",
    },
  ]);

  useEffect(() => {
    apiRequest("/api/assistant/status").then(setStatus).catch(() => {});
  }, []);

  const ask = async (question: string) => {
    const q = question.trim();
    if (!q || busy) return;
    setInput("");
    setMessages((prev) => [...prev, { role: "user", content: q }]);
    setBusy(true);
    try {
      const res = await apiRequest("/api/assistant/ask", {
        method: "POST",
        body: JSON.stringify({ question: q }),
      });
      setMessages((prev) => [
        ...prev,
        {
          role: "assistant",
          content: res.answer,
          mode: res.mode,
          citations: res.citations || [],
        },
      ]);
    } catch (err: any) {
      setMessages((prev) => [
        ...prev,
        { role: "assistant", content: `Error retrieving evidence: ${err.message}` },
      ]);
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="grid grid-cols-1 xl:grid-cols-4 gap-4 h-[calc(100vh-8.5rem)]">
      {/* Chat Panel */}
      <div className="xl:col-span-3 rg-panel flex flex-col overflow-hidden">
        <div className="px-4 py-3 border-b border-carbon-700 flex items-center justify-between">
          <div className="flex items-center gap-2">
            <Bot size={16} className="text-crimson-500" />
            <span className="text-xs font-mono font-semibold uppercase tracking-wider text-zinc-100">
              Evidence-Grounded RAG Console
            </span>
          </div>
          {status && (
            <span className="px-2 py-0.5 rounded text-[10px] font-mono border border-cyan-500/40 bg-cyan-500/10 text-cyan-300">
              {status.mode === "external_llm_rag" ? `LLM RAG (${status.llm_model})` : "LOCAL GROUNDED RAG"}
            </span>
          )}
        </div>

        <div className="flex-1 overflow-y-auto p-4 space-y-4">
          {messages.map((m, idx) => (
            <div key={idx} className={`flex ${m.role === "user" ? "justify-end" : "justify-start"}`}>
              <div
                className={`max-w-3xl rounded-lg p-3.5 text-xs leading-relaxed space-y-2.5 border ${
                  m.role === "user"
                    ? "bg-crimson-600/20 border-crimson-500/50 text-zinc-100 font-mono"
                    : "bg-carbon-950/90 border-carbon-700 text-zinc-200"
                }`}
              >
                <div className="whitespace-pre-wrap">{m.content}</div>
                {m.citations && m.citations.length > 0 && (
                  <div className="pt-2 border-t border-carbon-700 space-y-1">
                    <div className="text-[10px] font-mono uppercase tracking-wider text-zinc-500">
                      Retrieved Evidence Citations ({m.citations.length})
                    </div>
                    <div className="space-y-1">
                      {m.citations.slice(0, 6).map((c, ci) => (
                        <div
                          key={ci}
                          className="text-[10px] font-mono bg-carbon-900 px-2 py-1 rounded border border-carbon-800 text-zinc-400"
                        >
                          <span className="text-cyan-400">
                            {c.source_table}#{c.record_id}
                          </span>{" "}
                          <span className="text-zinc-600">[{c.timestamp}]</span> {c.summary}
                        </div>
                      ))}
                    </div>
                  </div>
                )}
              </div>
            </div>
          ))}
          {busy && (
            <div className="text-xs font-mono text-zinc-400 animate-pulse">
              Retrieving stored telemetry, ML predictions &amp; security records...
            </div>
          )}
        </div>

        <form
          onSubmit={(e) => {
            e.preventDefault();
            ask(input);
          }}
          className="p-3 border-t border-carbon-700 flex gap-2"
        >
          <input
            value={input}
            onChange={(e) => setInput(e.target.value)}
            placeholder="Ask about component risk, cooling alerts, vibration, or cyber vs. mechanical triage..."
            className="flex-1 px-3 py-2 rounded bg-carbon-950 border border-carbon-700 text-xs font-mono text-zinc-100 focus:outline-none focus:border-crimson-500"
          />
          <button
            type="submit"
            disabled={busy || !input.trim()}
            className="inline-flex items-center gap-1.5 px-4 py-2 rounded bg-crimson-600 hover:bg-crimson-500 disabled:opacity-50 text-xs font-mono font-bold text-white"
          >
            <Send size={13} /> Ask
          </button>
        </form>
      </div>

      {/* Right sidebar: prompts + indexed DB counts */}
      <div className="space-y-4">
        <div className="rg-panel p-4 space-y-2.5">
          <div className="text-[10px] font-mono uppercase tracking-wider text-zinc-400">
            Quick Engineering Prompts
          </div>
          <div className="space-y-1.5">
            {(status?.example_prompts || []).map((p: string, i: number) => (
              <button
                key={i}
                onClick={() => ask(p)}
                className="w-full text-left px-2.5 py-2 rounded bg-carbon-950/80 border border-carbon-700 hover:border-crimson-500/60 text-[11px] text-zinc-300 transition"
              >
                {p}
              </button>
            ))}
          </div>
        </div>

        {status?.indexed_records && (
          <div className="rg-panel p-4 space-y-2">
            <div className="flex items-center gap-1.5 text-[10px] font-mono uppercase tracking-wider text-zinc-400">
              <Database size={13} className="text-cyan-400" />
              Live RAG Evidence Store
            </div>
            <div className="space-y-1 text-[11px] font-mono">
              {Object.entries(status.indexed_records).map(([tbl, count]: any) => (
                <div key={tbl} className="flex justify-between text-zinc-400">
                  <span>{tbl}</span>
                  <span className="text-zinc-100 tabular-nums">{count}</span>
                </div>
              ))}
            </div>
          </div>
        )}
      </div>
    </div>
  );
}

import React from "react";
import { Badge } from "../components/Badges";
import { MetricCard } from "../components/MetricCard";

export function LandingPage() {
  return (
    <div className="min-h-screen rg-panel bg-main relative overflow-hidden">

      {/* Floating background elements */}
      <div className="absolute inset-0 overflow-hidden">
        <div className="absolute -top-4 -left-4 w-64 h-64 bg-racing-red/20 rounded-full blur-3xl animate-float" />
        <div className="absolute -bottom-6 -right-6 w-80 h-80 bg-emerald-500/20 rounded-full blur-3xl animate-float" style={{ animationDelay: "2s" }} />
        <div className="absolute top-1/2 left-1/2 -translate-x-1/2 -translate-y-1/2 w-96 h-96 bg-cyan-500/10 rounded-full blur-3xl animate-float" style={{ animationDelay: "4s" }} />
      </div>

      {/* Naval stripe accent */}
      <div className="absolute left-0 top-0 h-full w-px bg-gradient-to-b from-racing-red/30 to-transparent" />

      {/* Content */}
      <div className="relative z-10 min-h-screen flex flex-col items-center justify-center px-6 py-12 text-center">

        {/* Racing silhouette illustration */}
        <div className="relative w-64 h-64 mx-auto mb-12">
          <svg className="w-full h-full fill-none stroke-2 stroke-racing-red" viewBox="0 0 200 200" xmlns="http://www.w3.org/2000/svg">
            <path d="M100 20 C60 80, 40 120, 100 140 C160 120, 180 80, 160 40 Z" />
            <path d="M100 60 C80 100, 60 140, 80 160" strokeWidth="1" />
            <circle cx="100" cy="80" r="10" fill="racing-red" />
            <circle cx="120" cy="100" r="6" fill="white" />
            <circle cx="80" cy="100" r="6" fill="white" />
          </svg>
        </div>

        {/* Headline */}
        <h1 className="text-5xl md:text-6xl lg:text-7xl font-display font-bold tracking-tight mb-6 leading-tight">
          Know the failure<br />
          before the flag.
        </h1>

        {/* Subheadline */}
        <p className="text-xl md:text-2xl text-text-secondary max-w-2xl mx-auto mb-12 leading-relaxed">
          RaceGuard combines predictive maintenance, real-time telemetry analysis,
          and cybersecurity monitoring to keep your racing fleet at peak performance.
        </p>

        {/* CTA Buttons */}
        <div className="flex flex-col sm:flex-row gap-4 justify-center max-w-2xl">

          <a href="/overview" className="btn-premium btn-premium-red px-8 py-3.5 text-white font-semibold uppercase tracking-wider">
            Explore Platform
          </a>

          <a href="/twin" className="btn-premium px-8 py-3.5 text-gray-300 hover:text-white transition-colors">
            View Simulation
          </a>

        </div>

        {/* Feature highlights */}
        <div className="grid grid-cols-1 md:grid-cols-3 gap-6 mt-20 w-full max-w-3xl">

          <div>
            <div className="w-12 h-12 rounded-full bg-racing-red/10 flex items-center justify-center mb-4">
              <svg className="w-6 h-6 text-racing-red" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                <path d="M12 2L2 7l10 5 10-5-10-5z" />
                <path d="M2 7l10 5 10-5" />
                <path d="M7 10l5 10 5-10" />
                <path d="M12 22l5-5 5 5" />
              </svg>
            </div>
            <h3 className="text-xl font-display font-semibold mb-2">Predictive Maintenance</h3>
            <p className="text-sm text-text-secondary">AI-powered failure prediction and RUL estimation</p>
          </div>

          <div>
            <div className="w-12 h-12 rounded-full bg-success/10 flex items-center justify-center mb-4">
              <svg className="w-6 h-6 text-success" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                <circle cx="12" cy="12" r="10" />
                <path d="M12 6v6l4 2" />
              </svg>
            </div>
            <h3 className="text-xl font-display font-semibold mb-2">Telemetry Intelligence</h3>
            <p className="text-sm text-text-secondary">Real-time sensor data analysis and visualization</p>
          </div>

          <div>
            <div className="w-12 h-12 rounded-full bg-critical/10 flex items-center justify-center mb-4">
              <svg className="w-6 h-6 text-critical" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                <circle cx="12" cy="12" r="10" />
                <line x1="15" y1="9" x2="9" y2="15" />
                <line x1="9" y1="15" x2="15" y2="9" />
              </svg>
            </div>
            <h3 className="text-xl font-display font-semibold mb-2">Cybersecurity</h3>
            <p className="text-sm text-text-secondary">HMAC verification and intrusion detection</p>
          </div>

        </div>

      </div>

      {/* Footer */}
      <footer className="absolute bottom-6 left-1/2 -translate-x-1/2 text-xs text-zinc-500 uppercase tracking-wider">
        <p>RaceGuard v2.0 · Reliability & Cybersecurity Intelligence</p>
      </footer>

    </div>
  );
}
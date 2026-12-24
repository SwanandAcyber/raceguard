import React, { useEffect, useState } from "react";
import { io } from "socket.io-client";
import { Layout, NavKey } from "./components/Layout";
import { useAuth } from "./context/AuthContext";
import { LoginPage } from "./pages/LoginPage";
import { LandingPage } from "./pages/LandingPage";
import { OverviewPage } from "./pages/OverviewPage";
import { MaintenancePage } from "./pages/MaintenancePage";
import { CybersecurityPage } from "./pages/CybersecurityPage";
import { DigitalTwinPage } from "./pages/DigitalTwinPage";
import { AssistantPage } from "./pages/AssistantPage";
import { ReportsPage } from "./pages/ReportsPage";

export default function App() {
  const { user, loading, login } = useAuth();
  const [active, setActive] = useState<NavKey>("overview");
  const [wsConnected, setWsConnected] = useState(false);
  const [simRunning, setSimRunning] = useState(false);
  const [refreshSignal, setRefreshSignal] = useState(0);

  useEffect(() => {
    if (!user) return;
    const base = import.meta.env.VITE_API_BASE_URL || undefined;
    const socket = io(base, { transports: ["websocket", "polling"] });

    socket.on("connect", () => setWsConnected(true));
    socket.on("disconnect", () => setWsConnected(false));
    socket.on("telemetry_update", () => setRefreshSignal((s) => s + 1));
    socket.on("security_alert", () => setRefreshSignal((s) => s + 1));
    socket.on("anomaly_alert", () => setRefreshSignal((s) => s + 1));

    return () => {
      socket.disconnect();
    };
  }, [user]);

  if (loading) {
    return (
      <div className="min-h-screen bg-carbon-950 flex items-center justify-center font-mono text-xs text-zinc-400">
        Initializing RaceGuard Operations Console...
      </div>
    );
  }

  if (!user) {
    return <LoginPage />;
  }

  return (
    <Layout
      active={active}
      onSelect={setActive}
      wsConnected={wsConnected}
      simRunning={simRunning}
    >
      {active === "landing" && <LandingPage />}
      {active === "overview" && (
        <OverviewPage
          onSimStatusChange={setSimRunning}
          refreshSignal={refreshSignal}
        />
      )}
      {active === "maintenance" && <MaintenancePage />}
      {active === "security" && <CybersecurityPage refreshSignal={refreshSignal} />}
      {active === "twin" && <DigitalTwinPage />}
      {active === "assistant" && <AssistantPage />}
      {active === "reports" && <ReportsPage />}
    </Layout>
  );
}

import { useEffect, useMemo, useState } from "react";
import { getSession } from "../api";
import { socket } from "../socket";
import SimulationControls from "../components/SimulationControls";
import StatsCard from "../components/StatsCard";
import GrowthChart from "../components/GrowthChart";
import Leaderboard from "../components/Leaderboard";

export default function Home() {
  const [state, setState] = useState<any>(null);
  const [running, setRunning] = useState(false);

  useEffect(() => {
    getSession().then(setState);
  }, []);
  useEffect(() => {
    const onUpdate = (s: any) =>
      setState((prev: any) =>
        prev
          ? {
              ...prev,
              currentDate: s.currentDate,
              currentPoolValue: s.currentPoolValue,
              totalDeposits: s.totalDeposits,
              totalUnits: s.totalUnits,
            }
          : prev
      );
    const onTick = (t: any) =>
      setState((prev: any) =>
        prev
          ? {
              ...prev,
              portfolioHistory: [
                ...prev.portfolioHistory,
                {
                  date: t.date,
                  portfolioValue: t.portfolioValue,
                  marketValue: t.marketValue,
                },
              ],
              currentDate: t.date,
              currentPoolValue: t.portfolioValue,
            }
          : prev
      );
    const onRunning = (r: any) => setRunning(!!r.isRunning);
    socket.on("state_update", onUpdate);
    socket.on("tick", onTick);
    socket.on("running", onRunning);
    return () => {
      socket.off("state_update", onUpdate);
      socket.off("tick", onTick);
      socket.off("running", onRunning);
    };
  }, []);

  const aiGainPct = useMemo(() => {
    if (!state || !state.totalDeposits) return 0;
    const pv = state.currentPoolValue || 0,
      td = state.totalDeposits || 0;
    return td > 0 ? ((pv - td) / td) * 100 : 0;
  }, [state]);

  if (!state) return <div style={{ padding: 16 }}>Loading…</div>;

  return (
    <div style={{ padding: 16, display: "grid", gap: 16 }}>
      <div style={section}>
        <div style={{ fontSize: 22, color: "#8fd0ff" }}>Simulation Time</div>
        <div style={{ fontSize: 36, letterSpacing: 2 }}>
          {friendlyMonth(state.currentDate)}
        </div>
        <SimulationControls running={running} />
      </div>

      <div
        style={{
          display: "grid",
          gridTemplateColumns: "repeat(4, 1fr)",
          gap: 12,
        }}
      >
        <StatsCard
          title="Total Deposits"
          value={`$${(state.totalDeposits || 0).toLocaleString()}`}
        />
        <StatsCard
          title="Current Pool Value"
          value={`$${(state.currentPoolValue || 0).toLocaleString()}`}
        />
        <StatsCard
          title="AI Portfolio Gain"
          value={`${aiGainPct.toFixed(2)}%`}
          accent
        />
        <StatsCard
          title="Active Investors"
          value={String((state.users || []).length)}
        />
      </div>

      <div style={{ display: "grid", gridTemplateColumns: "2fr 1fr", gap: 16 }}>
        <div style={panel}>
          <h3>Portfolio Growth vs. Market</h3>
          <GrowthChart data={state.portfolioHistory} />
        </div>
        <div style={panel}>
          <h3>Leaderboard</h3>
          <Leaderboard users={state.users} />
        </div>
      </div>
    </div>
  );
}
const section = {
  background: "#0f1821",
  border: "1px solid #2a3b4c",
  padding: 16,
  borderRadius: 10,
} as const;
const panel = {
  background: "#0f1821",
  border: "1px solid #2a3b4c",
  padding: 16,
  borderRadius: 10,
} as const;
function friendlyMonth(yyyy_mm: string) {
  if (!yyyy_mm) return "";
  const [y, m] = yyyy_mm.split("-").map(Number);
  return new Date(y, (m || 1) - 1, 1).toLocaleDateString(undefined, {
    year: "numeric",
    month: "long",
  });
}

import { useEffect, useState } from "react";
import { getSession } from "../api";
import { socket } from "../socket";
import Chart from "../components/Chart";
import Leaderboard from "../components/Leaderboard";

export default function Dashboard() {
  const [state, setState] = useState<any>(null);

  useEffect(() => {
    getSession().then(setState);
    socket.on("state_update", (s) =>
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
      )
    );
    socket.on("tick", (t) => {
      setState((prev: any) => {
        if (!prev) return prev;
        const ph = [
          ...prev.portfolioHistory,
          {
            date: t.date,
            portfolioValue: t.portfolioValue,
            marketValue: t.marketValue,
          },
        ];
        return {
          ...prev,
          portfolioHistory: ph,
          currentDate: t.date,
          currentPoolValue: t.portfolioValue,
        };
      });
    });
    return () => {
      socket.off("state_update");
      socket.off("tick");
    };
  }, []);

  if (!state) return <div style={{ padding: 16 }}>Loading session…</div>;

  return (
    <div
      style={{
        display: "grid",
        gridTemplateColumns: "1fr 1fr",
        gap: 16,
        padding: 16,
      }}
    >
      <div style={{ border: "1px solid #ddd", padding: 12 }}>
        <h3>Pool vs Market</h3>
        <div>Date: {state.currentDate}</div>
        <div>Total Deposits: ${state.totalDeposits?.toFixed(2)}</div>
        <div>Pool Value: ${state.currentPoolValue?.toFixed(2)}</div>
        <Chart data={state.portfolioHistory} />
      </div>
      <div style={{ border: "1px solid #ddd", padding: 12 }}>
        <h3>Leaderboard</h3>
        <Leaderboard users={state.users} />
      </div>
    </div>
  );
}

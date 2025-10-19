import { useEffect, useMemo, useState } from "react";
import {
  getPortfolio,
  deposit as apiDeposit,
  withdraw as apiWithdraw,
} from "../api";
import { useNavigate } from "react-router-dom";
import { socket } from "../socket";

export default function Portfolio() {
  const navigate = useNavigate();
  const userIdStr = localStorage.getItem("sb_userId");
  const userId = userIdStr ? parseInt(userIdStr) : 0;

  const [state, setState] = useState<any>(null);
  const user = state?.users?.[0];

  useEffect(() => {
    if (!userId) {
      navigate("/join");
      return;
    }
    getPortfolio(userId).then(setState);

    // live updates: when state_update broadcasts, refresh just this user's slice
    const onUpdate = (full: any) => {
      const me = (full.users || []).find((u: any) => u.id === userId);
      if (me) {
        setState({
          ...full,
          users: [me],
        });
      }
    };
    socket.on("state_update", onUpdate);
    return () => socket.off("state_update", onUpdate);
  }, [userId]);

  const ownershipPct = useMemo(() => {
    if (!state || !user || !state.totalUnits) return 0;
    return (user.units / state.totalUnits) * 100;
  }, [state, user]);

  const actualGainPct = useMemo(() => {
    if (!user) return 0;
    const currentValue = user.currentValue || 0,
      td = user.totalDeposited || 0;
    return td > 0 ? ((currentValue - td) / td) * 100 : 0;
  }, [user]);

  const [depositAmt, setDepositAmt] = useState(0);
  const [withdrawAmt, setWithdrawAmt] = useState(0);

  async function doDeposit() {
    if (!user) return;
    const res = await apiDeposit({ userId, amount: depositAmt });
    if (res.ok === false && res.reason === "not_started") {
      alert(`Deposits enabled starting ${user.startYear}.`);
    }
    setDepositAmt(0);
  }
  async function doWithdraw() {
    if (!user) return;
    await apiWithdraw({ userId, amount: withdrawAmt });
    setWithdrawAmt(0);
  }

  if (!state || !user) return <div style={{ padding: 16 }}>Loading…</div>;

  const currentYear = Number((state.currentDate || "").split("-")[0] || 0);
  const depositEnabled = currentYear >= (user.startYear || 9999);

  return (
    <div style={{ padding: 16, display: "grid", gap: 16 }}>
      <div style={panel}>
        <h2 style={{ marginTop: 0 }}>Welcome, {user.name}</h2>
        <div>
          Simulation Date: <b>{state.currentDate}</b>
        </div>
        <div
          style={{
            display: "grid",
            gridTemplateColumns: "repeat(4,1fr)",
            gap: 12,
            marginTop: 10,
          }}
        >
          <Stat
            label="Available Cash"
            value={`$${(user.cash || 0).toLocaleString()}`}
          />
          <Stat
            label="Total Deposited"
            value={`$${(user.totalDeposited || 0).toLocaleString()}`}
          />
          <Stat label="Ownership" value={`${ownershipPct.toFixed(2)}%`} />
          <Stat
            label="Actual Gain"
            value={`${actualGainPct.toFixed(2)}%`}
            green
          />
        </div>

        <div
          style={{
            display: "grid",
            gridTemplateColumns: "1fr 1fr",
            gap: 12,
            marginTop: 16,
          }}
        >
          <div style={subpanel}>
            <b>Deposit from Cash: ${depositAmt}</b>
            <input
              type="range"
              min={0}
              max={Math.floor(user.cash || 0)}
              value={depositAmt}
              onChange={(e) => setDepositAmt(parseInt(e.target.value))}
            />
            <button
              onClick={doDeposit}
              disabled={!depositEnabled || !depositAmt}
              style={btnPrimary}
            >
              {depositEnabled
                ? "Deposit"
                : `Deposits open in ${user.startYear}`}
            </button>
          </div>
          <div style={subpanel}>
            <b>Withdraw to Cash: ${withdrawAmt}</b>
            <input
              type="range"
              min={0}
              max={Math.floor(
                Math.max(user.currentValue, user.totalDeposited) || 0
              )}
              value={withdrawAmt}
              onChange={(e) => setWithdrawAmt(parseInt(e.target.value))}
            />
            <button
              onClick={doWithdraw}
              disabled={!withdrawAmt}
              style={btnSecondary}
            >
              Withdraw
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}

function Stat({
  label,
  value,
  green,
}: {
  label: string;
  value: string;
  green?: boolean;
}) {
  return (
    <div
      style={{
        background: "#0b131b",
        border: "1px solid #2a3b4c",
        padding: 12,
        borderRadius: 10,
      }}
    >
      <div style={{ color: "#8fbad1" }}>{label}</div>
      <div style={{ fontSize: 22, color: green ? "#00c853" : "#d9f0ff" }}>
        {value}
      </div>
    </div>
  );
}
const panel = {
  background: "#0f1821",
  border: "1px solid #2a3b4c",
  padding: 16,
  borderRadius: 10,
} as const;
const subpanel = {
  background: "#0b131b",
  border: "1px solid #2a3b4c",
  padding: 12,
  borderRadius: 10,
  display: "grid",
  gap: 10,
} as const;
const btnPrimary = {
  padding: "8px 10px",
  border: "1px solid #3da7c4",
  background: "#3da7c4",
  color: "#08131a",
  borderRadius: 6,
} as const;
const btnSecondary = {
  padding: "8px 10px",
  border: "1px solid #2a3b4c",
  background: "#17222d",
  color: "#d9f0ff",
  borderRadius: 6,
} as const;

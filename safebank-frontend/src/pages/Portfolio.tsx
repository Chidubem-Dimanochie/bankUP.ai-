import { useEffect, useMemo, useState } from "react";
import { useNavigate } from "react-router-dom";
import {
  getPortfolio,
  deposit as apiDeposit,
  withdraw as apiWithdraw,
  respondPrompt,
} from "../api";
import { socket } from "../socket";

/** ---------- styles (declare BEFORE use) ---------- */
const SB_PANEL = {
  background: "#0f1821",
  border: "1px solid #2a3b4c",
  padding: 16,
  borderRadius: 10,
} as const;

const SB_SUBPANEL = {
  background: "#0b131b",
  border: "1px solid #2a3b4c",
  padding: 12,
  borderRadius: 10,
  display: "grid",
  gap: 10,
} as const;

const SB_BTN_PRIMARY = {
  padding: "8px 10px",
  border: "1px solid #3da7c4",
  background: "#3da7c4",
  color: "#08131a",
  borderRadius: 6,
} as const;

const SB_BTN_SECONDARY = {
  padding: "8px 10px",
  border: "1px solid #2a3b4c",
  background: "#17222d",
  color: "#d9f0ff",
  borderRadius: 6,
} as const;

/** ---------- component ---------- */
export default function Portfolio() {
  const navigate = useNavigate();
  const userIdStr =
    typeof window !== "undefined" ? localStorage.getItem("sb_userId") : null;
  const userId = userIdStr ? parseInt(userIdStr) : 0;

  const [state, setState] = useState<any>(null);
  const user = state?.users?.[0];

  // Prompt/notification UI
  const [activePrompt, setActivePrompt] = useState<any | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  // redirect to /join if not logged in
  useEffect(() => {
    if (!userId) navigate("/join");
  }, [userId, navigate]);

  // initial load + live updates
  useEffect(() => {
    if (!userId) return;
    getPortfolio(userId).then(setState);

    // When server broadcasts full state, keep only THIS user
    const onUpdate = (full: any) => {
      const me = (full.users || []).find((u: any) => u.id === userId);
      if (me) setState({ ...full, users: [me] });
    };

    const onPrompt = (ev: any) => {
      if (ev?.userId === userId) {
        setActivePrompt(ev);
        window.scrollTo({ top: 0, behavior: "smooth" });
      }
    };

    const onNotify = (ev: any) => {
      if (ev?.userId === userId) {
        setNotice(ev.message || "Scheduled action executing");
        setTimeout(() => setNotice(null), 4000);
      }
    };

    socket.on("state_update", onUpdate);
    socket.on("prompt", onPrompt);
    socket.on("notify", onNotify);

    return () => {
      socket.off("state_update", onUpdate);
      socket.off("prompt", onPrompt);
      socket.off("notify", onNotify);
    };
  }, [userId]);

  // ---------- Savings Account math (replaces Ownership/old actualGainPct) ----------
  const unitVal = useMemo(() => {
    const totalUnits = state?.totalUnits ?? 0;
    const pool = state?.currentPoolValue ?? 0;
    return totalUnits > 0 ? pool / totalUnits : 0;
  }, [state?.totalUnits, state?.currentPoolValue]);

  const currentValue = useMemo(
    () => (user?.units ?? 0) * unitVal,
    [user?.units, unitVal]
  );

  // Never show below principal (your "safe bank" display)
  const displayValue = useMemo(
    () => Math.max(currentValue, user?.totalDeposited ?? 0),
    [currentValue, user?.totalDeposited]
  );

  // Show gain % even before withdrawing
  const actualGainPct = useMemo(() => {
    const principal = user?.totalDeposited ?? 0;
    return principal > 0 ? ((currentValue - principal) / principal) * 100 : 0;
  }, [currentValue, user?.totalDeposited]);

  const [depositAmt, setDepositAmt] = useState(0);
  const [withdrawAmt, setWithdrawAmt] = useState(0);

  const currentYear = Number((state?.currentDate || "").split("-")[0] || 0);
  const depositEnabled = !!user && currentYear >= (user.startYear || 9999);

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

  async function answerPrompt(decision: "yes" | "no") {
    if (!activePrompt) return;
    await respondPrompt({ promptId: activePrompt.promptId, decision });
    setActivePrompt(null);
  }

  if (!state || !user) return <div style={{ padding: 16 }}>Loading…</div>;

  return (
    <div style={{ padding: 16, display: "grid", gap: 16 }}>
      {/* Notification (auto hides) */}
      {notice && (
        <div
          style={{
            background: "#153c24",
            border: "1px solid #2e7d32",
            padding: 12,
            borderRadius: 8,
          }}
        >
          ✅ {notice}
        </div>
      )}

      {/* Life-event prompt (pushes portfolio card down while visible) */}
      {activePrompt && (
        <div
          style={{
            background: "#0b131b",
            border: "2px solid #3da7c4",
            padding: 16,
            borderRadius: 10,
          }}
        >
          <div style={{ display: "flex", gap: 10, alignItems: "center" }}>
            <div style={{ fontSize: 28 }}>{activePrompt.icon || "❓"}</div>
            <div>
              <div style={{ fontSize: 18, fontWeight: 700 }}>
                {activePrompt.title}
              </div>
              <div style={{ opacity: 0.95 }}>{activePrompt.message}</div>
              <div style={{ opacity: 0.7, fontSize: 12, marginTop: 4 }}>
                If yes, executes on {activePrompt.executeDate}.
              </div>
            </div>
          </div>
          <div style={{ display: "flex", gap: 8, marginTop: 10 }}>
            <button
              onClick={() => answerPrompt("yes")}
              style={{
                padding: "8px 12px",
                borderRadius: 6,
                border: "1px solid #2a3b4c",
                background: "#1ea94b",
                color: "#fff",
              }}
            >
              Yes
            </button>
            <button
              onClick={() => answerPrompt("no")}
              style={{
                padding: "8px 12px",
                borderRadius: 6,
                border: "1px solid #2a3b4c",
                background: "#7a1f1f",
                color: "#fff",
              }}
            >
              No
            </button>
          </div>
        </div>
      )}

      {/* Portfolio panel */}
      <div style={SB_PANEL}>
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
            value={`$${(user.cash ?? 0).toLocaleString()}`}
          />
          <Stat
            label="Total Deposited"
            value={`$${(user.totalDeposited ?? 0).toLocaleString()}`}
          />
          {/* CHANGED: Ownership → Savings Account (running value) */}
          <Stat
            label="Savings Account"
            value={`$${displayValue.toLocaleString()}`}
          />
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
          <div style={SB_SUBPANEL}>
            <b>Deposit from Cash: ${depositAmt}</b>
            <input
              type="range"
              min={0}
              max={Math.floor(user.cash ?? 0)}
              value={depositAmt}
              onChange={(e) => setDepositAmt(parseInt(e.target.value))}
            />
            <button
              onClick={doDeposit}
              disabled={!depositEnabled || !depositAmt}
              style={SB_BTN_PRIMARY}
            >
              {depositEnabled
                ? "Deposit"
                : `Deposits open in ${user.startYear}`}
            </button>
          </div>

          <div style={SB_SUBPANEL}>
            <b>Withdraw to Cash: ${withdrawAmt}</b>
            <input
              type="range"
              min={0}
              max={Math.floor(Math.max(currentValue, user.totalDeposited ?? 0))}
              value={withdrawAmt}
              onChange={(e) => setWithdrawAmt(parseInt(e.target.value))}
            />
            <button
              onClick={doWithdraw}
              disabled={!withdrawAmt}
              style={SB_BTN_SECONDARY}
            >
              Withdraw
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}

/** helper */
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
      <div style={{ color: "#d9f0ff" }}>{label}</div>
      <div style={{ fontSize: 22, color: green ? "#00c853" : "#ffffff" }}>
        {value}
      </div>
    </div>
  );
}

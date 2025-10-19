import { useEffect, useState } from "react";
import { socket } from "../socket";
import { deposit, withdraw, getSession } from "../api";

export default function Admin() {
  const [running, setRunning] = useState(false);
  const [session, setSession] = useState<any>(null);
  const [userId, setUserId] = useState<number>(0);
  const [amount, setAmount] = useState<number>(1000);

  useEffect(() => {
    getSession().then(setSession);
    socket.on("running", (r) => setRunning(r.isRunning));
    return () => {
      socket.off("running");
    };
  }, []);

  return (
    <div style={{ padding: 16, display: "grid", gap: 16 }}>
      <div style={{ border: "1px solid #ddd", padding: 12 }}>
        <h3>Simulation Control</h3>
        <button onClick={() => socket.emit("toggle_run", { run: !running })}>
          {running ? "Pause" : "Start"}
        </button>
        <div style={{ marginTop: 8 }}>Current Date: {session?.currentDate}</div>
      </div>

      <div style={{ border: "1px solid #ddd", padding: 12 }}>
        <h3>Force Deposit/Withdraw (for demo)</h3>
        <input
          type="number"
          placeholder="User ID"
          value={userId}
          onChange={(e) => setUserId(parseInt(e.target.value))}
        />
        <input
          type="number"
          placeholder="Amount"
          value={amount}
          onChange={(e) => setAmount(parseFloat(e.target.value))}
        />
        <div style={{ display: "flex", gap: 8 }}>
          <button onClick={() => deposit({ userId, amount })}>Deposit</button>
          <button onClick={() => withdraw({ userId, amount })}>Withdraw</button>
        </div>
      </div>
    </div>
  );
}

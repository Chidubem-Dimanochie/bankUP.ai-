import { socket } from "../socket";
import { resetAll } from "../api";

export default function SimulationControls({ running }: { running: boolean }) {
  const isAdmin = localStorage.getItem("sb_isAdmin") === "true";
  const name = localStorage.getItem("sb_name") || "";
  const password = localStorage.getItem("sb_password") || "";

  async function doReset() {
    const r = await resetAll({ name, password });
    if (r?.ok !== true) {
      alert("Reset blocked (admin only).");
    }
  }

  function toggleRun() {
    // Include creds so backend can enforce admin on the socket event
    socket.emit("toggle_run", { run: !running, name, password });
  }

  return (
    <div style={{ display: "flex", gap: 8, marginTop: 12 }}>
      {/* Start/Pause is admin-only */}
      {isAdmin && (
        <button
          onClick={toggleRun}
          style={{
            padding: "8px 10px",
            borderRadius: 6,
            border: "1px solid #2a3b4c",
            background: running ? "#c0392b" : "#1ea94b",
            color: "#fff",
          }}
        >
          {running ? "Pause" : "Start"}
        </button>
      )}

      {/* Reset is admin-only (already enforced server-side too) */}
      {isAdmin && (
        <button
          onClick={doReset}
          style={{
            padding: "8px 10px",
            borderRadius: 6,
            border: "1px solid #2a3b4c",
            background: "#aa3e3e",
            color: "#fff",
          }}
        >
          Reset
        </button>
      )}
    </div>
  );
}

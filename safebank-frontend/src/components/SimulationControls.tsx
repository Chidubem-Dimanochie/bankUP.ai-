import { socket } from "../socket";
import { resetAll } from "../api";

export default function SimulationControls({ running }: { running: boolean }) {
  async function doReset() {
    await resetAll();
    // server broadcasts fresh state; nothing else needed
  }
  return (
    <div style={{ display: "flex", gap: 8, marginTop: 12 }}>
      <button
        onClick={() => socket.emit("toggle_run", { run: !running })}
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
    </div>
  );
}

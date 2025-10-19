import { QRCodeCanvas } from "qrcode.react";

export default function QRCodeModal({ onClose }: { onClose: () => void }) {
  const joinUrl = window.location.origin + "/join";
  return (
    <div style={overlay}>
      <div style={card}>
        <h3 style={{ marginTop: 0 }}>Scan to Join</h3>
        <QRCodeCanvas value={joinUrl} />
        <div style={{ marginTop: 8, fontSize: 12, color: "#8fbad1" }}>
          {joinUrl}
        </div>
        <div style={{ display: "flex", gap: 8, marginTop: 12 }}>
          <button onClick={onClose} style={btnSecondary}>
            Close
          </button>
          <a href="/join" style={{ ...btnPrimary, textDecoration: "none" }}>
            Join Now
          </a>
        </div>
      </div>
    </div>
  );
}
const overlay = {
  position: "fixed",
  inset: 0,
  background: "rgba(0,0,0,.5)",
  display: "grid",
  placeItems: "center",
  zIndex: 9999,
} as const;
const card = {
  background: "#0f1821",
  color: "#d9f0ff",
  padding: 20,
  borderRadius: 10,
  width: 300,
  textAlign: "center",
  border: "1px solid #2a3b4c",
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

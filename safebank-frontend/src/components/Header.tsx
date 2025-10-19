import { Link, useLocation } from "react-router-dom";
import { useState } from "react";
import QRCodeModal from "./QRCodeModal";

export default function Header() {
  const [qrOpen, setQrOpen] = useState(false);
  const { pathname } = useLocation();
  return (
    <>
      <header
        style={{
          display: "flex",
          alignItems: "center",
          justifyContent: "space-between",
          padding: "12px 16px",
          background: "#1f2833",
          color: "#ffffff",
          borderBottom: "1px solid #16202b",
        }}
      >
        <div style={{ fontWeight: 700 }}>📈 SafeBank AI</div>
        <nav style={{ display: "flex", gap: 10 }}>
          {/* Everyone can view Home */}
          <Link
            to="/"
            style={linkStyle(pathname === "/" || pathname === "/home")}
          >
            Home
          </Link>

          {/* Portfolio (user-only; page itself handles redirect to /join if not logged in) */}
          <Link to="/portfolio" style={linkStyle(pathname === "/portfolio")}>
            My Portfolio
          </Link>

          {/* QR opens login/create page (/join) */}
          <button onClick={() => setQrOpen(true)} style={btn}>
            Scan QR Code to Join
          </button>
        </nav>
      </header>
      {qrOpen && <QRCodeModal onClose={() => setQrOpen(false)} />}
    </>
  );
}

const btn = {
  padding: "6px 10px",
  border: "1px solid #3da7c4",
  background: "#3da7c4",
  color: "#08131a",
  borderRadius: 6,
} as const;

function linkStyle(active: boolean) {
  return {
    padding: "6px 10px",
    borderRadius: 6,
    color: "#ffffff",
    textDecoration: "none",
    background: active ? "#0b1620" : "transparent",
    border: active ? "1px solid #2e4051" : "1px solid transparent",
  } as const;
}

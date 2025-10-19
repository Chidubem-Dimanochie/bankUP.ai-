import { useState } from "react";
import { addUser, login } from "../api";
import { QRCodeCanvas } from "qrcode.react";
import { useNavigate } from "react-router-dom";

export default function Join() {
  const [mode, setMode] = useState<"register" | "login">("register");
  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("pass");
  const navigate = useNavigate();

  const handle = async (e: any) => {
    e.preventDefault();
    try {
      if (mode === "register") {
        const r = await addUser({ name, email, password });
        if (r.ok) {
          localStorage.setItem("sb_userId", String(r.userId));
          navigate("/portfolio");
        }
      } else {
        const r = await login({ name, password });
        if (r.ok) {
          localStorage.setItem("sb_userId", String(r.userId));
          navigate("/portfolio");
        } else {
          alert("Invalid credentials");
        }
      }
    } catch (e: any) {
      alert("Error creating/logging in user");
    }
  };

  const joinUrl = window.location.origin + "/join";

  return (
    <div style={{ padding: 16, display: "grid", gap: 16 }}>
      <div style={{ border: "1px solid #ddd", padding: 12 }}>
        <h3>Scan to Join</h3>
        <QRCodeCanvas value={joinUrl} />
        <div style={{ marginTop: 8 }}>{joinUrl}</div>
      </div>

      <div style={{ border: "1px solid #ddd", padding: 12 }}>
        <h3>{mode === "register" ? "Create Player" : "Login"}</h3>
        <form
          onSubmit={handle}
          style={{ display: "grid", gap: 8, maxWidth: 360 }}
        >
          <input
            placeholder="Username"
            value={name}
            onChange={(e) => setName(e.target.value)}
            required
          />
          {mode === "register" && (
            <input
              placeholder="Email"
              type="email"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              required
            />
          )}
          <input
            placeholder="Password"
            type="password"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            required
          />
          <button type="submit">
            {mode === "register" ? "Create Player" : "Login"}
          </button>
        </form>
        <button
          style={{ marginTop: 8 }}
          onClick={() => setMode(mode === "register" ? "login" : "register")}
        >
          Switch to {mode === "register" ? "Login" : "Register"}
        </button>
      </div>
    </div>
  );
}

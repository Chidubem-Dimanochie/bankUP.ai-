import { BrowserRouter, Routes, Route } from "react-router-dom";
import Header from "./components/Header";
import Home from "./pages/Home";
import Portfolio from "./pages/Portfolio";
import Join from "./pages/Join";
import "./index.css";

export default function App() {
  return (
    <BrowserRouter>
      <Header />
      <Routes>
        {/* Home is public */}
        <Route path="/" element={<Home />} />
        <Route path="/home" element={<Home />} />

        {/* Portfolio requires a userId (Portfolio.tsx already redirects to /join if missing) */}
        <Route path="/portfolio" element={<Portfolio />} />

        {/* Login / Create Player */}
        <Route path="/join" element={<Join />} />
      </Routes>
    </BrowserRouter>
  );
}

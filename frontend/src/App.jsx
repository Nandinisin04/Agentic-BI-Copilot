import { useEffect, useState } from "react";
import { NavLink, Route, Routes } from "react-router-dom";

import { checkHealth } from "./api/client.js";
import BusinessDocs from "./components/BusinessDocs.jsx";
import ConnectDB from "./components/ConnectDB.jsx";
import Benchmark from "./pages/Benchmark.jsx";
import Home from "./pages/Home.jsx";

const navLinkStyle = ({ isActive }) => ({
  color: isActive ? "#fff" : "#a0aec0",
  textDecoration: "none",
  fontWeight: isActive ? 600 : 400,
});

export default function App() {
  const [healthStatus, setHealthStatus] = useState("loading");
  const [dbStatus, setDbStatus] = useState(null);
  const [sessionId, setSessionId] = useState(null);

  useEffect(() => {
    checkHealth()
      .then((res) => {
        setHealthStatus(res.data.status === "ok" ? "ok" : "error");
        setDbStatus(res.data.database ?? null);
      })
      .catch(() => setHealthStatus("error"));
  }, []);

  const handleSessionUpdate = (data) => {
    if (data?.session_id) setSessionId(data.session_id);
  };

  return (
    <div className="app-layout">
      <aside className="sidebar">
        <nav style={{ display: "flex", gap: 16, marginBottom: 24, fontSize: 14 }}>
          <NavLink to="/" end style={navLinkStyle}>
            Home
          </NavLink>
          <NavLink to="/benchmark" style={navLinkStyle}>
            Benchmark
          </NavLink>
        </nav>

        <h2>Data Source</h2>
        <p style={{ fontSize: 13, color: "#a0aec0" }}>
          Upload a file, or connect a PostgreSQL database:
        </p>
        <ConnectDB sessionId={sessionId} onConnected={handleSessionUpdate} />

        <BusinessDocs />

        <h2 style={{ marginTop: 32 }}>Backend Status</h2>
        <div className={`status-badge ${healthStatus}`}>
          {healthStatus === "ok" && "● Connected"}
          {healthStatus === "loading" && "● Checking..."}
          {healthStatus === "error" && "● Unreachable"}
        </div>
        {dbStatus && (
          <div style={{ fontSize: 12, color: "#718096", marginTop: 8 }}>
            Database: {dbStatus}
          </div>
        )}
        {sessionId && (
          <div style={{ fontSize: 11, color: "#718096", marginTop: 8, wordBreak: "break-all" }}>
            Session: {sessionId}
          </div>
        )}
      </aside>

      <main className="main-area">
        <Routes>
          <Route
            path="/"
            element={<Home sessionId={sessionId} onSessionUpdate={handleSessionUpdate} />}
          />
          <Route path="/benchmark" element={<Benchmark />} />
        </Routes>
      </main>
    </div>
  );
}

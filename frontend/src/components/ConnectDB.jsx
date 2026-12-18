import { useState } from "react";

import { connectDatabase } from "../api/client.js";

const initialForm = { host: "", port: "5432", database: "", username: "", password: "" };

export default function ConnectDB({ sessionId, onConnected }) {
  const [form, setForm] = useState(initialForm);
  const [status, setStatus] = useState("idle"); // idle | connecting | done | error
  const [error, setError] = useState(null);
  const [tables, setTables] = useState([]);

  const update = (field) => (e) => setForm((f) => ({ ...f, [field]: e.target.value }));

  const submit = async (e) => {
    e.preventDefault();
    setStatus("connecting");
    setError(null);
    try {
      const res = await connectDatabase(
        { ...form, port: Number(form.port) },
        sessionId
      );
      setTables(res.data.tables);
      setStatus("done");
      onConnected?.(res.data);
    } catch (err) {
      setError(err.response?.data?.detail || err.message);
      setStatus("error");
    }
  };

  return (
    <form onSubmit={submit} style={{ display: "flex", flexDirection: "column", gap: 8 }}>
      <input placeholder="Host" value={form.host} onChange={update("host")} required style={inputStyle} />
      <input placeholder="Port" value={form.port} onChange={update("port")} required style={inputStyle} />
      <input
        placeholder="Database"
        value={form.database}
        onChange={update("database")}
        required
        style={inputStyle}
      />
      <input
        placeholder="Username"
        value={form.username}
        onChange={update("username")}
        required
        style={inputStyle}
      />
      <input
        placeholder="Password"
        type="password"
        value={form.password}
        onChange={update("password")}
        required
        style={inputStyle}
      />
      <button type="submit" disabled={status === "connecting"} style={buttonStyle}>
        {status === "connecting" ? "Connecting..." : "Connect"}
      </button>

      {status === "error" && (
        <p style={{ color: "#feb2b2", fontSize: 12, margin: 0 }}>{error}</p>
      )}

      {status === "done" && (
        <div style={{ fontSize: 12, color: "#a0aec0", marginTop: 4 }}>
          <p style={{ margin: "4px 0" }}>{tables.length} table(s) detected:</p>
          <ul style={{ margin: 0, paddingLeft: 16 }}>
            {tables.map((t) => (
              <li key={t.table_name}>{t.table_name}</li>
            ))}
          </ul>
        </div>
      )}
    </form>
  );
}

const inputStyle = {
  padding: "6px 8px",
  borderRadius: 4,
  border: "1px solid #2d3748",
  background: "#1a202c",
  color: "#e2e8f0",
  fontSize: 13,
};

const buttonStyle = {
  padding: "6px 8px",
  borderRadius: 4,
  border: "none",
  background: "#4c6ef5",
  color: "#fff",
  fontSize: 13,
  cursor: "pointer",
};

import { useState } from "react";

import apiClient from "../api/client.js";

export default function QueryInput({ sessionId, onResult }) {
  const [question, setQuestion] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);

  const submit = async (e) => {
    e.preventDefault();
    if (!question.trim()) return;
    if (!sessionId) {
      setError("Upload a file or connect a database first.");
      return;
    }
    setLoading(true);
    setError(null);
    try {
      const res = await apiClient.post("/query", { session_id: sessionId, question });
      onResult?.(res.data);
    } catch (err) {
      setError(err.response?.data?.detail || err.message);
    } finally {
      setLoading(false);
    }
  };

  return (
    <form onSubmit={submit} style={{ display: "flex", gap: 8 }}>
      <input
        value={question}
        onChange={(e) => setQuestion(e.target.value)}
        placeholder="Ask a question about your data..."
        style={{
          flex: 1,
          padding: "10px 12px",
          borderRadius: 6,
          border: "1px solid #cbd5e0",
          fontSize: 14,
        }}
      />
      <button
        type="submit"
        disabled={loading}
        style={{
          padding: "10px 18px",
          borderRadius: 6,
          border: "none",
          background: "#4c6ef5",
          color: "#fff",
          fontSize: 14,
          cursor: "pointer",
        }}
      >
        {loading ? "Thinking..." : "Ask"}
      </button>
      {error && <p style={{ color: "#c53030", fontSize: 13, alignSelf: "center" }}>{error}</p>}
    </form>
  );
}

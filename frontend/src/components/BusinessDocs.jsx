import { useRef, useState } from "react";

import apiClient from "../api/client.js";

export default function BusinessDocs() {
  const [docs, setDocs] = useState([]);
  const [status, setStatus] = useState("idle"); // idle | uploading | error
  const [error, setError] = useState(null);
  const inputRef = useRef(null);

  const handleFiles = async (fileList) => {
    const files = Array.from(fileList || []);
    if (files.length === 0) return;

    setStatus("uploading");
    setError(null);
    const formData = new FormData();
    files.forEach((f) => formData.append("files", f));

    try {
      const res = await apiClient.post("/upload/docs", formData, {
        headers: { "Content-Type": "multipart/form-data" },
      });
      setDocs((prev) => [
        ...prev,
        ...files.map((f) => ({ name: f.name, chunks: res.data.chunk_count })),
      ]);
      setStatus("idle");
    } catch (err) {
      setError(err.response?.data?.detail || err.message);
      setStatus("error");
    }
  };

  return (
    <div>
      <h2 style={{ marginTop: 32 }}>Business Documents</h2>
      <p style={{ fontSize: 13, color: "#a0aec0" }}>
        Upload .txt/.md/.pdf files to ground answers in business context.
      </p>
      <input
        ref={inputRef}
        type="file"
        accept=".txt,.md,.pdf"
        multiple
        style={{ display: "none" }}
        onChange={(e) => handleFiles(e.target.files)}
      />
      <button
        onClick={() => inputRef.current?.click()}
        disabled={status === "uploading"}
        style={{
          width: "100%",
          padding: "6px 8px",
          borderRadius: 4,
          border: "1px solid #2d3748",
          background: "#1a202c",
          color: "#e2e8f0",
          fontSize: 13,
          cursor: "pointer",
        }}
      >
        {status === "uploading" ? "Uploading..." : "Upload documents"}
      </button>

      {error && <p style={{ color: "#feb2b2", fontSize: 12, marginTop: 6 }}>{error}</p>}

      {docs.length > 0 && (
        <ul style={{ margin: "8px 0 0", paddingLeft: 16, fontSize: 12, color: "#a0aec0" }}>
          {docs.map((d, i) => (
            <li key={i}>
              {d.name} ({d.chunks} chunks)
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

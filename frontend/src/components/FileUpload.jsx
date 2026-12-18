import { useCallback, useRef, useState } from "react";

import { uploadFile } from "../api/client.js";

export default function FileUpload({ sessionId, onUploaded }) {
  const [status, setStatus] = useState("idle"); // idle | uploading | done | error
  const [error, setError] = useState(null);
  const [result, setResult] = useState(null);
  const [isDragging, setIsDragging] = useState(false);
  const inputRef = useRef(null);

  const handleFile = useCallback(
    async (file) => {
      if (!file) return;
      setStatus("uploading");
      setError(null);
      try {
        const res = await uploadFile(file, sessionId);
        setResult(res.data);
        setStatus("done");
        onUploaded?.(res.data);
      } catch (err) {
        setError(err.response?.data?.detail || err.message);
        setStatus("error");
      }
    },
    [sessionId, onUploaded]
  );

  const onDrop = (e) => {
    e.preventDefault();
    setIsDragging(false);
    handleFile(e.dataTransfer.files?.[0]);
  };

  return (
    <div>
      <div
        onDragOver={(e) => {
          e.preventDefault();
          setIsDragging(true);
        }}
        onDragLeave={() => setIsDragging(false)}
        onDrop={onDrop}
        onClick={() => inputRef.current?.click()}
        style={{
          border: `2px dashed ${isDragging ? "#4c6ef5" : "#cbd5e0"}`,
          borderRadius: 8,
          padding: 24,
          textAlign: "center",
          cursor: "pointer",
          background: isDragging ? "#edf2ff" : "#fff",
          transition: "all 0.15s ease",
        }}
      >
        <input
          ref={inputRef}
          type="file"
          accept=".csv,.xlsx,.xls"
          style={{ display: "none" }}
          onChange={(e) => handleFile(e.target.files?.[0])}
        />
        <p style={{ margin: 0, color: "#4a5568" }}>
          {status === "uploading"
            ? "Uploading..."
            : "Drag & drop a CSV/Excel file here, or click to browse"}
        </p>
      </div>

      {status === "error" && (
        <p style={{ color: "#c53030", marginTop: 8, fontSize: 13 }}>{error}</p>
      )}

      {status === "done" && result && (
        <div style={{ marginTop: 16, background: "#fff", borderRadius: 8, padding: 16 }}>
          <p style={{ margin: 0, fontWeight: 600 }}>
            {result.filename} — {result.rows} rows × {result.columns} columns
          </p>
          <div style={{ overflowX: "auto", marginTop: 12 }}>
            <table style={{ borderCollapse: "collapse", fontSize: 13, width: "100%" }}>
              <thead>
                <tr>
                  {result.preview[0] &&
                    Object.keys(result.preview[0]).map((col) => (
                      <th
                        key={col}
                        style={{
                          textAlign: "left",
                          borderBottom: "1px solid #e2e8f0",
                          padding: "6px 10px",
                          color: "#4a5568",
                        }}
                      >
                        {col}
                      </th>
                    ))}
                </tr>
              </thead>
              <tbody>
                {result.preview.map((row, i) => (
                  <tr key={i}>
                    {Object.values(row).map((val, j) => (
                      <td
                        key={j}
                        style={{ padding: "6px 10px", borderBottom: "1px solid #f1f3f5" }}
                      >
                        {String(val)}
                      </td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  );
}

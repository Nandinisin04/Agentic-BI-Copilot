import { useState } from "react";

import ChartDisplay from "./ChartDisplay.jsx";
import WorkflowTrace from "./WorkflowTrace.jsx";

const PAGE_SIZE = 50;

export default function ResultPanel({ result }) {
  const [page, setPage] = useState(0);
  const [showRaw, setShowRaw] = useState(true);

  if (!result) {
    return <div className="placeholder-box">Ask a question to see results here.</div>;
  }

  const rows = result.results || [];
  const columns = rows.length > 0 ? Object.keys(rows[0]) : [];
  const totalPages = Math.max(1, Math.ceil(rows.length / PAGE_SIZE));
  const pageRows = rows.slice(page * PAGE_SIZE, (page + 1) * PAGE_SIZE);

  return (
    <div style={{ background: "#fff", borderRadius: 8, padding: 20, marginTop: 16 }}>
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
        <span
          style={{
            fontSize: 12,
            padding: "3px 10px",
            borderRadius: 999,
            background: result.success ? "#c6f6d5" : "#fed7d7",
            color: result.success ? "#22543d" : "#822727",
          }}
        >
          {result.success ? "Success" : "Failed"} — generated on attempt {result.attempts}
        </span>
        <span style={{ fontSize: 12, color: "#718096" }}>{result.row_count} rows</span>
      </div>

      <WorkflowTrace trace={result.node_trace} />

      {result.business_docs_used > 0 && (
        <p style={{ fontSize: 12, color: "#4c6ef5", marginTop: 8 }}>
          Used {result.business_docs_used} business document{result.business_docs_used === 1 ? "" : "s"}
        </p>
      )}

      {result.insight && (
        <div
          style={{
            marginTop: 16,
            padding: 14,
            borderRadius: 8,
            background: "#ebf4ff",
            borderLeft: "4px solid #4c6ef5",
            fontSize: 14,
            color: "#2c3e6b",
          }}
        >
          {result.insight}
        </div>
      )}

      {result.validation_report?.checks?.length > 0 && (
        <div
          style={{
            marginTop: 12,
            padding: 12,
            borderRadius: 8,
            background: result.validation_passed ? "#f0fff4" : "#fff5f5",
            fontSize: 13,
          }}
        >
          <p style={{ margin: "0 0 6px", fontWeight: 600, color: "#4a5568" }}>
            Validation Report
          </p>
          {result.validation_report.checks.map((check, i) => (
            <div key={i} style={{ display: "flex", gap: 6, color: check.passed ? "#22543d" : "#822727" }}>
              <span>{check.passed ? "✓" : "✗"}</span>
              <span>
                {check.claim} → actual: {check.actual === null ? "not found" : String(check.actual)}
              </span>
            </div>
          ))}
        </div>
      )}

      {result.analysis?.operations_run?.length > 0 && (
        <p style={{ fontSize: 12, color: "#a0aec0", marginTop: 10 }}>
          Analysis run: {result.analysis.operations_run.join(", ")}
        </p>
      )}

      <ChartDisplay chartJson={result.chart_json} />

      {result.corrections?.length > 0 && (
        <div
          style={{
            marginTop: 12,
            fontSize: 12,
            color: "#975a16",
            background: "#fffbeb",
            padding: 10,
            borderRadius: 6,
          }}
        >
          <strong>Corrected during generation:</strong>
          <ul style={{ margin: "6px 0 0", paddingLeft: 18 }}>
            {result.corrections.map((c, i) => (
              <li key={i}>
                Attempt {c.attempt}: {c.errors.join("; ")}
              </li>
            ))}
          </ul>
        </div>
      )}

      {!result.success && result.errors?.length > 0 && (
        <p style={{ color: "#c53030", fontSize: 13, marginTop: 12 }}>
          {result.errors.join("; ")}
        </p>
      )}

      <div style={{ marginTop: 16 }}>
        <p style={{ fontSize: 12, color: "#718096", marginBottom: 4 }}>SQL used:</p>
        <pre
          style={{
            background: "#1a202c",
            color: "#e2e8f0",
            padding: 12,
            borderRadius: 6,
            fontSize: 13,
            overflowX: "auto",
            margin: 0,
          }}
        >
          {result.sql}
        </pre>
      </div>

      {rows.length > 0 && (
        <div style={{ marginTop: 16 }}>
          <button
            onClick={() => setShowRaw((v) => !v)}
            style={{
              background: "none",
              border: "none",
              color: "#4c6ef5",
              cursor: "pointer",
              fontSize: 13,
              padding: 0,
              marginBottom: 8,
            }}
          >
            {showRaw ? "Hide" : "Show"} data table
          </button>
          {showRaw && (
            <>
              <div style={{ overflowX: "auto" }}>
                <table style={{ borderCollapse: "collapse", fontSize: 13, width: "100%" }}>
                  <thead>
                    <tr>
                      {columns.map((col) => (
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
                    {pageRows.map((row, i) => (
                      <tr key={i}>
                        {columns.map((col) => (
                          <td
                            key={col}
                            style={{ padding: "6px 10px", borderBottom: "1px solid #f1f3f5" }}
                          >
                            {String(row[col])}
                          </td>
                        ))}
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
              {totalPages > 1 && (
                <div style={{ display: "flex", gap: 8, marginTop: 8, alignItems: "center" }}>
                  <button
                    disabled={page === 0}
                    onClick={() => setPage((p) => p - 1)}
                    style={pagerButtonStyle}
                  >
                    Prev
                  </button>
                  <span style={{ fontSize: 12, color: "#718096" }}>
                    Page {page + 1} of {totalPages}
                  </span>
                  <button
                    disabled={page >= totalPages - 1}
                    onClick={() => setPage((p) => p + 1)}
                    style={pagerButtonStyle}
                  >
                    Next
                  </button>
                </div>
              )}
            </>
          )}
        </div>
      )}
    </div>
  );
}

const pagerButtonStyle = {
  padding: "4px 10px",
  borderRadius: 4,
  border: "1px solid #cbd5e0",
  background: "#fff",
  cursor: "pointer",
  fontSize: 12,
};

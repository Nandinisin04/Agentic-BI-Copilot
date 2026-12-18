import { useEffect, useState } from "react";
import Plot from "react-plotly.js";

import apiClient from "../api/client.js";

export default function Benchmark() {
  const [report, setReport] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);
  const [loadedOnce, setLoadedOnce] = useState(false);

  const fetchResults = async () => {
    try {
      const res = await apiClient.get("/benchmark/results");
      setReport(res.data);
      setError(null);
    } catch (err) {
      if (err.response?.status !== 404) {
        setError(err.response?.data?.detail || err.message);
      }
    } finally {
      setLoadedOnce(true);
    }
  };

  useEffect(() => {
    fetchResults();
  }, []);

  const runBenchmark = async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await apiClient.get("/benchmark/run", { timeout: 0 });
      setReport(res.data);
    } catch (err) {
      setError(err.response?.data?.detail || err.message);
    } finally {
      setLoading(false);
    }
  };

  const categories = report ? Object.keys(report.accuracy_by_category) : [];
  const accuracies = report ? Object.values(report.accuracy_by_category) : [];
  const failedQuestions = report ? report.questions.filter((q) => !q.correct) : [];

  return (
    <div>
      <h1>Benchmark Results</h1>
      <p>
        Runs all 50 benchmark questions through the full pipeline and scores SQL validity plus
        numeric correctness against known ground-truth values.
      </p>

      <button
        onClick={runBenchmark}
        disabled={loading}
        style={{
          padding: "10px 18px",
          borderRadius: 6,
          border: "none",
          background: "#4c6ef5",
          color: "#fff",
          fontSize: 14,
          cursor: "pointer",
          marginBottom: 20,
        }}
      >
        {loading ? "Running (this can take a few minutes)..." : "Run Benchmark"}
      </button>

      {error && <p style={{ color: "#c53030" }}>{error}</p>}

      {!report && loadedOnce && !error && (
        <p style={{ color: "#718096" }}>No benchmark results yet. Click "Run Benchmark" above.</p>
      )}

      {report && (
        <>
          <div style={{ display: "flex", gap: 24, alignItems: "center", marginBottom: 24 }}>
            <div>
              <div style={{ fontSize: 48, fontWeight: 700, color: "#2d3748" }}>
                {report.overall_accuracy}%
              </div>
              <div style={{ fontSize: 13, color: "#718096" }}>
                Overall accuracy ({report.correct_count}/{report.total_questions} correct)
              </div>
            </div>
          </div>

          <div style={{ background: "#fff", borderRadius: 8, padding: 16, marginBottom: 24 }}>
            <Plot
              data={[
                {
                  x: categories,
                  y: accuracies,
                  type: "bar",
                  marker: { color: "#4c6ef5" },
                },
              ]}
              layout={{
                title: { text: "Accuracy by Category" },
                yaxis: { range: [0, 100], title: { text: "%" } },
                autosize: true,
                margin: { t: 40, l: 50, r: 20, b: 60 },
              }}
              style={{ width: "100%", height: "350px" }}
              useResizeHandler
              config={{ displaylogo: false }}
            />
          </div>

          {failedQuestions.length > 0 && (
            <div style={{ background: "#fff", borderRadius: 8, padding: 16 }}>
              <h3 style={{ marginTop: 0 }}>Failed Questions ({failedQuestions.length})</h3>
              {failedQuestions.map((q, i) => (
                <div
                  key={i}
                  style={{ borderBottom: "1px solid #f1f3f5", padding: "10px 0", fontSize: 13 }}
                >
                  <p style={{ margin: 0, fontWeight: 600 }}>{q.question}</p>
                  <p style={{ margin: "2px 0", color: "#718096" }}>
                    Category: {q.category} | SQL valid: {String(q.sql_valid)}
                  </p>
                  {q.key_value_checks.length > 0 && (
                    <ul style={{ margin: "4px 0", paddingLeft: 18 }}>
                      {q.key_value_checks
                        .filter((c) => !c.passed)
                        .map((c, j) => (
                          <li key={j} style={{ color: "#c53030" }}>
                            {c.key}: expected {String(c.expected)}, got {String(c.actual)}
                          </li>
                        ))}
                    </ul>
                  )}
                  {q.errors.length > 0 && (
                    <p style={{ margin: "4px 0", color: "#c53030" }}>{q.errors.join("; ")}</p>
                  )}
                </div>
              ))}
            </div>
          )}
        </>
      )}
    </div>
  );
}

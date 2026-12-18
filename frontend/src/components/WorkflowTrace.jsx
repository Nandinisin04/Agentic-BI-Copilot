const NODE_LABELS = {
  rag_retrieval: "RAG",
  schema_understanding: "Schema",
  sql_generation: "SQL Gen",
  sql_validation: "SQL Validate",
  sql_execution: "SQL Exec",
  analysis: "Analysis",
  visualization: "Chart",
  insight: "Insight",
  validation: "Validate",
};

const STATUS_COLOR = {
  ok: { bg: "#c6f6d5", fg: "#22543d" },
  retry: { bg: "#feebc8", fg: "#7b341e" },
  failed: { bg: "#fed7d7", fg: "#822727" },
  skipped: { bg: "#e2e8f0", fg: "#4a5568" },
};

export default function WorkflowTrace({ trace }) {
  if (!trace || trace.length === 0) return null;

  return (
    <div style={{ display: "flex", flexWrap: "wrap", gap: 6, marginTop: 12 }}>
      {trace.map((step, i) => {
        const color = STATUS_COLOR[step.status] || STATUS_COLOR.skipped;
        return (
          <span
            key={i}
            title={`${step.node}: ${step.status}`}
            style={{
              fontSize: 11,
              padding: "3px 8px",
              borderRadius: 999,
              background: color.bg,
              color: color.fg,
            }}
          >
            {NODE_LABELS[step.node] || step.node}
          </span>
        );
      })}
    </div>
  );
}

import Plot from "react-plotly.js";

export default function ChartDisplay({ chartJson }) {
  if (!chartJson) return null;

  let figure;
  try {
    figure = typeof chartJson === "string" ? JSON.parse(chartJson) : chartJson;
  } catch {
    return null;
  }

  const downloadChart = () => {
    const blob = new Blob([JSON.stringify(figure, null, 2)], { type: "application/json" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = "chart.json";
    a.click();
    URL.revokeObjectURL(url);
  };

  return (
    <div style={{ marginTop: 16 }}>
      <div style={{ display: "flex", justifyContent: "flex-end", marginBottom: 4 }}>
        <button
          onClick={downloadChart}
          style={{
            background: "none",
            border: "1px solid #cbd5e0",
            borderRadius: 4,
            padding: "4px 10px",
            fontSize: 12,
            cursor: "pointer",
            color: "#4a5568",
          }}
        >
          Download chart
        </button>
      </div>
      <Plot
        data={figure.data}
        layout={{ ...figure.layout, autosize: true, margin: { t: 40, l: 50, r: 20, b: 50 } }}
        style={{ width: "100%", height: "400px" }}
        useResizeHandler
        config={{ displaylogo: false }}
      />
    </div>
  );
}

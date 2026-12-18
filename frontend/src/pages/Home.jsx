import { useState } from "react";

import FileUpload from "../components/FileUpload.jsx";
import QueryInput from "../components/QueryInput.jsx";
import ResultPanel from "../components/ResultPanel.jsx";

export default function Home({ sessionId, onSessionUpdate }) {
  const [result, setResult] = useState(null);

  return (
    <div>
      <h1>Agentic BI Copilot</h1>
      <p>Ask a question about your data in plain English.</p>
      <FileUpload sessionId={sessionId} onUploaded={onSessionUpdate} />
      <div style={{ marginTop: 24 }}>
        <QueryInput sessionId={sessionId} onResult={setResult} />
      </div>
      <ResultPanel result={result} />
    </div>
  );
}

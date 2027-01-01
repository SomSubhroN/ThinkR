import { useState } from "react";
import { api } from "../api.js";
import { Error, useAction } from "../ui.jsx";

export default function Explanation({ oppId, userId }) {
  const [result, setResult] = useState(null);
  const { busy, error, run } = useAction();
  return (
    <>
      <button className="ghost" disabled={busy} onClick={() => run(async () =>
        setResult(await api(`/opportunities/${oppId}/explain${userId ? `?user_id=${userId}` : ""}`)))}>
        {busy ? "Thinking…" : "Explain match"}
      </button>
      <Error text={error} />
      {result && (
        <div className="explain">
          <p>{result.summary}</p>
          {result.learning_plan.length > 0 && <ul>{result.learning_plan.map((s, i) => <li key={i}>{s}</li>)}</ul>}
          <small className="muted">Source: {result.source}</small>
        </div>
      )}
    </>
  );
}

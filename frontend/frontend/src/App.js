import { useEffect, useState } from "react";
import "./App.css";

const API_URL = "http://localhost:8000";
const RISKS = ["low", "medium", "high"];

const EXAMPLES = [
  { topic: "Traffic", context: "The main road is jammed every evening and signals are not working." },
  { topic: "Water supply", context: "We get no drinking water for three days and pipes are leaking." },
  { topic: "Electricity", context: "Power cuts happen every night and the grid keeps failing." },
];

export default function App() {
  const [topic, setTopic] = useState("");
  const [context, setContext] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [result, setResult] = useState(null);
  const [history, setHistory] = useState([]);

  // load saved analyses from the database when the page opens
  useEffect(() => {
    async function loadHistory() {
      try {
        const res = await fetch(`${API_URL}/history`);
        if (!res.ok) throw new Error(`Server returned ${res.status}`);
        setHistory(await res.json());
      } catch (err) {
        setError(`Could not load saved analyses (${err.message}). Check that the backend is running.`);
      }
    }
    loadHistory();
  }, []);

  async function handleSubmit(e) {
    e.preventDefault();
    if (!topic.trim()) {
      setError("Enter a topic to get advice.");
      return;
    }
    setLoading(true);
    setError("");
    try {
      const res = await fetch(`${API_URL}/advise`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ topic: topic.trim(), context: context.trim() || null }),
      });
      if (!res.ok) throw new Error(`Server returned ${res.status}`);
      const data = await res.json();
      setResult(data);
      setHistory((h) => [data, ...h]);
    } catch (err) {
      setError(
        `Could not reach the advisor (${err.message}). Check that the backend is running on ${API_URL}.`
      );
    } finally {
      setLoading(false);
    }
  }

  async function deleteOne(id) {
    try {
      const res = await fetch(`${API_URL}/history/${id}`, { method: "DELETE" });
      if (!res.ok) throw new Error(`Server returned ${res.status}`);
      setHistory((h) => h.filter((x) => x.id !== id));
      setResult((r) => (r && r.id === id ? null : r));
    } catch (err) {
      setError(`Could not delete that analysis (${err.message}).`);
    }
  }

  async function clearAll() {
    if (!window.confirm("Delete all saved analyses? This cannot be undone.")) return;
    try {
      const res = await fetch(`${API_URL}/history`, { method: "DELETE" });
      if (!res.ok) throw new Error(`Server returned ${res.status}`);
      setHistory([]);
      setResult(null);
    } catch (err) {
      setError(`Could not clear the history (${err.message}).`);
    }
  }

  function fillExample(ex) {
    setTopic(ex.topic);
    setContext(ex.context);
    setError("");
  }

  return (
    <div className="page">
      <header className="masthead">
        <h1>Policy Advisor</h1>
        <p>Paste public feedback on a civic issue and get suggested actions with a risk level.</p>
      </header>

      <main className="layout">
        <section className="panel">
          <h2>Describe the issue</h2>
          <form onSubmit={handleSubmit}>
            <label htmlFor="topic">Topic</label>
            <input
              id="topic"
              value={topic}
              onChange={(e) => setTopic(e.target.value)}
              placeholder="e.g. Traffic, water supply, garbage"
            />

            <label htmlFor="context">Citizen feedback (optional)</label>
            <textarea
              id="context"
              rows={6}
              value={context}
              onChange={(e) => setContext(e.target.value)}
              placeholder="Paste what people are saying about this issue"
            />

            <button type="submit" disabled={loading}>
              {loading ? "Analysing…" : "Get advice"}
            </button>
          </form>

          <div className="examples">
            <span>Try an example:</span>
            {EXAMPLES.map((ex) => (
              <button key={ex.topic} type="button" className="chip" onClick={() => fillExample(ex)}>
                {ex.topic}
              </button>
            ))}
          </div>

          {error && <p className="error" role="alert">{error}</p>}
        </section>

        <section className="panel" aria-live="polite">
          <h2>Advice</h2>
          {!result ? (
            <p className="empty">Fill in a topic and select Get advice. Your result will show here.</p>
          ) : (
            <Result result={result} />
          )}
        </section>
      </main>

      {history.length > 0 && (
        <section className="history">
          <div className="history-head">
            <h2>Saved analyses ({history.length})</h2>
            <button type="button" className="clear" onClick={clearAll}>Delete all</button>
          </div>
          <ul>
            {history.map((h) => (
              <li key={h.id}>
                <button type="button" className="view" onClick={() => setResult(h)}>
                  <span className="h-topic">{h.topic}</span>
                  <span className={`tag ${h.risk_level}`}>{h.risk_level} risk</span>
                  <span className="h-time">{new Date(h.created_at).toLocaleString()}</span>
                </button>
                <button
                  type="button"
                  className="del"
                  onClick={() => deleteOne(h.id)}
                  aria-label={`Delete analysis of ${h.topic}`}
                >
                  Delete
                </button>
              </li>
            ))}
          </ul>
        </section>
      )}
    </div>
  );
}

function Result({ result }) {
  const active = RISKS.indexOf(result.risk_level);
  return (
    <div className="result">
      <p className="summary">{result.summary}</p>

      <div className="meter" role="img" aria-label={`Risk level: ${result.risk_level}`}>
        {RISKS.map((r, i) => (
          <div key={r} className={`seg ${i <= active ? `on ${result.risk_level}` : ""}`}>
            {r}
          </div>
        ))}
      </div>

      <h3>Suggested actions</h3>
      <ul className="actions">
        {result.actions.map((a) => (
          <li key={a}>{a}</li>
        ))}
      </ul>

      <h3>Recommendation</h3>
      <p>{result.recommendation}</p>

      <p className="sent">
        Public sentiment: <strong>{result.sentiment.label.toLowerCase()}</strong> (
        {Math.round(result.sentiment.score * 100)}% confidence)
      </p>
    </div>
  );
}

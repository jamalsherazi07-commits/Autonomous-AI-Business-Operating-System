import { useEffect, useState } from "react";
import { AGENT_COLORS, ago, api, post, useApi } from "../api";

type Mem = { id: number; agent: string; kind: string; content: string; importance: number; created_at: string };

export default function Memory({ initialQuery = "" }: { initialQuery?: string }) {
  const [q, setQ] = useState(initialQuery);
  useEffect(() => {
    setQ(initialQuery);
  }, [initialQuery]);
  const { data, reload } = useApi<Mem[]>(`/memory${q.trim() ? `?q=${encodeURIComponent(q)}` : ""}`);
  const [content, setContent] = useState("");
  const [agent, setAgent] = useState("shared");

  const add = async (e: React.FormEvent) => {
    e.preventDefault();
    await post("/memory", { content, agent, kind: "note", importance: 3 });
    setContent(""); reload();
  };

  return (
    <>
      <h1>Long-term memory</h1>
      <p className="muted">Facts, task episodes and your approval decisions. Agents recall these before acting and cite them as precedent in approval requests.</p>
      <div className="card commandbar">
        <input value={q} onChange={(e) => setQ(e.target.value)} placeholder="Search memory (relevance-ranked)…" />
        {q && <button className="ghost" onClick={() => setQ("")}>Clear</button>}
      </div>
      <form className="card commandbar" onSubmit={add}>
        <input value={content} onChange={(e) => setContent(e.target.value)} placeholder="Teach the team something, e.g. “Globex pays on net-45 terms”" />
        <select value={agent} onChange={(e) => setAgent(e.target.value)}>
          {["shared", "finance", "sales", "hr", "operations"].map((a) => <option key={a}>{a}</option>)}
        </select>
        <button className="primary" disabled={content.trim().length < 3}>Remember</button>
      </form>
      <div className="card">
        {data?.map((m) => (
          <div key={m.id} className="row">
            <span className="chip" style={{ borderColor: AGENT_COLORS[m.agent] ?? "#64748b", color: AGENT_COLORS[m.agent] ?? "#94a3b8" }}>{m.agent}</span>
            <span className="chip">{m.kind}</span>
            <span className="grow">{m.content}</span>
            <span className="muted small">{ago(m.created_at)}</span>
            <button className="ghost" title="Forget" onClick={async () => { await api(`/memory/${m.id}`, { method: "DELETE" }); reload(); }}>✕</button>
          </div>
        ))}
        {data?.length === 0 && <span className="muted">Nothing found.</span>}
      </div>
    </>
  );
}

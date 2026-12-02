import { useState } from "react";
import { AGENT_COLORS, ago, post, useApi } from "../api";

type Approval = {
  id: number; task_id: number | null; agent: string; action_type: string; summary: string; reason: string;
  risk: string; status: string; decided_by: string | null; note: string; result: string; created_at: string; params: Record<string, unknown>;
};

export default function Approvals() {
  const { data, reload } = useApi<Approval[]>("/approvals");
  const [notes, setNotes] = useState<Record<number, string>>({});
  const [name, setName] = useState("Alex R.");
  const [err, setErr] = useState("");

  const decide = async (id: number, approve: boolean) => {
    try {
      await post(`/approvals/${id}/decision`, { approve, decided_by: name || "human", note: notes[id] ?? "" });
      setErr(""); reload();
    } catch (x: any) { setErr(x.message); }
  };
  const pending = data?.filter((a) => a.status === "pending") ?? [];
  const done = data?.filter((a) => a.status !== "pending") ?? [];

  return (
    <>
      <h1>Human approvals</h1>
      <p className="muted">Sensitive actions proposed by agents wait here. Nothing runs until you approve.</p>
      <div className="row-inline">
        <label className="muted">Reviewing as</label>
        <input value={name} onChange={(e) => setName(e.target.value)} style={{ maxWidth: 200 }} />
        {err && <span className="error">{err}</span>}
      </div>
      <h2>Pending ({pending.length})</h2>
      {pending.length === 0 && <div className="card muted">Nothing needs your attention. ✨</div>}
      {pending.map((a) => (
        <div key={a.id} className="card approval" style={{ ["--c" as any]: AGENT_COLORS[a.agent] }}>
          <div className="agent-head">
            <b>#{a.id} · {a.summary}</b>
            <span className={`risk ${a.risk}`}>{a.risk} risk</span>
          </div>
          <p className="muted">{a.agent} agent · {a.action_type} · {ago(a.created_at)}{a.task_id && ` · task #${a.task_id}`}</p>
          <p>🛡 {a.reason}</p>
          <pre className="params">{JSON.stringify(a.params, null, 2)}</pre>
          <div className="row-inline">
            <input placeholder="Optional note (stored in agent memory)" value={notes[a.id] ?? ""} onChange={(e) => setNotes({ ...notes, [a.id]: e.target.value })} />
            <button className="primary" onClick={() => decide(a.id, true)}>Approve & execute</button>
            <button className="danger" onClick={() => decide(a.id, false)}>Reject</button>
          </div>
        </div>
      ))}
      <h2>History</h2>
      <div className="card">
        {done.map((a) => (
          <div key={a.id} className="row">
            <span className={`status ${a.status}`}>{a.status}</span>
            <span className="grow ellipsis">#{a.id} {a.summary}</span>
            <span className="muted small">{a.decided_by} · {a.result}</span>
          </div>
        ))}
        {done.length === 0 && <span className="muted">No decisions yet.</span>}
      </div>
    </>
  );
}

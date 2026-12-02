import { useState } from "react";
import { AGENT_COLORS, ago, useApi } from "../api";

type Step = {
  id: number; task_id: number; seq: number; kind: string;
  agent: string; to_agent: string | null; content: string; created_at: string;
};

const ICON: Record<string, string> = {
  plan: "🧭", delegate: "➡️", reply: "↩️", tool: "🛠", memory: "🧠", approval: "🛡", result: "✅", system: "⚙️",
};

export default function Logs({ openTask }: { openTask: (id: number) => void }) {
  const [agent, setAgent] = useState("");
  const [kind, setKind] = useState("");
  const qs = new URLSearchParams();
  if (agent) qs.set("agent", agent);
  if (kind) qs.set("kind", kind);
  const { data } = useApi<Step[]>(`/logs${qs.toString() ? `?${qs}` : ""}`);

  return (
    <>
      <h1>Inter-Agent Activity Logs</h1>
      <p className="muted">Complete audit stream of LangGraph routing, agent-to-agent delegations, tool executions, memory recalls, and approval gates.</p>
      <div className="card commandbar">
        <select value={agent} onChange={(e) => setAgent(e.target.value)}>
          <option value="">All agents</option>
          {["orchestrator", "finance", "sales", "hr", "operations"].map((a) => <option key={a}>{a}</option>)}
        </select>
        <select value={kind} onChange={(e) => setKind(e.target.value)}>
          <option value="">All event kinds</option>
          {["plan", "delegate", "reply", "tool", "memory", "approval", "result", "system"].map((k) => <option key={k}>{k}</option>)}
        </select>
        <span className="muted small" style={{ marginLeft: "auto" }}>{data?.length ?? 0} entries</span>
      </div>
      <div className="card">
        {data?.map((s) => (
          <div key={s.id} className="row log-row" onClick={() => openTask(s.task_id)} style={{ cursor: "pointer" }}>
            <span>{ICON[s.kind] ?? "•"}</span>
            <span className="chip">Task #{s.task_id}</span>
            <span className="small" style={{ minWidth: 150 }}>
              <b style={{ color: AGENT_COLORS[s.agent] }}>{s.agent}</b>
              {s.to_agent && <> → <b style={{ color: AGENT_COLORS[s.to_agent] }}>{s.to_agent}</b></>}
            </span>
            <span className="chip">{s.kind}</span>
            <span className="grow ellipsis small">{s.content}</span>
            <span className="muted small">{ago(s.created_at)}</span>
          </div>
        ))}
        {data?.length === 0 && <span className="muted">No activity logged yet.</span>}
      </div>
    </>
  );
}

import { useEffect, useState } from "react";
import Markdown from "react-markdown";
import { AGENT_COLORS, ago, post, useApi } from "../api";

type Task = { id: number; goal: string; status: string; agents: string[]; created_at: string; source: string };
type Step = { id: number; seq: number; kind: string; agent: string; to_agent: string | null; content: string; created_at: string };
type Detail = Task & { summary: string; steps: Step[]; approvals: { id: number; status: string; summary: string }[] };

const ICON: Record<string, string> = {
  plan: "🧭", delegate: "➡️", reply: "↩️", tool: "🛠", memory: "🧠", approval: "🛡", result: "✅", system: "⚙️",
};

export default function Tasks({ initialTaskId }: { initialTaskId?: number | null }) {
  const { data: tasks, reload } = useApi<Task[]>("/tasks?limit=50");
  const [sel, setSel] = useState<number | null>(initialTaskId ?? null);
  const [goal, setGoal] = useState("");
  const [agent, setAgent] = useState("");
  const [err, setErr] = useState("");

  useEffect(() => {
    if (initialTaskId) setSel(initialTaskId);
  }, [initialTaskId]);

  const current = sel ?? tasks?.[0]?.id ?? null;
  const { data: detail } = useApi<Detail>(current ? `/tasks/${current}` : null);

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      const t = await post<Task>("/tasks", { goal, agent: agent || undefined });
      setGoal(""); setErr(""); setSel(t.id); reload();
    } catch (x: any) { setErr(x.message); }
  };

  return (
    <>
      <h1>Tasks & LangGraph Execution History</h1>
      <form className="card commandbar" onSubmit={submit}>
        <input value={goal} onChange={(e) => setGoal(e.target.value)} placeholder="New goal for your AI team…" />
        <select value={agent} onChange={(e) => setAgent(e.target.value)}>
          <option value="">Auto-route</option>
          {["finance", "sales", "hr", "operations"].map((a) => <option key={a}>{a}</option>)}
        </select>
        <button className="primary" disabled={goal.trim().length < 3}>Run ▸</button>
        {err && <div className="error">{err}</div>}
      </form>
      <div className="split">
        <div className="card list">
          {tasks?.map((t) => (
            <div key={t.id} className={`row ${current === t.id ? "sel" : ""}`} onClick={() => setSel(t.id)}>
              <span className={`status ${t.status}`}>{t.status.replace("_", " ")}</span>
              <span className="grow ellipsis">#{t.id} {t.goal}</span>
              <span className="muted small">{ago(t.created_at)}</span>
            </div>
          ))}
          {tasks?.length === 0 && <p className="muted">No tasks yet — submit a goal above.</p>}
        </div>
        <div className="card detail">
          {detail && detail.id === current ? (
            <>
              <h2>#{detail.id} {detail.goal}</h2>
              <div className="chips">
                <span className={`status ${detail.status}`}>{detail.status.replace("_", " ")}</span>
                <span className="chip">{detail.source}</span>
                {detail.agents?.map((a) => <span key={a} className="chip" style={{ borderColor: AGENT_COLORS[a], color: AGENT_COLORS[a] }}>{a}</span>)}
              </div>
              {detail.summary && <div className="summary"><Markdown>{detail.summary}</Markdown></div>}
              <h3>Agent trace</h3>
              <ol className="trace">
                {detail.steps.map((s) => (
                  <li key={s.id}>
                    <span className="ico">{ICON[s.kind] ?? "•"}</span>
                    <div>
                      <div className="small">
                        <b style={{ color: AGENT_COLORS[s.agent] }}>{s.agent}</b>
                        {s.to_agent && <> → <b style={{ color: AGENT_COLORS[s.to_agent] }}>{s.to_agent}</b></>}
                        <span className="muted"> · {s.kind}</span>
                      </div>
                      <div className="trace-text">{s.content}</div>
                    </div>
                  </li>
                ))}
              </ol>
            </>
          ) : <p className="muted">Select a task to inspect its agent trace.</p>}
        </div>
      </div>
    </>
  );
}

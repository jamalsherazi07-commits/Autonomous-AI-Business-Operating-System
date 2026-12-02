import { useState } from "react";
import { ago, api, post, useApi } from "../api";

type Step = { type: "task" | "report"; goal?: string; agent?: string };
type Wf = { id: number; name: string; description: string; steps: Step[]; interval_minutes: number | null; enabled: boolean; last_run_at: string | null };

export default function Workflows() {
  const { data, reload } = useApi<Wf[]>("/workflows");
  const [name, setName] = useState("");
  const [goals, setGoals] = useState("");
  const [interval, setIntervalMin] = useState("");
  const [withReport, setWithReport] = useState(true);
  const [err, setErr] = useState("");

  const create = async (e: React.FormEvent) => {
    e.preventDefault();
    const steps: Step[] = goals.split("\n").map((g) => g.trim()).filter(Boolean).map((goal) => ({ type: "task", goal }));
    if (withReport) steps.push({ type: "report" });
    try {
      await post("/workflows", { name, steps, interval_minutes: interval ? Number(interval) : null });
      setName(""); setGoals(""); setIntervalMin(""); setErr(""); reload();
    } catch (x: any) { setErr(x.message); }
  };

  return (
    <>
      <h1>Automated workflows</h1>
      <div className="agents">
        {data?.map((w) => (
          <div key={w.id} className="card">
            <div className="agent-head"><b>{w.name}</b><span className={`pill ${w.enabled ? "working" : "idle"}`}>{w.enabled ? "enabled" : "paused"}</span></div>
            <p className="muted">{w.description}</p>
            <ol className="steps">
              {w.steps.map((s, i) => <li key={i}>{s.type === "report" ? "📄 Publish report" : `🤖 ${s.goal}`}</li>)}
            </ol>
            <div className="agent-foot">
              <span>{w.interval_minutes ? `every ${w.interval_minutes} min` : "manual"}</span>
              <span>last run {ago(w.last_run_at)}</span>
            </div>
            <div className="row-inline">
              <button className="primary" onClick={async () => { await post(`/workflows/${w.id}/run`); reload(); }}>Run now</button>
              <button className="ghost" onClick={async () => { await api(`/workflows/${w.id}`, { method: "PATCH", body: JSON.stringify({ enabled: !w.enabled }) }); reload(); }}>
                {w.enabled ? "Pause" : "Enable"}
              </button>
            </div>
          </div>
        ))}
      </div>
      <h2>New workflow</h2>
      <form className="card form" onSubmit={create}>
        <input value={name} onChange={(e) => setName(e.target.value)} placeholder="Name" required />
        <textarea rows={4} value={goals} onChange={(e) => setGoals(e.target.value)} placeholder={"One goal per line, run in order:\nChase overdue invoices\nReorder low stock inventory"} />
        <div className="row-inline">
          <input value={interval} onChange={(e) => setIntervalMin(e.target.value.replace(/\D/g, ""))} placeholder="Repeat every N minutes (blank = manual)" />
          <label className="muted"><input type="checkbox" checked={withReport} onChange={(e) => setWithReport(e.target.checked)} /> publish report at the end</label>
          <button className="primary" disabled={!name || (!goals.trim() && !withReport)}>Create</button>
        </div>
        {err && <div className="error">{err}</div>}
      </form>
    </>
  );
}

import { useState } from "react";
import { AGENT_COLORS, ago, money, post, useApi } from "../api";
import type { Page } from "../App";

type Agent = {
  name: string; title: string; description: string; status: string;
  handled: number; pending_approvals: number; last_active: string | null;
  skills: { name: string; description: string }[];
};
type Budget = { department: string; monthly_limit: number; spent: number };
type InvItem = { sku: string; name: string; qty: number; reorder_level: number };
type Dash = {
  kpis: Record<string, number>;
  budgets: Budget[];
  pipeline_stages?: Record<string, { count: number; value: number }>;
  inventory?: InvItem[];
  task_status: Record<string, number>;
};
type Task = { id: number; goal: string; status: string; agents: string[]; created_at: string };
type Approval = { id: number; agent: string; summary: string; reason: string; risk: string; status: string };
type LogEntry = { id: number; task_id: number; kind: string; agent: string; to_agent: string | null; content: string; created_at: string };

const STATUS_LABEL: Record<string, string> = {
  idle: "Ready", working: "Processing", waiting_approval: "Review Required",
};

const QUICK_GOALS = [
  "Chase overdue invoices with payment reminders",
  "Give Acme Corp a 10% discount",
  "Hire Priya Sharma",
  "Reorder low stock inventory",
  "Pay invoice #6",
  "Process pending leave requests",
  "Give me a business overview",
];

const AGENT_ORDER = ["finance", "sales", "hr", "operations"];

export default function Dashboard({ goto, openTask }: { goto: (p: Page) => void; openTask: (id: number) => void }) {
  const { data: agents } = useApi<Agent[]>("/agents");
  const { data: dash } = useApi<Dash>("/dashboard");
  const { data: tasks } = useApi<Task[]>("/tasks?limit=6");
  const { data: pendingApprovals, reload: reloadApprovals } = useApi<Approval[]>("/approvals?status=pending");
  const { data: delegations } = useApi<LogEntry[]>("/logs?kind=delegate&limit=6");
  const [goal, setGoal] = useState("");
  const [err, setErr] = useState("");
  const [submitting, setSubmitting] = useState(false);

  const runGoal = async (text: string) => {
    if (text.trim().length < 3 || submitting) return;
    setSubmitting(true);
    try {
      const t = await post<Task>("/tasks", { goal: text });
      setGoal("");
      setErr("");
      openTask(t.id);
    } catch (x: any) {
      setErr(x.message);
    } finally {
      setSubmitting(false);
    }
  };

  const submit = (e: React.FormEvent) => {
    e.preventDefault();
    runGoal(goal);
  };

  const quickDecide = async (id: number, approve: boolean) => {
    await post(`/approvals/${id}/decision`, { approve, decided_by: "Alex R.", note: approve ? "Approved from Dashboard" : "Rejected from Dashboard" });
    reloadApprovals();
  };

  const orderedAgents = AGENT_ORDER
    .map((name) => agents?.find((a) => a.name === name))
    .filter((a): a is Agent => Boolean(a));

  const k = dash?.kpis;
  const maxStageVal = Math.max(1, ...Object.values(dash?.pipeline_stages ?? {}).map((s) => s.value));

  return (
    <>
      <div className="page-head">
        <div>
          <h1>Orchestration Control Plane</h1>
          <p className="muted small">Delegate business goals across Finance, Sales, HR, and Operations agents with policy-enforced human approvals.</p>
        </div>
        <button className="ghost" onClick={() => goto("workflows")}>⟳ Run Automated Workflow</button>
      </div>

      <form className="card commandbar" onSubmit={submit}>
        <input
          value={goal}
          onChange={(e) => setGoal(e.target.value)}
          placeholder="Give your AI company a goal… e.g. “Give Acme Corp a 10% discount” or “Reorder low stock inventory”"
        />
        <button className="primary" disabled={goal.trim().length < 3 || submitting}>
          {submitting ? "Dispatching…" : "Delegate ▸"}
        </button>
        {err && <div className="error">{err}</div>}
        <div className="quick-prompts">
          <span className="muted small">Try:</span>
          {QUICK_GOALS.map((g) => (
            <button key={g} type="button" className="prompt-chip" onClick={() => setGoal(g)}>
              {g}
            </button>
          ))}
        </div>
      </form>

      {/* Orchestra visual multi-agent pipeline */}
      <section className="pipeline-stage">
        <div className="pipeline-header">
          <span className="muted small">LIVE AGENT MESH · LANGGRAPH ORCHESTRATOR</span>
          <span className="muted small">
            {delegations?.length ? `Latest handoff: ${delegations[0].agent} → ${delegations[0].to_agent} (${ago(delegations[0].created_at)})` : "Cross-agent delegation active (Sales/HR/Ops ↔ Finance)"}
          </span>
        </div>

        <svg className="flow-wires" viewBox="0 0 1000 54" preserveAspectRatio="none" aria-hidden="true">
          <defs>
            <linearGradient id="neonLine" x1="0%" y1="0%" x2="100%" y2="0%">
              <stop offset="0%" stopColor="#34d399" />
              <stop offset="35%" stopColor="#38bdf8" />
              <stop offset="70%" stopColor="#a78bfa" />
              <stop offset="100%" stopColor="#fb923c" />
            </linearGradient>
          </defs>
          <path d="M 125 50 C 125 12, 375 12, 375 50" className="wire-base" />
          <path d="M 125 50 C 125 12, 375 12, 375 50" className="wire-pulse" stroke="url(#neonLine)" />
          <path d="M 125 50 C 125 6, 625 6, 625 50" className="wire-base" />
          <path d="M 125 50 C 125 6, 625 6, 625 50" className="wire-pulse slow" stroke="url(#neonLine)" />
          <path d="M 375 50 C 375 18, 625 18, 625 50" className="wire-base" />
          <path d="M 625 50 C 625 12, 875 12, 875 50" className="wire-base" />
          <path d="M 625 50 C 625 12, 875 12, 875 50" className="wire-pulse" stroke="url(#neonLine)" />
        </svg>

        <div className="agents pipeline-grid">
          {orderedAgents.map((a) => (
            <div key={a.name} className={`card agent ${a.status}`} style={{ ["--c" as any]: AGENT_COLORS[a.name] }}>
              <div className="agent-head">
                <span className="agent-name">{a.title}</span>
                <span className={`pill ${a.status}`}>{STATUS_LABEL[a.status] ?? a.status}</span>
              </div>
              <div className="agent-progress">
                <i style={{ width: a.status === "working" ? "82%" : a.pending_approvals > 0 ? "68%" : a.handled > 0 ? "100%" : "28%" }} />
              </div>
              <p className="muted small">{a.description}</p>

              {/* Domain-specific live micro visualization */}
              <div className="micro-panel">
                {a.name === "finance" && (
                  <>
                    <div className="micro-title">Budget Utilization</div>
                    {dash?.budgets.slice(0, 3).map((b) => {
                      const pct = Math.min(100, Math.round((100 * b.spent) / b.monthly_limit));
                      return (
                        <div key={b.department} className="micro-bar-row">
                          <span>{b.department.slice(0, 5)}</span>
                          <div className="bar"><i style={{ width: `${pct}%` }} className={pct >= 90 ? "hot" : ""} /></div>
                          <span>{pct}%</span>
                        </div>
                      );
                    })}
                  </>
                )}
                {a.name === "sales" && (
                  <>
                    <div className="micro-title">Pipeline by Stage</div>
                    <div className="mini-chart">
                      {["lead", "qualified", "proposal", "negotiation", "won"].map((st) => {
                        const val = dash?.pipeline_stages?.[st]?.value ?? 0;
                        const h = Math.max(12, Math.round((val / maxStageVal) * 100));
                        return (
                          <div key={st} className="mini-col" title={`${st}: ${money(val)}`}>
                            <div className="mini-col-bar" style={{ height: `${h}%` }} />
                            <span>{st.slice(0, 3)}</span>
                          </div>
                        );
                      })}
                    </div>
                  </>
                )}
                {a.name === "hr" && (
                  <>
                    <div className="micro-title">Workforce Pulse</div>
                    <div className="micro-kv"><span>Active staff</span><b>{k?.headcount ?? "—"}</b></div>
                    <div className="micro-kv"><span>Candidates</span><b>{k?.candidates ?? "—"}</b></div>
                    <div className="micro-kv"><span>Pending leave</span><b className={k?.pending_leave ? "warn" : ""}>{k?.pending_leave ?? "—"}</b></div>
                  </>
                )}
                {a.name === "operations" && (
                  <>
                    <div className="micro-title">Stock Health</div>
                    {dash?.inventory?.slice(0, 3).map((it) => {
                      const ratio = Math.min(100, Math.round((100 * it.qty) / Math.max(1, it.reorder_level * 2)));
                      const low = it.qty <= it.reorder_level;
                      return (
                        <div key={it.sku} className="micro-bar-row">
                          <span className="ellipsis">{it.sku.split("-")[0]}</span>
                          <div className="bar"><i style={{ width: `${ratio}%` }} className={low ? "hot" : ""} /></div>
                          <span className={low ? "warn" : ""}>{it.qty}</span>
                        </div>
                      );
                    })}
                  </>
                )}
              </div>

              <ul className="skills">
                {a.skills.map((s) => (
                  <li key={s.name} title={s.description} onClick={() => setGoal(`${a.name}: ${s.description}`)}>
                    {s.name}
                  </li>
                ))}
              </ul>
              <div className="agent-foot">
                <span>{a.handled} runs</span>
                <span>active {ago(a.last_active)}</span>
                {a.pending_approvals > 0 && (
                  <button type="button" className="link-warn" onClick={() => goto("approvals")}>
                    {a.pending_approvals} review
                  </button>
                )}
              </div>
            </div>
          ))}
        </div>
      </section>

      <div className="kpis">
        <Kpi label="Receivables overdue" value={k && money(k.receivables_overdue)} sub={k && `of ${money(k.receivables_open)} open`} warn={!!k?.receivables_overdue} onClick={() => goto("data")} />
        <Kpi label="Payables open" value={k && money(k.payables_open)} onClick={() => goto("data")} />
        <Kpi label="Weighted pipeline" value={k && money(k.pipeline_weighted)} onClick={() => goto("data")} />
        <Kpi label="Active headcount" value={k?.headcount} sub={k ? `${k.candidates} candidates` : undefined} onClick={() => goto("data")} />
        <Kpi label="Low-stock SKUs" value={k?.low_stock} warn={!!k?.low_stock} onClick={() => goto("data")} />
        <Kpi label="Pending approvals" value={k?.pending_approvals} warn={!!k?.pending_approvals} onClick={() => goto("approvals")} />
      </div>

      <div className="two">
        <div className="card">
          <div className="agent-head">
            <h2>Human Approval Gate</h2>
            <button className="ghost" onClick={() => goto("approvals")}>View all →</button>
          </div>
          {!pendingApprovals?.length ? (
            <p className="muted small">All sensitive actions are clear. Actions exceeding policy thresholds pause here for your review.</p>
          ) : (
            pendingApprovals.slice(0, 3).map((a) => (
              <div key={a.id} className="decision-item">
                <div className="agent-head">
                  <b className="small">#{a.id} {a.summary}</b>
                  <span className={`risk ${a.risk}`}>{a.risk}</span>
                </div>
                <div className="muted small" style={{ margin: "4px 0 8px" }}>🛡 {a.reason}</div>
                <div className="row-inline" style={{ margin: 0 }}>
                  <button className="primary small-btn" onClick={() => quickDecide(a.id, true)}>✓ Approve</button>
                  <button className="danger small-btn" onClick={() => quickDecide(a.id, false)}>✕ Reject</button>
                </div>
              </div>
            ))
          )}
          <h3 style={{ marginTop: 16 }}>Department Budgets (Monthly)</h3>
          {dash?.budgets.map((b) => {
            const pct = Math.min(100, (100 * b.spent) / b.monthly_limit);
            return (
              <div key={b.department} className="bar-row">
                <span>{b.department}</span>
                <div className="bar"><i style={{ width: `${pct}%` }} className={pct >= 90 ? "hot" : ""} /></div>
                <span className="muted small">{money(b.spent)} / {money(b.monthly_limit)}</span>
              </div>
            );
          })}
        </div>

        <div className="card">
          <div className="agent-head">
            <h2>Recent Tasks & Delegations</h2>
            <button className="ghost" onClick={() => goto("tasks")}>All tasks →</button>
          </div>
          {tasks?.length === 0 && <p className="muted small">No tasks yet — click a prompt chip above to watch the agents collaborate.</p>}
          {tasks?.map((t) => (
            <div key={t.id} className="row" onClick={() => openTask(t.id)}>
              <span className={`status ${t.status}`}>{t.status.replace("_", " ")}</span>
              <span className="grow ellipsis">#{t.id} {t.goal}</span>
              <span className="muted small">{ago(t.created_at)}</span>
            </div>
          ))}
          {!!delegations?.length && (
            <>
              <h3 style={{ marginTop: 16 }}>Recent Inter-Agent Handoffs</h3>
              {delegations.slice(0, 4).map((d) => (
                <div key={d.id} className="row" onClick={() => openTask(d.task_id)}>
                  <span className="small">
                    <b style={{ color: AGENT_COLORS[d.agent] }}>{d.agent}</b> → <b style={{ color: AGENT_COLORS[d.to_agent ?? ""] }}>{d.to_agent}</b>
                  </span>
                  <span className="grow ellipsis muted small">{d.content}</span>
                </div>
              ))}
            </>
          )}
        </div>
      </div>
    </>
  );
}

function Kpi({ label, value, sub, warn, onClick }: { label: string; value?: string | number; sub?: string; warn?: boolean; onClick?: () => void }) {
  return (
    <div className={`card kpi ${warn ? "warn" : ""}`} onClick={onClick} style={{ cursor: onClick ? "pointer" : undefined }}>
      <div className="muted small">{label}</div>
      <div className="kpi-value">{value ?? "—"}</div>
      {sub && <div className="muted small">{sub}</div>}
    </div>
  );
}

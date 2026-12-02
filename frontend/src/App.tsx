import { useState } from "react";
import { useApi } from "./api";
import Dashboard from "./pages/Dashboard";
import Tasks from "./pages/Tasks";
import Approvals from "./pages/Approvals";
import BusinessData from "./pages/BusinessData";
import Memory from "./pages/Memory";
import Reports from "./pages/Reports";
import Workflows from "./pages/Workflows";
import Logs from "./pages/Logs";

const NAV = [
  ["dashboard", "Dashboard", "◧"],
  ["tasks", "Tasks", "▤"],
  ["approvals", "Approvals", "✔"],
  ["data", "Operations Data", "⛁"],
  ["memory", "Memory", "◈"],
  ["reports", "Reports", "▦"],
  ["workflows", "Workflows", "⟳"],
  ["logs", "Agent Logs", "≡"],
] as const;
export type Page = (typeof NAV)[number][0];

const VALID_PAGES = new Set<string>(NAV.map(([id]) => id));

function initialRoute(): { page: Page; taskId: number | null } {
  const params = new URLSearchParams(window.location.search);
  const p = params.get("page");
  const t = params.get("task");
  return {
    page: p && VALID_PAGES.has(p) ? (p as Page) : "dashboard",
    taskId: t && /^\d+$/.test(t) ? Number(t) : null,
  };
}

export default function App() {
  const init = initialRoute();
  const [page, setPageState] = useState<Page>(init.page);
  const [selectedTaskId, setSelectedTaskId] = useState<number | null>(init.taskId);
  const [search, setSearch] = useState("");
  const { data: health } = useApi<{ status: string; event_bus: string; llm: string }>("/health");
  const { data: dash } = useApi<{ kpis: { pending_approvals: number; tasks_running: number } }>("/dashboard");
  const pending = dash?.kpis.pending_approvals ?? 0;

  const setPage = (next: Page) => {
    setPageState(next);
    const url = new URL(window.location.href);
    url.searchParams.set("page", next);
    if (next !== "tasks") url.searchParams.delete("task");
    window.history.replaceState(null, "", url.toString());
  };

  const openTask = (taskId: number) => {
    setSelectedTaskId(taskId);
    setPageState("tasks");
    const url = new URL(window.location.href);
    url.searchParams.set("page", "tasks");
    url.searchParams.set("task", String(taskId));
    window.history.replaceState(null, "", url.toString());
  };

  const handleSearch = (e: React.FormEvent) => {
    e.preventDefault();
    if (!search.trim()) return;
    setPage("memory");
  };

  return (
    <div className="shell">
      <aside className="sidebar">
        <div className="brand">
          <span className="logo">◎</span>
          <span>ORCHESTRA</span>
          <span className="brand-sub">AI Business OS</span>
        </div>
        {NAV.map(([id, label, icon]) => (
          <button key={id} className={`nav ${page === id ? "active" : ""}`} onClick={() => setPage(id)}>
            <span className="nav-ico">{icon}</span> {label}
            {id === "approvals" && pending > 0 && <b className="badge">{pending}</b>}
          </button>
        ))}
        <div className="sysinfo">
          <div><i className={`dot ${health ? "ok" : "bad"}`} /> API {health ? "online" : "offline"}</div>
          <div>Bus: {health?.event_bus ?? "—"}</div>
          <div>LLM: {health?.llm ?? "—"}</div>
        </div>
      </aside>
      <div className="main-col">
        <header className="topbar">
          <form className="topbar-search" onSubmit={handleSearch}>
            <span className="muted">⌕</span>
            <input
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search long-term memory (press Enter)…"
            />
          </form>
          <div className="topbar-right">
            <button className="icon-btn" title="Pending approvals" onClick={() => setPage("approvals")}>
              🔔 {pending > 0 && <b className="badge">{pending}</b>}
            </button>
            <div className="avatar-pill">
              <span className="avatar">AR</span>
              <span>Alex R.</span>
            </div>
          </div>
        </header>
        <main className="content">
          {page === "dashboard" && <Dashboard goto={setPage} openTask={openTask} />}
          {page === "tasks" && <Tasks initialTaskId={selectedTaskId} />}
          {page === "approvals" && <Approvals />}
          {page === "data" && <BusinessData />}
          {page === "memory" && <Memory initialQuery={search} />}
          {page === "reports" && <Reports />}
          {page === "workflows" && <Workflows />}
          {page === "logs" && <Logs openTask={openTask} />}
        </main>
        <footer className="statusbar">
          <span><i className={`dot ${health ? "ok" : "bad"}`} /> Status: {health ? "Operational" : "Disconnected"}</span>
          <span className="muted">LangGraph Multi-Agent Runtime · PostgreSQL + Redis Ready</span>
        </footer>
      </div>
    </div>
  );
}

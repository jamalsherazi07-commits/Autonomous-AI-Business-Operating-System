<div align="center">

<img src="docs/assets/hero-banner.jpg" alt="Orchestra — Autonomous AI Business Operating System" width="100%" />

<h1>◎ Orchestra — Autonomous AI Business Operating System</h1>

<p>
  <strong>A full-stack multi-agent AI operating system that manages Finance, Sales, HR, and Operations through a LangGraph orchestrator — with cross-agent delegation, long-term memory, human-in-the-loop approvals, and automated workflows.</strong>
</p>

<p>
  <img src="https://img.shields.io/badge/Python-3.12-3776AB?style=for-the-badge&logo=python&logoColor=white" alt="Python 3.12" />
  <img src="https://img.shields.io/badge/LangGraph-Orchestrator-7C5CFF?style=for-the-badge" alt="LangGraph" />
  <img src="https://img.shields.io/badge/FastAPI-0.115+-009688?style=for-the-badge&logo=fastapi&logoColor=white" alt="FastAPI" />
  <img src="https://img.shields.io/badge/PostgreSQL-16-4169E1?style=for-the-badge&logo=postgresql&logoColor=white" alt="PostgreSQL" />
  <img src="https://img.shields.io/badge/Redis-7-DC382D?style=for-the-badge&logo=redis&logoColor=white" alt="Redis" />
  <img src="https://img.shields.io/badge/React-18%20%2B%20TypeScript-61DAFB?style=for-the-badge&logo=react&logoColor=black" alt="React" />
  <img src="https://img.shields.io/badge/Docker-Compose-2496ED?style=for-the-badge&logo=docker&logoColor=white" alt="Docker" />
</p>

<p>
  <a href="#-live-interface-preview">Screenshots</a> •
  <a href="#-key-features">Features</a> •
  <a href="#-architecture">Architecture</a> •
  <a href="#-quick-start">Quick Start</a> •
  <a href="#-try-these-goals">Demo Scenarios</a> •
  <a href="#-api-reference">API Reference</a>
</p>

</div>

---

## ✨ Overview

**Orchestra** runs core business operations using four domain-specialized agents (**Finance**, **Sales**, **HR**, and **Operations**) orchestrated via **LangGraph**. Instead of opaque black-box chat loops, every goal is planned, delegated across departments, checked against durable human-approval policies, and recorded step by step into PostgreSQL.

- **Zero-Key Out of the Box:** Runs completely locally with deterministic skill routing and seeded company data — no API keys required.
- **Optional LLM Reasoning:** Plug in **OpenAI** or **Gemini** via `.env` to upgrade goal planning and executive narrative summaries while keeping every business tool deterministic and auditable.
- **Production-Ready Fallbacks:** Docker Compose wires up **PostgreSQL 16** and **Redis 7**; local dev automatically falls back to SQLite + an in-process event bus.

---

## 📸 Live Interface Preview

### Orchestration Control Plane
Live 4-agent pipeline mesh with real-time department micro-charts, KPIs, inline human approval controls, and recent inter-agent handoffs.

<p align="center">
  <img src="docs/assets/dashboard.png" alt="Orchestra Control Plane Dashboard" width="100%" />
</p>

<table>
  <tr>
    <td width="50%" valign="top">
      <strong>Cross-Agent Delegation &amp; LangGraph Trace</strong><br />
      <sub>Watch Sales consult Finance for a credit check, recall payment-history memory, and trigger an approval gate.</sub>
      <br /><br />
      <img src="docs/assets/tasks-trace.png" alt="LangGraph Execution Trace" width="100%" />
    </td>
    <td width="50%" valign="top">
      <strong>Human-in-the-Loop Approval Gate</strong><br />
      <sub>Sensitive actions pause durably with risk badges, memory precedents, and exact JSON payloads before executing.</sub>
      <br /><br />
      <img src="docs/assets/approvals.png" alt="Human Approval Queue" width="100%" />
    </td>
  </tr>
</table>

<details>
<summary><strong>📊 View Automated Executive Reporting Screenshot</strong></summary>
<br />
<p align="center">
  <img src="docs/assets/reports.png" alt="Automated Business Report" width="95%" />
</p>
</details>

---

## 🚀 Key Features

### 1. Four Specialized Business Agents

| Agent | Domain | Core Skills | Cross-Agent Collaboration |
| :--- | :--- | :--- | :--- |
| 🟢 **Finance** | Cash, AR/AP, Budgets | `overview`, `overdue_invoices`, `pay_invoice`, `budget_check`, `customer_credit` | Consulted by Sales, HR, and Operations |
| 🟡 **Sales** | Pipeline & Deals | `overview`, `stale_deals`, `offer_discount` | Asks **Finance** for customer credit & overdue AR before offering discounts |
| 🟣 **HR** | Workforce & Hiring | `overview`, `leave_requests`, `hiring` | Asks **Finance** for department budget headroom before extending job offers |
| 🟠 **Operations** | Inventory & Supply | `overview`, `inventory_status`, `reorder` | Asks **Finance** for Operations budget headroom before creating purchase orders |

### 2. Policy-Enforced Human-in-the-Loop Approvals

Every side-effecting tool runs through `AgentContext.propose()` → `policy.check()`. Routine actions execute immediately; sensitive actions are durably parked in the `approvals` table and pause the parent task in `awaiting_approval` until a human reviews them (surviving server restarts):

| Action | Default Policy Gate | Risk Level |
| :--- | :--- | :--- |
| `pay_invoice` | Amount `> $5,000` | `high` |
| `create_purchase_order` | Total `> $2,000` or exceeds department budget | `medium` / `high` |
| `apply_discount` | Discount `> 15%` or customer has overdue invoices | `medium` / `high` |
| `extend_offer` | Always requires human approval (`high` if over budget) | `medium` / `high` |
| `approve_leave` | Duration `> 5 days` | `low` |
| `send_payment_reminder` / `send_followup` | Auto-executed (with 3-day anti-spam throttling) | `auto` |

### 3. Long-Term Memory & Full Audit Trail
- **Relevance + Recency Recall:** Agents retrieve relevant facts, past task episodes, and previous human approval decisions before acting.
- **Precedent Citations:** Approval requests automatically surface matching historical memories (e.g., *"Acme Corp has paid late on 3 of the last 4 invoices"*) right in the review card.
- **Immutable Execution History:** Every routing decision, delegation, reply, tool call, memory lookup, and approval outcome is logged sequentially in `task_steps`.

### 4. Automated Workflows & Executive Reporting
- **Multi-Step Workflows:** Chain arbitrary `task` and `report` steps on demand or on a recurring interval (`interval_minutes`).
- **Redis Distributed Locks:** Prevents duplicate scheduled workflow runs across multiple API replicas.
- **Automated Reports:** Aggregates live sections from all four agents, 24-hour task metrics, and pending approvals into stored Markdown reports.

---

## 🏗️ Architecture

### System Topology & LangGraph Orchestrator

```mermaid
flowchart LR
    UI["React + Vite Control Plane<br/>(Dashboard · Tasks · Approvals · Data · Memory · Reports · Workflows · Logs)"]
    API["FastAPI Backend<br/>/api/* REST + Event Feed"]

    subgraph LG["LangGraph Orchestrator"]
        direction LR
        P["plan_node<br/>(LLM or Keyword Router)"] --> A["agent_node<br/>(Executes Skill Loop)"]
        A -- "more agents" --> A
        A -- "done" --> F["finalize_node<br/>(Status + Episode Memory)"]
    end

    subgraph AGENTS["Specialized Agents"]
        FIN["Finance Agent"]
        SAL["Sales Agent"]
        HR["HR Agent"]
        OPS["Operations Agent"]
        SAL -. "credit check" .-> FIN
        HR -. "budget check" .-> FIN
        OPS -. "budget check" .-> FIN
    end

    POL["Policy Engine &amp;<br/>Human Approval Gate"]
    PG[("PostgreSQL 16<br/>Business Data · Tasks · Memory · Approvals")]
    RD[("Redis 7<br/>Event Bus · Workflow Locks")]

    UI --> API
    API --> LG
    A --> AGENTS
    AGENTS --> POL
    POL --> PG
    API --> PG
    API --> RD
```

### Example Cross-Agent Delegation Flow

```mermaid
sequenceDiagram
    actor User
    participant Orch as LangGraph Orchestrator
    participant Sales as Sales Agent
    participant Fin as Finance Agent
    participant Pol as Approval Policy Gate

    User->>Orch: "Give Acme Corp a 10% discount"
    Orch->>Sales: Delegate goal
    Sales->>Fin: ctx.ask("Credit check for Acme Corp")
    Fin-->>Sales: Overdue $12,400 + late-payment memory precedent
    Sales->>Pol: propose(apply_discount, 10%, overdue=$12,400)
    Pol-->>User: Pause task (awaiting_approval) + surface precedent
    User->>Pol: Approve / Reject + reviewer note
    Pol->>Orch: Store decision in long-term memory & complete task
```

---

## ⚡ Quick Start

### Option 1 — Docker Compose (Full Stack: PostgreSQL + Redis + FastAPI + React)

```bash
git clone https://github.com/jamalsherazi07-commits/Autonomous-AI-Business-Operating-System.git
cd Autonomous-AI-Business-Operating-System
cp .env.example .env
docker compose up --build
```

| Service | URL |
| :--- | :--- |
| **Orchestra Dashboard** | http://localhost:3000 |
| **FastAPI Interactive Docs (Swagger)** | http://localhost:8000/docs |
| **Health Endpoint** | http://localhost:8000/api/health |

### Option 2 — Local Development (No Docker Required)

The backend seamlessly falls back to SQLite (`bos.db`) and an in-memory event bus when PostgreSQL/Redis are not running.

```bash
# 1. Backend
python -m venv .venv
# Windows PowerShell:
.\.venv\Scripts\Activate.ps1
# macOS / Linux:
# source .venv/bin/activate

pip install -r backend/requirements.txt
cd backend
uvicorn app.main:app --reload --port 8000
```

```bash
# 2. Frontend (in a second terminal)
cd frontend
npm install
npm run dev
```

Open **http://localhost:5173** (Vite proxies `/api` directly to `http://localhost:8000`).

---

## 🧪 Try These Goals

Seeded demo data is loaded automatically on startup so you can test every capability right away:

| Goal Prompt | What You'll See |
| :--- | :--- |
| `Chase overdue invoices with payment reminders` | **Finance** auto-sends reminders to Acme Corp & Globex (throttles repeats within 3 days). |
| `Pay invoice #5` | **Finance** auto-pays `$1,850` to CloudHost Inc (below the `$5,000` approval limit). |
| `Pay invoice #6` | **Finance** pauses `$9,500` Office Landlord rent for human approval (`high` risk). |
| `Give Acme Corp a 10% discount` | **Sales → Finance** credit check detects overdue AR + late-payment memory precedent and gates the discount. |
| `Hire Priya Sharma` | **HR → Finance** budget check detects Engineering is at 96% spend, flags **OVER BUDGET (`high` risk)**, and awaits sign-off. |
| `Reorder low stock inventory` | **Operations → Finance** checks budget, auto-orders cheap thermal paper, and gates the `$4,224` battery pack PO. |
| `Process pending leave requests` | **HR** auto-approves the 3-day leave request and pauses the 8-day request for approval. |
| `Give me a business overview` | **Orchestrator** fans out across all 4 agents and compiles a unified cross-department summary. |

---

## 🔌 API Reference

<details>
<summary><strong>Click to expand REST endpoints</strong></summary>

| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `GET` | `/api/health` | Service health, database status, event bus backend (`redis`/`memory`), LLM mode |
| `GET` | `/api/dashboard` | KPIs, department budgets, pipeline stages, stock health, task stats |
| `GET` | `/api/agents` | Agent registry, live status, skills, run counts, and pending approval counts |
| `POST` | `/api/tasks` | Submit a goal (`{"goal": "...", "agent": null}`) for asynchronous LangGraph execution |
| `GET` | `/api/tasks` / `/api/tasks/{id}` | List tasks or inspect full ordered `TaskStep` execution trace + linked approvals |
| `GET` | `/api/approvals` | List pending and historical approval requests |
| `POST` | `/api/approvals/{id}/decision` | Approve & execute or reject a parked action, saving reviewer note to memory |
| `GET` | `/api/business` | Live company records (invoices, budgets, deals, employees, leave, inventory, POs) |
| `GET/POST/DELETE` | `/api/memory` | Relevance-ranked search, add, or remove long-term memories |
| `GET/POST` | `/api/reports` | List, view, or immediately generate cross-department Markdown reports |
| `GET/POST/PATCH` | `/api/workflows` | Create, toggle, schedule, or trigger (`POST /api/workflows/{id}/run`) workflows |
| `GET` | `/api/logs` | Filterable global stream of inter-agent delegations, tool calls, and system steps |
| `GET` | `/api/events?since={id}` | Incremental Redis-backed live activity feed |

</details>

---

## 📁 Project Structure

```text
Autonomous-AI-Business-Operating-System/
├── backend/
│   ├── app/
│   │   ├── agents/           # Finance, Sales, HR, Operations agents + shared AgentContext
│   │   ├── orchestrator/     # LangGraph state machine (graph.py) & planner (planner.py)
│   │   ├── actions.py        # Guarded side-effecting business actions
│   │   ├── approvals.py      # Durable approval resolution + task resumption
│   │   ├── policy.py         # Human-in-the-loop risk & threshold rules
│   │   ├── memory.py         # Relevance + recency ranked long-term memory
│   │   ├── reporting.py      # Cross-department automated report generator
│   │   ├── workflows.py      # Multi-step workflow runner + Redis-locked scheduler
│   │   ├── events.py         # Redis event bus + distributed locks (with memory fallback)
│   │   ├── llm.py            # Optional OpenAI / Gemini HTTP client
│   │   ├── models.py         # SQLAlchemy 2.0 domain & platform tables
│   │   ├── api.py            # FastAPI router
│   │   └── main.py           # Application entrypoint & lifespan
│   ├── tests/                # 18 end-to-end API & multi-agent orchestration tests
│   ├── Dockerfile
│   └── requirements.txt
├── frontend/
│   ├── src/
│   │   ├── pages/            # Dashboard, Tasks, Approvals, BusinessData, Memory, Reports, Workflows, Logs
│   │   ├── api.tsx           # Typed API helpers + live auto-refresh hooks
│   │   ├── App.tsx           # Shell, navigation, URL routing, global search
│   │   └── styles.css        # Dark Orchestra control-plane theme
│   ├── Dockerfile
│   ├── nginx.conf
│   └── package.json
├── docs/assets/              # Hero banner & real UI screenshots
├── docker-compose.yml
└── .env.example
```

---

## ⚙️ Configuration & Testing

Copy `.env.example` to `.env` to customize approval thresholds or enable an LLM:

```env
LLM_PROVIDER=none              # none | openai | gemini
OPENAI_API_KEY=
GEMINI_API_KEY=

PAY_INVOICE_THRESHOLD=5000
PURCHASE_ORDER_THRESHOLD=2000
DISCOUNT_THRESHOLD_PCT=15
LEAVE_DAYS_THRESHOLD=5
```

Run the backend test suite (18 end-to-end tests covering all 4 agents, cross-agent delegation, approvals, memory, reports, workflows, and logs):

```bash
cd backend
pytest -v
```

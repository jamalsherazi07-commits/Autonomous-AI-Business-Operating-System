from datetime import date, datetime

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import func, inspect, select
from sqlalchemy.orm import Session

from . import approvals as approvals_svc
from . import events, llm, memory as memory_svc
from .agents import AGENTS
from .config import settings
from .db import get_session
from .models import (Approval, Budget, Deal, Employee, InventoryItem, Invoice, LeaveRequest, Memory,
                     PurchaseOrder, Report, Task, TaskStep, Workflow)
from .orchestrator.graph import create_task, run_task
from .reporting import generate_report
from .workflows import run_workflow

router = APIRouter(prefix="/api")


def to_dict(obj) -> dict:
    out = {}
    for col in inspect(obj).mapper.column_attrs:
        v = getattr(obj, col.key)
        out[col.key] = v.isoformat() if isinstance(v, (date, datetime)) else v
    return out


def _or_404(session: Session, model, pk, label="Item"):
    obj = session.get(model, pk)
    if obj is None:
        raise HTTPException(404, f"{label} #{pk} not found")
    return obj


# ------------------------------------------------------------------ schemas
class TaskIn(BaseModel):
    goal: str = Field(min_length=3, max_length=2000)
    agent: str | None = None


class DecisionIn(BaseModel):
    approve: bool
    decided_by: str = "human"
    note: str = ""


class MemoryIn(BaseModel):
    content: str = Field(min_length=3)
    agent: str = "shared"
    kind: str = "note"
    importance: int = Field(default=2, ge=1, le=5)


class WorkflowIn(BaseModel):
    name: str
    description: str = ""
    steps: list[dict]
    interval_minutes: int | None = Field(default=None, ge=1)
    enabled: bool = True


class WorkflowPatch(BaseModel):
    enabled: bool | None = None
    interval_minutes: int | None = None


# ------------------------------------------------------------------ meta
@router.get("/health")
def health(session: Session = Depends(get_session)):
    session.execute(select(1))
    return {"status": "ok", "database": "up", "event_bus": events.backend_name(), "llm": settings.llm_provider if llm.available() else "none (deterministic mode)"}


@router.get("/agents")
def list_agents(session: Session = Depends(get_session)):
    last = dict(session.execute(select(TaskStep.agent, func.max(TaskStep.created_at)).where(TaskStep.kind == "result").group_by(TaskStep.agent)).all())
    handled = dict(session.execute(select(TaskStep.agent, func.count()).where(TaskStep.kind == "result").group_by(TaskStep.agent)).all())
    busy = {a for t in session.scalars(select(Task).where(Task.status == "running")) for a in (t.agents or [])}
    pend = dict(session.execute(select(Approval.agent, func.count()).where(Approval.status == "pending").group_by(Approval.agent)).all())
    return [
        {"name": a.name, "title": a.title, "description": a.description,
         "skills": [{"name": s.name, "description": s.description} for s in a.skills],
         "status": "working" if a.name in busy else ("waiting_approval" if pend.get(a.name) else "idle"),
         "handled": handled.get(a.name, 0), "pending_approvals": pend.get(a.name, 0),
         "last_active": last[a.name].isoformat() if a.name in last else None}
        for a in AGENTS.values()
    ]


@router.get("/dashboard")
def dashboard(session: Session = Depends(get_session)):
    today = date.today()
    inv = session.scalars(select(Invoice).where(Invoice.status == "open")).all()
    deals = session.scalars(select(Deal)).all()
    open_deals = [d for d in deals if d.stage in ("lead", "qualified", "proposal", "negotiation")]
    items = session.scalars(select(InventoryItem).order_by(InventoryItem.name)).all()
    low = [i for i in items if i.qty <= i.reorder_level]
    count = lambda m, *w: session.scalar(select(func.count()).select_from(m).where(*w)) or 0  # noqa: E731
    stages = {}
    for st in ("lead", "qualified", "proposal", "negotiation", "won"):
        ds = [d for d in deals if d.stage == st]
        stages[st] = {"count": len(ds), "value": sum(d.value for d in ds)}
    return {
        "kpis": {
            "receivables_open": sum(i.amount for i in inv if i.kind == "receivable"),
            "receivables_overdue": sum(i.amount for i in inv if i.kind == "receivable" and i.due_date < today),
            "payables_open": sum(i.amount for i in inv if i.kind == "payable"),
            "pipeline_weighted": round(sum(d.value * d.probability for d in open_deals)),
            "headcount": count(Employee, Employee.status == "active"),
            "candidates": count(Employee, Employee.status == "candidate"),
            "pending_leave": count(LeaveRequest, LeaveRequest.status == "pending"),
            "low_stock": len(low),
            "pending_approvals": count(Approval, Approval.status == "pending"),
            "tasks_total": count(Task),
            "tasks_running": count(Task, Task.status == "running"),
            "memories": count(Memory),
        },
        "budgets": [to_dict(b) for b in session.scalars(select(Budget).order_by(Budget.department))],
        "pipeline_stages": stages,
        "inventory": [to_dict(i) for i in items],
        "task_status": dict(session.execute(select(Task.status, func.count()).group_by(Task.status)).all()),
    }


@router.get("/business")
def business_data(session: Session = Depends(get_session)):
    emp_names = {e.id: e.name for e in session.scalars(select(Employee))}
    return {
        "invoices": [to_dict(i) for i in session.scalars(select(Invoice).order_by(Invoice.due_date))],
        "budgets": [to_dict(b) for b in session.scalars(select(Budget).order_by(Budget.department))],
        "deals": [to_dict(d) for d in session.scalars(select(Deal).order_by(Deal.value.desc()))],
        "employees": [to_dict(e) for e in session.scalars(select(Employee).order_by(Employee.status, Employee.name))],
        "leave_requests": [
            to_dict(lv) | {"employee_name": emp_names.get(lv.employee_id, f"#{lv.employee_id}")}
            for lv in session.scalars(select(LeaveRequest).order_by(LeaveRequest.id.desc()))
        ],
        "inventory": [to_dict(i) for i in session.scalars(select(InventoryItem).order_by(InventoryItem.name))],
        "purchase_orders": [to_dict(p) for p in session.scalars(select(PurchaseOrder).order_by(PurchaseOrder.id.desc()))],
    }


@router.get("/logs")
def list_logs(agent: str | None = None, kind: str | None = None, limit: int = 100, session: Session = Depends(get_session)):
    q = select(TaskStep).order_by(TaskStep.id.desc()).limit(min(limit, 300))
    if agent:
        q = q.where((TaskStep.agent == agent) | (TaskStep.to_agent == agent))
    if kind:
        q = q.where(TaskStep.kind == kind)
    return [to_dict(s) for s in session.scalars(q)]


@router.get("/events")
def get_events(since: int = 0):
    return events.events_since(since)


# ------------------------------------------------------------------ tasks
@router.post("/tasks", status_code=202)
def submit_task(body: TaskIn, bg: BackgroundTasks, session: Session = Depends(get_session)):
    if body.agent and body.agent not in AGENTS:
        raise HTTPException(422, f"Unknown agent '{body.agent}'")
    task = create_task(session, body.goal, body.agent)
    session.commit()
    bg.add_task(run_task, task.id)
    return to_dict(task)


@router.get("/tasks")
def list_tasks(status: str | None = None, limit: int = 50, session: Session = Depends(get_session)):
    q = select(Task).order_by(Task.id.desc()).limit(min(limit, 200))
    if status:
        q = q.where(Task.status == status)
    return [to_dict(t) for t in session.scalars(q)]


@router.get("/tasks/{task_id}")
def get_task(task_id: int, session: Session = Depends(get_session)):
    task = _or_404(session, Task, task_id, "Task")
    steps = session.scalars(select(TaskStep).where(TaskStep.task_id == task_id).order_by(TaskStep.seq))
    appr = session.scalars(select(Approval).where(Approval.task_id == task_id).order_by(Approval.id))
    return {**to_dict(task), "steps": [to_dict(s) for s in steps], "approvals": [to_dict(a) for a in appr]}


# ------------------------------------------------------------------ approvals
@router.get("/approvals")
def list_approvals(status: str | None = None, session: Session = Depends(get_session)):
    q = select(Approval).order_by(Approval.id.desc()).limit(200)
    if status:
        q = q.where(Approval.status == status)
    return [to_dict(a) for a in session.scalars(q)]


@router.post("/approvals/{approval_id}/decision")
def decide_approval(approval_id: int, body: DecisionIn, session: Session = Depends(get_session)):
    try:
        return to_dict(approvals_svc.decide(session, approval_id, body.approve, body.decided_by, body.note))
    except LookupError as e:
        raise HTTPException(404, str(e))
    except approvals_svc.ApprovalError as e:
        raise HTTPException(409, str(e))


# ------------------------------------------------------------------ memory
@router.get("/memory")
def list_memory(q: str | None = None, agent: str | None = None, session: Session = Depends(get_session)):
    if q:
        return [to_dict(m) for m in memory_svc.recall(session, q, k=25, agent=agent)]
    stmt = select(Memory).order_by(Memory.id.desc()).limit(100)
    if agent:
        stmt = stmt.where(Memory.agent == agent)
    return [to_dict(m) for m in session.scalars(stmt)]


@router.post("/memory", status_code=201)
def add_memory(body: MemoryIn, session: Session = Depends(get_session)):
    if body.agent != "shared" and body.agent not in AGENTS:
        raise HTTPException(422, "Unknown agent")
    return to_dict(memory_svc.remember(session, body.content, body.agent, body.kind, body.importance))


@router.delete("/memory/{memory_id}", status_code=204)
def delete_memory(memory_id: int, session: Session = Depends(get_session)):
    session.delete(_or_404(session, Memory, memory_id, "Memory"))


# ------------------------------------------------------------------ reports
@router.get("/reports")
def list_reports(session: Session = Depends(get_session)):
    return [to_dict(r) | {"body": r.body[:200]} for r in session.scalars(select(Report).order_by(Report.id.desc()).limit(50))]


@router.post("/reports", status_code=201)
def create_report(session: Session = Depends(get_session)):
    return to_dict(generate_report(session))


@router.get("/reports/{report_id}")
def get_report(report_id: int, session: Session = Depends(get_session)):
    return to_dict(_or_404(session, Report, report_id, "Report"))


# ------------------------------------------------------------------ workflows
@router.get("/workflows")
def list_workflows(session: Session = Depends(get_session)):
    return [to_dict(w) for w in session.scalars(select(Workflow).order_by(Workflow.id))]


@router.post("/workflows", status_code=201)
def create_workflow(body: WorkflowIn, session: Session = Depends(get_session)):
    for st in body.steps:
        if st.get("type") not in ("task", "report") or (st["type"] == "task" and not st.get("goal")):
            raise HTTPException(422, "Steps must be {type:'task', goal:'...'} or {type:'report'}")
    wf = Workflow(**body.model_dump())
    session.add(wf)
    session.flush()
    return to_dict(wf)


@router.patch("/workflows/{wf_id}")
def patch_workflow(wf_id: int, body: WorkflowPatch, session: Session = Depends(get_session)):
    wf = _or_404(session, Workflow, wf_id, "Workflow")
    for k, v in body.model_dump(exclude_unset=True).items():
        setattr(wf, k, v)
    return to_dict(wf)


@router.post("/workflows/{wf_id}/run", status_code=202)
def trigger_workflow(wf_id: int, bg: BackgroundTasks, session: Session = Depends(get_session)):
    _or_404(session, Workflow, wf_id, "Workflow")
    bg.add_task(run_workflow, wf_id)
    return {"started": wf_id}

"""Human approval resolution: executes (or rejects) a parked action and resumes the owning task."""
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from . import actions, events, memory
from .agents.context import AgentContext
from .models import Approval, Task, utcnow


class ApprovalError(Exception):
    pass


def decide(session: Session, approval_id: int, approve: bool, decided_by: str = "human", note: str = "") -> Approval:
    appr = session.get(Approval, approval_id)
    if appr is None:
        raise LookupError(f"Approval #{approval_id} not found")
    if appr.status != "pending":
        raise ApprovalError(f"Approval #{approval_id} already {appr.status}")

    appr.decided_by, appr.note, appr.decided_at = decided_by, note, utcnow()
    if approve:
        try:
            appr.result = actions.execute(session, appr.action_type, appr.params)
            appr.status = "executed"
        except Exception as exc:  # noqa: BLE001
            appr.result, appr.status = f"Execution failed: {exc}", "failed"
    else:
        appr.status, appr.result = "rejected", "Rejected by human reviewer"

    verb = {"executed": "approved", "rejected": "rejected", "failed": "approved (execution failed)"}[appr.status]
    memory.remember(
        session, f"{decided_by} {verb}: {appr.summary}" + (f" — note: {note}" if note else ""),
        agent=appr.agent, kind="decision", importance=3, task_id=appr.task_id,
    )
    if appr.task_id:
        ctx = AgentContext(session, appr.task_id, appr.agent)
        ctx.log("approval", f"Approval #{appr.id} {verb} by {decided_by}: {appr.result}", {"approval_id": appr.id})
        task = session.get(Task, appr.task_id)
        pending = session.scalar(
            select(func.count()).select_from(Approval).where(Approval.task_id == appr.task_id, Approval.status == "pending", Approval.id != appr.id)
        ) or 0
        if task and task.status == "awaiting_approval" and pending == 0:
            task.status = "completed"
            task.summary += "\n\n✅ All approvals resolved."
            AgentContext(session, task.id, "orchestrator").log("system", "Task completed after human review")
            events.publish("task_updated", {"task_id": task.id, "status": "completed"})
    session.flush()
    events.publish("approval_decided", {"approval_id": appr.id, "status": appr.status})
    return appr

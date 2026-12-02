from sqlalchemy import func, select

from ..models import Employee, LeaveRequest
from .base import Agent, Skill
from .context import AgentContext
from .types import AgentReply
from .util import match_name, money


def overview(ctx: AgentContext, _: str) -> AgentReply:
    s = ctx.session
    active = s.scalars(select(Employee).where(Employee.status == "active")).all()
    by_dept: dict[str, int] = {}
    for e in active:
        by_dept[e.department] = by_dept.get(e.department, 0) + 1
    cands = s.scalar(select(func.count()).select_from(Employee).where(Employee.status == "candidate")) or 0
    offered = s.scalar(select(func.count()).select_from(Employee).where(Employee.status == "offered")) or 0
    pending = s.scalar(select(func.count()).select_from(LeaveRequest).where(LeaveRequest.status == "pending")) or 0
    lines = [
        f"- Headcount: **{len(active)}** active · payroll {money(sum(e.salary for e in active))}/yr",
        "- By department: " + ", ".join(f"{d} {n}" for d, n in sorted(by_dept.items())),
        f"- Hiring: {cands} candidates awaiting offer, {offered} offers out",
        f"- Pending leave requests: {pending}" + (" ⚠️" if pending else ""),
    ]
    return AgentReply("\n".join(lines), {"headcount": len(active), "pending_leave": pending})


def leave_requests(ctx: AgentContext, _: str) -> AgentReply:
    s = ctx.session
    rows = s.scalars(select(LeaveRequest).where(LeaveRequest.status == "pending")).all()
    if not rows:
        return AgentReply("No pending leave requests.")
    out = []
    for lv in rows:
        emp = s.get(Employee, lv.employee_id)
        status, _ = ctx.propose("approve_leave", {"leave_id": lv.id, "days": lv.days}, f"Approve {lv.days}-day leave for {emp.name} ({lv.reason or 'no reason given'})")
        out.append(f"- {emp.name}: {status}")
    return AgentReply("Leave requests:\n" + "\n".join(out), {"count": len(rows)})


def hiring(ctx: AgentContext, text: str) -> AgentReply:
    s = ctx.session
    cands = s.scalars(select(Employee).where(Employee.status == "candidate")).all()
    if not cands:
        return AgentReply("No candidates in the pipeline.")
    picked = match_name(text, [c.name for c in cands])
    targets = [c for c in cands if c.name == picked] if picked else cands
    out = []
    for c in targets:
        monthly = c.salary / 12
        fin = ctx.ask("finance", f"Budget check for {c.department}: monthly cost ${monthly:,.0f} for new hire {c.name}", skill="budget_check")
        over = not fin.data.get("within_budget", True)
        status, _ = ctx.propose(
            "extend_offer", {"employee_id": c.id, "over_budget": over},
            f"Extend offer to {c.name} ({c.role}, {c.department}) at {money(c.salary)}/yr" + (" — OVER BUDGET" if over else ""),
        )
        out.append(f"- {c.name}: Finance → {fin.text}\n  {status}")
    return AgentReply("Hiring:\n" + "\n".join(out), {"count": len(targets)})


class HRAgent(Agent):
    name = "hr"
    title = "HR Agent"
    description = "Headcount, leave requests and hiring (with finance budget checks)."
    keywords = ("employee", "employees", "hire", "hiring", "leave", "vacation", "pto", "candidate", "candidates", "offer", "staff", "headcount", "onboarding", "hr", "recruit", "recruiting")
    skills = [
        Skill("overview", "Headcount, hiring and leave status", ("overview", "status", "summary", "headcount", "staff"), overview),
        Skill("leave_requests", "Process pending leave requests", ("leave", "vacation", "pto", "time off"), leave_requests),
        Skill("hiring", "Extend offers to candidates (asks finance for budget)", ("hire", "hiring", "offer", "candidate", "candidates", "recruit", "recruiting"), hiring),
    ]

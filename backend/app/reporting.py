"""Automated reporting: each agent contributes a section; a pending-approvals digest and task stats are appended."""
from datetime import timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from . import events, llm
from .agents import AGENTS
from .agents.context import AgentContext
from .models import Approval, Report, Task, utcnow


def generate_report(session: Session, title: str | None = None, workflow_id: int | None = None) -> Report:
    now = utcnow()
    parts = [f"# Business Report — {now:%Y-%m-%d %H:%M} UTC"]
    for agent in AGENTS.values():
        try:
            text = agent.skill("overview").fn(AgentContext(session, None, agent.name), "").text
        except Exception as exc:  # noqa: BLE001
            text = f"_section unavailable: {exc}_"
        parts.append(f"## {agent.title}\n{text}")

    since = now - timedelta(hours=24)
    counts = dict(session.execute(select(Task.status, func.count()).where(Task.created_at >= since).group_by(Task.status)).all())
    total = sum(counts.values())
    parts.append("## Operations log (last 24h)\n" + (", ".join(f"{k}: {v}" for k, v in sorted(counts.items())) if total else "No tasks run."))

    pending = session.scalars(select(Approval).where(Approval.status == "pending").order_by(Approval.id)).all()
    if pending:
        parts.append("## Awaiting your approval\n" + "\n".join(f"- #{a.id} [{a.risk}] {a.summary}" for a in pending))

    body = "\n\n".join(parts)
    if llm.available():
        brief = llm.complete("You are a COO. Write a 3-bullet executive summary of this report, flagging risks.", body)
        if brief:
            body = body.replace("\n\n", f"\n\n## Executive summary\n{brief.strip()}\n\n", 1)
    report = Report(title=title or f"Business report {now:%Y-%m-%d %H:%M}", body=body, workflow_id=workflow_id)
    session.add(report)
    session.flush()
    events.publish("report_created", {"report_id": report.id})
    return report

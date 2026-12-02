"""Workflow execution + interval scheduler (Redis lock prevents duplicate runs across replicas)."""
import asyncio
import logging
from datetime import timedelta

from sqlalchemy import select

from . import events
from .config import settings
from .db import session_scope
from .models import Workflow, utcnow
from .orchestrator.graph import create_task, run_task
from .reporting import generate_report

log = logging.getLogger("bos.workflows")


def run_workflow(workflow_id: int) -> dict:
    """Run every step in order (blocking). Returns {task_ids, report_ids}."""
    lock_key = f"workflow:{workflow_id}"
    if not events.acquire_lock(lock_key, ttl=600):
        return {"skipped": "already running"}
    try:
        with session_scope() as s:
            wf = s.get(Workflow, workflow_id)
            steps, name = list(wf.steps), wf.name
            wf.last_run_at = utcnow()
        events.publish("workflow_started", {"workflow_id": workflow_id, "name": name})
        out: dict = {"task_ids": [], "report_ids": []}
        for step in steps:
            if step.get("type") == "task":
                with session_scope() as s:
                    tid = create_task(s, step["goal"], step.get("agent"), workflow_id=workflow_id).id
                run_task(tid)
                out["task_ids"].append(tid)
            elif step.get("type") == "report":
                with session_scope() as s:
                    out["report_ids"].append(generate_report(s, title=f"{name} — {utcnow():%Y-%m-%d %H:%M}", workflow_id=workflow_id).id)
        events.publish("workflow_finished", {"workflow_id": workflow_id, **out})
        return out
    finally:
        events.release_lock(lock_key)


def run_due() -> list[int]:
    ran = []
    with session_scope() as s:
        due = [
            w.id for w in s.scalars(select(Workflow).where(Workflow.enabled.is_(True), Workflow.interval_minutes.is_not(None)))
            if w.last_run_at is None or utcnow() - w.last_run_at >= timedelta(minutes=w.interval_minutes)
        ]
    for wid in due:
        try:
            run_workflow(wid)
            ran.append(wid)
        except Exception:  # noqa: BLE001
            log.exception("workflow %s failed", wid)
    return ran


async def scheduler_loop():
    while True:
        await asyncio.sleep(settings.scheduler_tick_seconds)
        try:
            await asyncio.to_thread(run_due)
        except Exception:  # noqa: BLE001
            log.exception("scheduler tick failed")

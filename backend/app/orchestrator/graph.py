r"""LangGraph orchestrator.

    START -> plan -> agent --(queue not empty)--> agent
                       \--(queue empty)--------> finalize -> END

* plan:     routes the goal to one or more specialist agents (LLM if configured, keyword scoring otherwise)
* agent:    runs the next assignment; agents may delegate to each other mid-run via ctx.ask()
* finalize: collects results, sets task status (awaiting_approval if any human approvals are pending),
            writes an episode to long-term memory and emits events.

Human approval is durable rather than in-memory: sensitive actions become `Approval` rows and the
task parks in `awaiting_approval` (see approvals.decide), so it survives API restarts.
"""
import operator
from typing import Annotated, TypedDict

from langgraph.graph import END, START, StateGraph
from sqlalchemy import func, select

from .. import events, llm, memory
from ..agents import AGENTS, get_agent
from ..agents.context import AgentContext
from ..db import session_scope
from ..models import Approval, Task, utcnow
from .planner import plan_goal


class GState(TypedDict, total=False):
    task_id: int
    goal: str
    forced_agent: str | None
    queue: list[dict]
    results: Annotated[list[dict], operator.add]
    summary: str


def _log(session, task_id: int, kind: str, content: str, data: dict | None = None, agent: str = "orchestrator", to_agent=None):
    AgentContext(session, task_id, agent).log(kind, content, data, to_agent=to_agent)


def plan_node(state: GState) -> dict:
    with session_scope() as s:
        task = s.get(Task, state["task_id"])
        task.status = "running"
        queue = plan_goal(state["goal"], state.get("forced_agent"))
        task.agents = [q["agent"] for q in queue]
        if queue:
            desc = "; ".join(f"{q['agent']}" for q in queue)
            _log(s, task.id, "plan", f"Routing to: {desc}", {"assignments": queue})
            for q in queue:
                _log(s, task.id, "delegate", q["instruction"], to_agent=q["agent"])
        else:
            _log(s, task.id, "plan", "No agent matched this request.")
    events.publish("task_updated", {"task_id": state["task_id"], "status": "running"})
    return {"queue": queue, "results": []}


def agent_node(state: GState) -> dict:
    queue = list(state["queue"])
    item, rest = queue[0], queue[1:]
    result = {"agent": item["agent"], "ok": True, "text": ""}
    try:
        with session_scope() as s:
            reply = get_agent(item["agent"]).run(AgentContext(s, state["task_id"], item["agent"]), item["instruction"])
            result["text"] = reply.text
    except Exception as exc:  # noqa: BLE001 - one failing agent must not sink the task
        result.update(ok=False, text=f"Error: {exc}")
        with session_scope() as s:
            _log(s, state["task_id"], "system", f"{item['agent']} failed: {exc}", agent=item["agent"])
    return {"queue": rest, "results": [result]}


def after_agent(state: GState) -> str:
    return "agent" if state["queue"] else "finalize"


def finalize_node(state: GState) -> dict:
    results = state.get("results", [])
    with session_scope() as s:
        task = s.get(Task, state["task_id"])
        pending = s.scalar(
            select(func.count()).select_from(Approval).where(Approval.task_id == task.id, Approval.status == "pending")
        ) or 0
        if not results:
            body = ("I couldn't route that to an agent. Try mentioning invoices, deals, hiring/leave, or inventory — "
                    "or ask for an 'overview' / 'business report'.")
            task.status = "failed"
        else:
            body = "\n\n".join(f"### {AGENTS[r['agent']].title}\n{r['text']}" for r in results)
            if llm.available():
                brief = llm.complete(
                    "You are the chief of staff of an AI-run company. Write a 2-3 sentence executive summary.",
                    f"Goal: {state['goal']}\n\n{body}",
                )
                if brief:
                    body = f"**Summary:** {brief.strip()}\n\n{body}"
            if all(not r["ok"] for r in results):
                task.status = "failed"
            else:
                task.status = "awaiting_approval" if pending else "completed"
        if pending:
            body += f"\n\n⏳ **{pending} action(s) await human approval.**"
        task.summary = body
        task.updated_at = utcnow()
        _log(s, task.id, "system", f"Task {task.status}" + (f" ({pending} pending approvals)" if pending else ""))
        if task.status != "failed":
            memory.remember(s, f"Task '{task.goal[:120]}' handled by {', '.join(task.agents)} -> {task.status}", agent="shared", kind="episode", task_id=task.id)
        status = task.status
    events.publish("task_updated", {"task_id": state["task_id"], "status": status})
    return {"summary": body}


def build_graph():
    g = StateGraph(GState)
    g.add_node("plan", plan_node)
    g.add_node("agent", agent_node)
    g.add_node("finalize", finalize_node)
    g.add_edge(START, "plan")
    g.add_conditional_edges("plan", after_agent, {"agent": "agent", "finalize": "finalize"})
    g.add_conditional_edges("agent", after_agent, {"agent": "agent", "finalize": "finalize"})
    g.add_edge("finalize", END)
    return g.compile()


_graph = None


def run_task(task_id: int, forced_agent: str | None = None) -> None:
    """Execute a task through the graph (blocking). Safe to call from a background thread."""
    global _graph
    _graph = _graph or build_graph()
    with session_scope() as s:
        task = s.get(Task, task_id)
        goal = task.goal
        forced = forced_agent or (task.agents[0] if task.agents and task.status == "pending" else None)
    try:
        _graph.invoke({"task_id": task_id, "goal": goal, "forced_agent": forced})
    except Exception as exc:  # noqa: BLE001
        with session_scope() as s:
            task = s.get(Task, task_id)
            task.status, task.summary = "failed", f"Orchestrator error: {exc}"
        events.publish("task_updated", {"task_id": task_id, "status": "failed"})


def create_task(session, goal: str, agent: str | None = None, workflow_id: int | None = None) -> Task:
    task = Task(goal=goal.strip(), workflow_id=workflow_id, source="workflow" if workflow_id else "user")
    if agent:
        get_agent(agent)  # validate
        task.agents = [agent]
    session.add(task)
    session.flush()
    events.publish("task_created", {"task_id": task.id})
    return task

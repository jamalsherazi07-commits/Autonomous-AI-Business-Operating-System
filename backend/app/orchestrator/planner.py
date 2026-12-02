import json

from .. import llm
from ..agents import AGENTS

_ALL_TRIGGERS = ("report", "overview", "business review", "status update", "everything", "all agents", "briefing", "daily", "weekly")


def _llm_plan(goal: str) -> list[dict] | None:
    listing = "\n".join(f"- {a.name}: {a.description}" for a in AGENTS.values())
    out = llm.complete(
        "You route business goals to specialist agents. Reply as JSON: "
        '{"assignments":[{"agent":"<name>","instruction":"<what that agent should do>"}]}. '
        "Use only listed agents; use as few as needed.",
        f"Agents:\n{listing}\n\nGoal: {goal}",
        json_mode=True,
    )
    try:
        items = json.loads(out or "{}")["assignments"]
        plan = [{"agent": i["agent"], "instruction": i.get("instruction") or goal} for i in items if i.get("agent") in AGENTS]
        return plan or None
    except Exception:  # noqa: BLE001
        return None


def plan_goal(goal: str, forced_agent: str | None = None) -> list[dict]:
    if forced_agent:
        return [{"agent": forced_agent, "instruction": goal}]
    if llm.available() and (plan := _llm_plan(goal)):
        return plan
    low = goal.lower()
    if any(t in low for t in _ALL_TRIGGERS):
        return [{"agent": a.name, "instruction": "overview status summary"} for a in AGENTS.values()]
    scored = sorted(((a.route_score(goal), a.name) for a in AGENTS.values()), reverse=True)
    return [{"agent": n, "instruction": goal} for sc, n in scored if sc > 0][:3]

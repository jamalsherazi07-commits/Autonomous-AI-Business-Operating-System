from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .. import actions, events, memory, policy
from ..config import settings
from ..models import Approval, TaskStep
from .types import AgentReply


class AgentContext:
    """Everything an agent skill may use: DB, memory, messaging, guarded actions, step logging."""

    def __init__(self, session: Session, task_id: int | None, agent: str, depth: int = 0):
        self.session = session
        self.task_id = task_id
        self.agent = agent
        self.depth = depth

    # -- history -----------------------------------------------------------
    def log(self, kind: str, content: str, data: dict | None = None, to_agent: str | None = None):
        if self.task_id is None:
            return
        seq = (self.session.scalar(select(func.max(TaskStep.seq)).where(TaskStep.task_id == self.task_id)) or 0) + 1
        self.session.add(
            TaskStep(task_id=self.task_id, seq=seq, kind=kind, agent=self.agent, to_agent=to_agent, content=content, data=data or {})
        )
        self.session.flush()
        events.publish("step", {"task_id": self.task_id, "kind": kind, "agent": self.agent, "to_agent": to_agent})

    # -- memory ------------------------------------------------------------
    def recall(self, query: str, k: int = 3):
        return memory.recall(self.session, query, k=k, agent=self.agent)

    def remember(self, content: str, kind: str = "fact", importance: int = 1):
        return memory.remember(self.session, content, agent=self.agent, kind=kind, importance=importance, task_id=self.task_id)

    # -- agent <-> agent communication ------------------------------------
    def ask(self, to_agent: str, instruction: str, skill: str | None = None) -> AgentReply:
        from . import get_agent

        if self.depth + 1 > settings.max_delegation_depth:
            return AgentReply(f"(delegation depth limit reached; {to_agent} not consulted)", {})
        self.log("delegate", instruction, {"skill": skill}, to_agent=to_agent)
        target = get_agent(to_agent)
        reply = target.run(AgentContext(self.session, self.task_id, to_agent, self.depth + 1), instruction, skill=skill)
        child = AgentContext(self.session, self.task_id, to_agent, self.depth + 1)
        child.log("reply", reply.text, reply.data, to_agent=self.agent)
        return reply

    # -- guarded side effects ---------------------------------------------
    def propose(self, action: str, params: dict, summary: str) -> tuple[str, int | None]:
        """Run the action now, or queue it for human approval if policy says it is sensitive.
        Returns (status_line, approval_id|None)."""
        decision = policy.check(action, params)
        if not decision.needs_approval:
            result = actions.execute(self.session, action, params)
            self.log("tool", f"{action}: {result}", {"action": action, "params": params})
            return f"✅ {result}", None
        pending_same = self.session.scalars(
            select(Approval).where(Approval.status == "pending", Approval.action_type == action)
        ).all()
        existing = next((a for a in pending_same if a.params == params), None)
        if existing:  # never queue the same sensitive action twice (JSON compare in Python for Postgres compatibility)
            self.log("approval", f"Approval #{existing.id} already pending: {summary}", {"approval_id": existing.id})
            return f"⏳ {summary} — already awaiting human approval (#{existing.id})", existing.id
        precedent = self.recall(summary, k=1)
        reason = decision.reason + (f" · Precedent: {precedent[0].content}" if precedent else "")
        appr = Approval(
            task_id=self.task_id, agent=self.agent, action_type=action, params=params,
            summary=summary, reason=reason, risk=decision.risk,
        )
        self.session.add(appr)
        self.session.flush()
        self.log("approval", f"Approval #{appr.id} requested: {summary} ({decision.reason})", {"approval_id": appr.id})
        events.publish("approval_requested", {"approval_id": appr.id, "agent": self.agent})
        return f"⏳ {summary} — awaiting human approval (#{appr.id}: {decision.reason})", appr.id

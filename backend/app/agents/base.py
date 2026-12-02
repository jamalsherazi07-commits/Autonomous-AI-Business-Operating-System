import json
import re
from dataclasses import dataclass
from typing import Callable

from .. import llm
from .context import AgentContext
from .types import AgentReply

SkillFn = Callable[[AgentContext, str], AgentReply]


@dataclass
class Skill:
    name: str
    description: str
    keywords: tuple[str, ...]
    fn: SkillFn


class Agent:
    name = ""
    title = ""
    description = ""
    keywords: tuple[str, ...] = ()  # used by the planner to route goals
    skills: list[Skill] = []

    def skill(self, name: str) -> Skill:
        return next(s for s in self.skills if s.name == name)

    @staticmethod
    def _score(text: str, keywords: tuple[str, ...]) -> int:
        low = text.lower()
        return sum((2 if " " in k else 1) for k in keywords if re.search(rf"\b{re.escape(k)}\b", low))

    def route_score(self, text: str) -> int:
        return self._score(text, self.keywords)

    def pick(self, instruction: str) -> Skill:
        if llm.available():
            listing = "\n".join(f"- {s.name}: {s.description}" for s in self.skills)
            out = llm.complete(
                f"You are the {self.title}. Choose the single best skill. Reply as JSON: {{\"skill\": \"<name>\"}}.",
                f"Skills:\n{listing}\n\nInstruction: {instruction}",
                json_mode=True,
            )
            try:
                name = json.loads(out or "{}").get("skill")
                return self.skill(name)
            except Exception:  # noqa: BLE001
                pass
        scored = [(self._score(instruction, s.keywords), i, s) for i, s in enumerate(self.skills)]
        best = max(scored, key=lambda t: (t[0], -t[1]))
        return best[2] if best[0] > 0 else self.skill("overview")

    def run(self, ctx: AgentContext, instruction: str, skill: str | None = None) -> AgentReply:
        for m in ctx.recall(instruction, k=2):
            ctx.log("memory", f"Recalled: {m.content}", {"memory_id": m.id})
        chosen = self.skill(skill) if skill else self.pick(instruction)
        ctx.log("tool", f"Using skill '{chosen.name}'", {"skill": chosen.name})
        reply = chosen.fn(ctx, instruction)
        ctx.log("result", reply.text, reply.data)
        return reply

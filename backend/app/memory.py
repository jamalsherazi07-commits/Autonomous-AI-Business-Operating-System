"""Long-term memory: durable facts, episodes and human decisions, recalled by relevance + recency."""
import re

from sqlalchemy import select
from sqlalchemy.orm import Session

from .models import Memory

_STOP = set(
    "the a an and or of to for in on at with by from is are was were be this that it as we our your "
    "please can could should would about all any new check run do does did has have had".split()
)


def _tokens(text: str) -> set[str]:
    return {t for t in re.findall(r"[a-z0-9]+", text.lower()) if t not in _STOP and len(t) > 2}


def remember(
    session: Session,
    content: str,
    agent: str = "shared",
    kind: str = "fact",
    importance: int = 1,
    task_id: int | None = None,
) -> Memory:
    mem = Memory(agent=agent, kind=kind, content=content, importance=importance, task_id=task_id)
    session.add(mem)
    session.flush()
    return mem


def recall(session: Session, query: str, k: int = 3, agent: str | None = None) -> list[Memory]:
    q = _tokens(query)
    if not q:
        return []
    rows = session.scalars(select(Memory).order_by(Memory.id.desc()).limit(500)).all()
    scored: list[tuple[float, Memory]] = []
    for idx, m in enumerate(rows):  # rows are newest-first
        if agent and m.agent not in (agent, "shared"):
            continue
        overlap = len(q & _tokens(m.content))
        if overlap:
            recency = 1.0 - idx / (len(rows) + 1)  # 0..1
            scored.append((overlap * (1 + 0.25 * m.importance) + 0.3 * recency, m))
    scored.sort(key=lambda x: x[0], reverse=True)
    return [m for _, m in scored[:k]]

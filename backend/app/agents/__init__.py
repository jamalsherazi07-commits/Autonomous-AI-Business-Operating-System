from .base import Agent
from .finance import FinanceAgent
from .hr import HRAgent
from .operations import OperationsAgent
from .sales import SalesAgent

AGENTS: dict[str, Agent] = {a.name: a for a in (FinanceAgent(), SalesAgent(), HRAgent(), OperationsAgent())}


def get_agent(name: str) -> Agent:
    if name not in AGENTS:
        raise KeyError(f"Unknown agent '{name}'")
    return AGENTS[name]

from dataclasses import dataclass, field


@dataclass
class AgentReply:
    text: str
    data: dict = field(default_factory=dict)

from dataclasses import dataclass, field
import uuid

from models import CandidateEntity

@dataclass
class Session:
    run_id: str = field(default_factory=lambda: uuid.uuid4().hex)
    trace_path: str | None = None
    messages: list = field(default_factory=list)
    candidates: list[CandidateEntity] = field(default_factory=list)
    confirmed_lei: str | None = None
    agent: str = "main"

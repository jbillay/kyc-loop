from dataclasses import dataclass, field
import uuid

from models import CandidateEntity, EntityDetails, GroupScreeningResult, RiskAssessment

@dataclass
class Session:
    run_id: str = field(default_factory=lambda: uuid.uuid4().hex)
    trace_path: str | None = None
    messages: list = field(default_factory=list)
    candidates: list[CandidateEntity] = field(default_factory=list)
    confirmed_lei: str | None = None
    agent: str = "main"
    entity_details: EntityDetails | None = None
    screening: GroupScreeningResult | None = None
    media_report: dict | None = None
    risk: RiskAssessment | None = None
    def set_confirmed_lei(self, lei: str | None) -> None:
        if not lei or lei != self.confirmed_lei:
            self.entity_details = None
            self.screening = None
            self.media_report = None
            self.risk = None
        self.confirmed_lei = lei

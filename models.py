from dataclasses import dataclass, field

@dataclass
class CandidateEntity:
    lei: str
    legal_name: str
    country: str | None
    city: str | None
    status: str | None        # entity.status (ACTIVE...)
    lei_status: str | None    # registration.status (ISSUED, LAPSED...)

@dataclass
class SearchResult:
    candidates: list[CandidateEntity]
    failed_lookups: int

@dataclass
class Address:
    lines: list[str]
    city: str | None
    region: str | None
    country: str | None
    postal_code: str | None

@dataclass
class LegalIdentity:
    legal_form_id: str | None
    category: str | None
    jurisdiction: str | None
    registry_id: str | None
    registered_as: str | None
    creation_date: str | None

@dataclass
class ReportingException:
    category: str | None
    reason: str | None
    reference: str | None
    valid_from: str | None
    valid_to: str | None

@dataclass
class EntityNode:
    lei: str
    legal_name: str
    country: str| None
    city: str | None
    status: str | None
    lei_status: str | None
    legal_form_id: str | None
    direct_parent_lei: str | None
    parent_exception: ReportingException | None

@dataclass
class ParentLink:
    node: EntityNode | None
    exception: ReportingException | None
    failed_lookups: bool = False

@dataclass
class ChildrenLinks:
    nodes: list[EntityNode] = field(default_factory=list)
    direct_children_total: int = 0
    truncated: bool = False
    failed_lookups: bool = False

@dataclass
class EntityDetails:
    lei: str
    legal_name: str
    direct_parent: ParentLink
    ultimate_parent: ParentLink
    children: ChildrenLinks
    status: str | None
    lei_status: str | None
    legal_address: Address | None
    headquarters_address: Address | None
    identity: LegalIdentity | None
    structure_complete: bool = False

@dataclass
class SanctionsHit:
    listed_name: str
    score: float
    entry_id: str
    sources: list[str]
    programs: list[str]
    evidences: list[str]

@dataclass
class SanctionsResult:
    query: str
    status: str
    hits: list[SanctionsHit] = field(default_factory=list)

@dataclass
class GroupScreeningResult:
    global_status: str
    coverage_complete: bool
    sanctions_results: list[SanctionsResult] = field(default_factory=list)

@dataclass
class WebArticle:
    title: str
    url: str
    content: str | None
    score: float | None
    published_date: str | None

@dataclass
class WebSearchResult:
    query: str
    status: str
    articles: list[WebArticle] = field(default_factory=list)
    error: str | None = None

@dataclass
class AgentSpec:
    schemas: list      # what the model sees
    functions: dict    # what can be executed
    max_turns: int
    delegates: set = field(default_factory=set)

@dataclass
class AgentResult:
    content: str | None
    error: str | None = None

@dataclass
class SessionMessage:
    message: str | None
    error: bool = False

@dataclass
class RiskFactor:
    name: str
    score: int
    weight: int

@dataclass
class RiskAssessment:
    level: str
    score: float | None
    factors: list[RiskFactor]
    triggers: list[str]
    warnings: list[str]
    missing: list[str]

@dataclass
class InvestigationRecord:
    lei: str
    legal_name: str
    date: str
    level: str
    score: float | None
    triggers: list[str]
    missing: list[str]
    decision: str | None = None
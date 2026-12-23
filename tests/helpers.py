import json
from types import SimpleNamespace
from pathlib import Path
from models import Address, EntityDetails, EntityNode, GroupScreeningResult, ParentLink, ChildrenLinks, ReportingException
from session import Session

def fake_response(status, body=None):
    def json():
        if body is None:
            raise ValueError("no json")
        return body
    return SimpleNamespace(status_code=status, json=json)

def fuzzy_body(*items):
    """items : liste de (lei, nom). lei=None -> suggestion sans entité."""
    data = []
    for lei, name in items:
        item = {"type": "fuzzycompletions", "attributes": {"value": name}}
        if lei:
            item["relationships"] = {"lei-records": {"data": {"type": "lei-records", "id": lei}}}
        data.append(item)
    return {"data": data}

def record_body(lei, name, country="XX", city="Ville", status="ACTIVE", lei_status="ISSUED"):
    return {"data": {"attributes": {
        "lei": lei,
        "entity": {"legalName": {"name": name},
                   "legalAddress": {"country": country, "city": city},
                   "status": status},
        "registration": {"status": lei_status}}}}

def load_fixture(name):
    path = Path(__file__).parent / "fixtures" / name
    return json.loads(path.read_text(encoding="utf-8"))

class FakeLLM:
    def __init__(self, responses):
        self.responses = responses
        self.chat = SimpleNamespace(completions=SimpleNamespace(create=self._create))
    def _create(self, **kwargs):
        item = self.responses.pop(0)
        if isinstance(item, Exception):
            raise item
        return item

def llm_response(content=None, tool_calls=None, prompt_tokens=0, completion_tokens=0):
    usage = SimpleNamespace(prompt_tokens=prompt_tokens, completion_tokens=completion_tokens)
    message = SimpleNamespace(content=content, tool_calls=tool_calls)
    return SimpleNamespace(choices=[SimpleNamespace(message=message)], usage=usage)

def tool_call(call_id, name, arguments: dict):
    function = SimpleNamespace(name=name, arguments=json.dumps(arguments))
    return SimpleNamespace(id=call_id, function=function)

def tool_messages(session):
    return [m for m in session.messages if isinstance(m, dict) and m["role"] == "tool"]

def make_details(direct, ultimate, children):
    return EntityDetails(
        lei="TEST0000000000000002", legal_name="Test Ltd",
        direct_parent=direct, ultimate_parent=ultimate, children=children,
        status=None, lei_status=None,
        legal_address=None, headquarters_address=None, identity=None,
    )

def make_exception(reason):
    return ReportingException(category="DIRECT_ACCOUNTING_CONSOLIDATION_PARENT", reason=reason,
                              reference=None, valid_from=None, valid_to=None)

def make_entity():
    return EntityNode(lei="TEST0000000000000001", legal_name="Parent Ltd", country="GB", city="London",
                  status="ACTIVE", lei_status="ISSUED", legal_form_id=None,
                  direct_parent_lei=None, parent_exception=None)

def make_finding(severity, confirmed, outcome):
    return {"severity": severity, "confirmed": confirmed, "outcome": outcome}

def make_report(*findings, status="completed"):
    return {"status": status, "findings": list(findings)}

def make_complete_session():
    session = Session()
    session.entity_details = make_details(
        direct=ParentLink(node=make_entity(), exception=None),
        ultimate=ParentLink(node=make_entity(), exception=None),
        children=ChildrenLinks(),
    )
    session.screening = GroupScreeningResult(global_status="clear", coverage_complete=True)
    session.media_report = make_report()
    return session

def make_address(country):
    return Address(lines=[], city=None, region=None, country=country, postal_code=None)

def make_details_with_countries(legal, headquarters):
    details = make_details(direct=None, ultimate=None, children=ChildrenLinks())
    details.legal_address = make_address(legal) if legal else None
    details.headquarters_address = make_address(headquarters) if headquarters else None
    return details
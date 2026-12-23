import config
from models import CandidateEntity, ChildrenLinks, GroupScreeningResult, InvestigationRecord, ParentLink
from session import Session
from tests.helpers import make_complete_session, make_details
from tool_execution import confirm_entity, get_tool_result
from tools.memory_store import save_investigation
from tools.risk_score import risk_score

def test_each_session_has_its_own_run_id():
    a = Session()
    b = Session()
    assert a.run_id != b.run_id

def test_set_confirmed_lei_when_changing():
    a = Session()
    a.confirmed_lei = "XXXX"
    a.entity_details = {}
    a.risk = {}
    a.media_report = {}
    a.screening = {}
    a.set_confirmed_lei("YYYY")
    assert a.confirmed_lei == "YYYY"
    assert a.entity_details is None
    assert a.risk is None
    assert a.media_report is None
    assert a.screening is None

def test_set_confirmed_lei_when_remain():
    a = Session()
    a.confirmed_lei = "XXXX"
    a.entity_details = {}
    a.risk = {}
    a.media_report = {}
    a.screening = {}
    a.set_confirmed_lei("XXXX")
    assert a.confirmed_lei == "XXXX"
    assert a.entity_details == {}
    assert a.risk == {}
    assert a.media_report == {}
    assert a.screening == {}

def test_set_confirmed_lei_when_none():
    a = Session()
    a.confirmed_lei = "XXXX"
    a.entity_details = {}
    a.risk = {}
    a.media_report = {}
    a.screening = {}
    a.set_confirmed_lei(None)
    assert a.confirmed_lei is None
    assert a.entity_details is None
    assert a.risk is None
    assert a.media_report is None
    assert a.screening is None

def test_entity_details_stored_in_session():
    details = make_details(
        direct=ParentLink(node=None, exception=None, failed_lookups=True),
        ultimate=ParentLink(node=None, exception=None, failed_lookups=True),
        children=ChildrenLinks(failed_lookups=True),
    )
    session = Session()
    functions = {"get_entity_details": lambda **kwargs: details}
    get_tool_result(session, "get_entity_details", {"lei": "X"}, functions)
    assert session.entity_details is details

def test_group_screening_stored_in_session():
    result = GroupScreeningResult(global_status="possible_match", coverage_complete=True)
    session = Session()
    functions = {"screen_group": lambda **kwargs: result}
    get_tool_result(session, "screen_group", {"lei": "X"}, functions)
    assert session.screening is result

def test_risk_score_result_is_stored_in_session():
    session = make_complete_session()
    functions = {"risk_score": risk_score}
    get_tool_result(session, "risk_score", {"session": session}, functions)
    assert session.risk is not None
    assert session.risk.missing == []

def test_new_screening_clears_the_previous_risk():
    session = make_complete_session()
    session.risk = "old assessment"
    new_screening = GroupScreeningResult(global_status="possible_match", coverage_complete=True)
    functions = {"screen_group": lambda lei: new_screening}

    get_tool_result(session, "screen_group", {"lei": "X"}, functions)

    assert session.screening == new_screening
    assert session.risk is None

def test_confirmation_shows_previous_investigations(tmp_path, monkeypatch):
    path = tmp_path / "investigations.json"
    monkeypatch.setattr(config, "MEMORY_PATH", str(path))
    lei = "TEST0000000000000002"
    save_investigation(InvestigationRecord(
        lei=lei, legal_name="Test Ltd", date="2026-09-20",
        level="High", score=70.0, triggers=["T2"], missing=[],
    ), path)
    candidate = CandidateEntity(lei=lei, legal_name="Test Ltd", country="DE",
                                city="Hamburg", status="ACTIVE", lei_status="ISSUED")
    session = Session(candidates=[candidate])

    (text, is_error) = confirm_entity(session, lambda need: lei)

    assert is_error is False
    assert f"User confirmed LEI: {lei}" in text
    assert "2026-09-20: level High" in text

def test_confirmation_survives_a_damaged_history(tmp_path, monkeypatch):
    path = tmp_path / "investigations.json"
    path.write_text('[{"lei": "TEST00', encoding="utf-8")
    monkeypatch.setattr(config, "MEMORY_PATH", str(path))
    lei = "TEST0000000000000002"
    candidate = CandidateEntity(lei=lei, legal_name="Test Ltd", country="DE",
                                city="Hamburg", status="ACTIVE", lei_status="ISSUED")
    session = Session(candidates=[candidate])

    (text, is_error) = confirm_entity(session, lambda need: lei)

    assert is_error is False
    assert session.confirmed_lei == lei
    assert "could not be read" in text
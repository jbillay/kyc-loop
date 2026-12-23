from datetime import date
from models import EntityDetails, EntityNode, ParentLink, ReportingException, ChildrenLinks, RiskAssessment, RiskFactor
from session import Session
from tests.helpers import make_complete_session, make_details, make_details_with_countries, make_entity, make_exception, make_finding, make_report
from tools.risk_score import age_score, complexity_score, compute_risk, country_risk_score, entity_country_score, media_score, legal_form_score, parent_opacity_score, group_size_score, risk_score, risk_triggers, weighted_score, risk_level, final_level, missing_signals, load_risk_tables
import pytest

@pytest.mark.parametrize("creation_date, score", [
    ("2014-07-31T00:00:00Z", 0),
    ("2022-07-31T00:00:00Z", 20),
    ("2025-07-31T00:00:00Z", 60),
    ("2026-11-30T00:00:00Z", 100),
])
def test_age_note_correct_range(creation_date, score):
    today = date(2026, 12, 16)
    (note, warning) = age_score(creation_date, today)
    assert note == score
    assert warning is None


def test_age_note_missing_date():
    today = date(2026, 12, 16)
    (note, warning) = age_score(None, today)
    assert note == 50
    assert "Warning" in warning

def test_age_note_in_future():
    today = date(2026, 12, 16)
    (note, warning) = age_score("2034-07-31T00:00:00Z", today)
    assert note == 50
    assert "Warning" in warning

def test_age_note_wrong_date():
    today = date(2026, 12, 16)
    (note, warning) = age_score("wrong date format", today)
    assert note == 50
    assert "Warning" in warning

country_risk_test_table = {
    "source": "FATF black and grey lists",
    "list_date": "2026-10-30",
    "black": ["KP", "IR"],
    "grey": ["AO", "BO"],
    "scores": {"black": 100, "grey": 70, "other": 0, "unknown": 50}
}

@pytest.mark.parametrize("country, expected_score, warning_message", [
    ("FR", 0, None),
    ("ao", 70, "grey list"),
    ("BO", 70, "grey list"),
    ("KP", 100, "black list"),
])
def test_contry_risk_score(country, expected_score, warning_message):
    (score, warning) = country_risk_score(country, country_risk_test_table)
    assert score == expected_score
    if warning_message:
        assert warning_message in warning
        assert country.upper() in warning
    else:
        assert warning is None

@pytest.mark.parametrize("country, expected_score", [
    ("", 50),
    (None, 50),
])
def test_contry_risk_score_empty_country(country, expected_score):
    (score, warning) = country_risk_score(country, country_risk_test_table)
    assert score == expected_score
    assert "Warning" in warning

def test_country_risk_score_uses_table_scores():
    table = {**country_risk_test_table, "scores": {"black": 90, "grey": 40, "other": 5, "unknown": 55}}
    (score, warning) = country_risk_score("KP", table)
    assert score == 90
    assert "black list" in warning
    assert "KP" in warning

media_risk_table = {
  "source": "docs/risk_model.md, adverse media matrix",
  "scores": {
    "high":   {"confirmed": 100, "unconfirmed": 50},
    "medium": {"confirmed": 60,  "unconfirmed": 30},
    "low":    {"confirmed": 25,  "unconfirmed": 10}
  },
  "no_findings": 0,
  "unknown_severity": "medium"
}

@pytest.mark.parametrize("findings, expected", [
    ([make_finding("high", True, "convicted")], 100),
    ([make_finding("high", True, "acquitted")], 50),
    ([make_finding("high", False, "ongoing")], 50),
    ([make_finding("low", True, "settled"), make_finding("medium", True, "ongoing")], 60),
    ([], 0),
])
def test_media_score(findings, expected):
    score, warnings = media_score(make_report(*findings), media_risk_table)
    assert score == expected
    assert warnings == []

def test_media_score_unknown_severity_confirmed():
    score, warnings = media_score(make_report(make_finding("critical", True, "convicted")), media_risk_table)
    assert score == 60
    assert len(warnings) == 1

def test_media_score_unknown_severity_unconfirmed():
    score, warnings = media_score(make_report(make_finding("critical", False, "ongoing")), media_risk_table)
    assert score == 30
    assert len(warnings) == 1

legal_form_risk_test_table = {"scores": {"GENERAL": 0, "INTERNATIONAL_ORGANIZATION": 20, "FUND": 60}, "unknown": 50}

@pytest.mark.parametrize("category, expected_score", [
    ("GENERAL", 0),
    ("INTERNATIONAL_ORGANIZATION", 20),
    ("FUND", 60),
])
def test_legal_form_score(category, expected_score):
    (score, warning) = legal_form_score(category, legal_form_risk_test_table)
    assert score == expected_score
    assert warning is None

@pytest.mark.parametrize("category, warning_check", [
    ("TRUST", "TRUST"),
    (None, "missing"),
    ("", "missing"),
])
def test_legal_form_with_error(category, warning_check):
    score, warning = legal_form_score(category, legal_form_risk_test_table)
    assert score == 50
    assert warning_check in warning

def test_legal_form_score_uses_table_scores():
    table = {"scores": {"FUND": 55}, "unknown": 45}
    assert legal_form_score("FUND", table) == (55, None)

def test_legal_form_score_incomplete_table():
    with pytest.raises(KeyError):
        legal_form_score(None, {"scores": {"FUND": 55}})

legal_complexity_risk_test_table = {
    "exception_scores": {
        "NO_KNOWN_PERSON": 20,
        "NO_LEI": 50,
        "DISCOLSURE_DETRIMENTAL": 80,
        "NATURAL_PERSONS": 60
    },
    "known_parent": 0,
    "unknown": 50,
    "group_size": {
        "threshold": 25,
        "small": 0,
        "large": 60
    }
}

def test_parent_opacity_known_parent():
    node = make_entity()
    link = ParentLink(node=node, exception=None)
    (score, warning) = parent_opacity_score(link, legal_complexity_risk_test_table)
    assert score == 0
    assert warning is None

@pytest.mark.parametrize("link, expected_score, warning_check", [
    (ParentLink(node=None, exception=None, failed_lookups=True), 50, "Warning"),
    (ParentLink(node=None, exception=make_exception("NO_KNOWN_PERSON")), 20, None),
    (ParentLink(node=None, exception=make_exception("NO_LEI")), 50, None),
    (ParentLink(node=None, exception=make_exception("TOTO")), 50, "TOTO"),
    (ParentLink(node=None, exception=make_exception("NO_KNOWN_PERSON"), failed_lookups=True), 50, "Warning"),
    (ParentLink(node=None, exception=None), 50, "no parent"),
    (ParentLink(node=None, exception=make_exception("DISCOLSURE_DETRIMENTAL")), 80, None),
    (ParentLink(node=None, exception=make_exception(None)), 50, "reason"),
])
def test_parent_opacity_other_cases(link, expected_score, warning_check):
    (score, warning) = parent_opacity_score(link, legal_complexity_risk_test_table)
    assert score == expected_score
    if warning_check is None:
        assert warning is None
    else:
        assert warning_check in warning

def test_parent_opacity_uses_table_scores():
    node = make_entity()
    table = {**legal_complexity_risk_test_table, "unknown": 45, "known_parent": 5}
    assert parent_opacity_score(ParentLink(node=None, exception=None, failed_lookups=True), table)[0] == 45
    assert parent_opacity_score(ParentLink(node=None, exception=None), table)[0] == 45
    assert parent_opacity_score(ParentLink(node=None, exception=make_exception(None)), table)[0] == 45
    assert parent_opacity_score(ParentLink(node=None, exception=make_exception("TOTO")), table)[0] == 45
    assert parent_opacity_score(ParentLink(node=node, exception=None), table)[0] == 5

@pytest.mark.parametrize("group_size, truncated, failed_lookups, expected_score, warning_check", [
    (0, False, False, 0, None),
    (25, False, False, 0, None),
    (26, False, False, 60, None),
    (0, False, True, 50, "failed"),
    (30, False, True, 50, "failed"),
])
def test_group_size_complexity_score(group_size, truncated, failed_lookups, expected_score, warning_check):
    node = make_entity()
    child = ChildrenLinks([node], group_size, truncated, failed_lookups)
    (score, warning) = group_size_score(child, legal_complexity_risk_test_table)
    assert score == expected_score
    if warning_check is None:
        assert warning is None
    else:
        assert warning_check in warning

def test_group_size_complexity_table_scores():
    node = make_entity()
    table = {**legal_complexity_risk_test_table,
         "unknown": 45,
         "group_size": {"threshold": 10, "small": 5, "large": 30}}
    assert group_size_score(ChildrenLinks(nodes=[node], direct_children_total=3, truncated=False, failed_lookups=False), table)[0] == 5
    assert group_size_score(ChildrenLinks(nodes=[node], direct_children_total=10, truncated=False, failed_lookups=False), table)[0] == 5
    assert group_size_score(ChildrenLinks(nodes=[node], direct_children_total=100, truncated=False, failed_lookups=False), table)[0] == 30
    assert group_size_score(ChildrenLinks(direct_children_total=3, failed_lookups=True), table)[0] == 45

def test_complexity_score_takes_the_max():
    details = make_details(
        direct=ParentLink(node=make_entity(), exception=None),
        ultimate=ParentLink(node=None, exception=make_exception("NATURAL_PERSONS")),
        children=ChildrenLinks(failed_lookups=True),
    )
    (score, warnings) = complexity_score(details, legal_complexity_risk_test_table)
    assert score == 60
    assert len(warnings) == 1

def test_complexity_score_parent_known():
    details = make_details(
        direct=ParentLink(node=make_entity(), exception=None),
        ultimate=ParentLink(node=make_entity(), exception=None),
        children=ChildrenLinks(nodes=[make_entity()], direct_children_total=3, truncated=False, failed_lookups=False),
    )
    (score, warnings) = complexity_score(details, legal_complexity_risk_test_table)
    assert score == 0
    assert len(warnings) == 0

def test_complexity_score_parent_failed():
    details = make_details(
        direct=ParentLink(node=make_entity(), exception=None),
        ultimate=ParentLink(node=None, exception=None, failed_lookups=True),
        children=ChildrenLinks(nodes=[make_entity()], direct_children_total=3, truncated=False, failed_lookups=False),
    )
    (score, warnings) = complexity_score(details, legal_complexity_risk_test_table)
    assert score == 50
    assert len(warnings) == 1
    assert "Warning" in warnings[0]

def test_complexity_score_all_failed():
    details = make_details(
        direct=ParentLink(node=None, exception=None, failed_lookups=True),
        ultimate=ParentLink(node=None, exception=None, failed_lookups=True),
        children=ChildrenLinks(failed_lookups=True),
    )
    (score, warnings) = complexity_score(details, legal_complexity_risk_test_table)
    assert score == 50
    assert len(warnings) == 3

risk_weights_test_table = {
    "weights": {"country": 35, "media": 25, "legal_form": 15, "complexity": 15, "age": 10},
    "levels": {"medium": 35, "high": 65}
}

def test_weighted_score_normal_path():
    scores = {"country": 70, "media": 30, "legal_form": 0, "complexity": 60, "age": 20}
    final_score = weighted_score(scores, risk_weights_test_table["weights"])
    assert final_score == 43

def test_weighted_score_missing_score():
    scores = {"country": 70, "media": 30, "complexity": 60, "age": 20}
    with pytest.raises(KeyError):
        weighted_score(scores, risk_weights_test_table["weights"])    

@pytest.mark.parametrize("score, risk_level_value", [
    (0, "Low"),
    (34, "Low"),
    (35, "Medium"),
    (64.5, "Medium"),
    (65, "High"),
    (100, "High"),
])
def test_risk_level_normal_path(score, risk_level_value):
    final_risk_level = risk_level(score, risk_weights_test_table["levels"])
    assert final_risk_level == risk_level_value

@pytest.mark.parametrize("entity_status, sanctions, media_report, expected", [
    ("ACTIVE", "no_match", make_report(), []),
    (None, "no_match", make_report(), ["T1"]),
    ("INACTIVE", "no_match", make_report(), ["T1"]),
    ("ACTIVE", "possible_match", make_report(), ["T2"]),
    ("ACTIVE", "no_match", make_report(make_finding("high", True, "ongoing")), ["T3"]),
    ("ACTIVE", "no_match", make_report(make_finding("high", True, "acquitted")), []),
    ("ACTIVE", "no_match", make_report(make_finding("high", False, "ongoing")), []),
    ("ACTIVE", "no_match", make_report(make_finding("medium", True, "ongoing")), []),
    ("INACTIVE", "possible_match", make_report(make_finding("high", True, "ongoing")), ["T1", "T2", "T3"]),
])
def test_risk_triggers(entity_status, sanctions, media_report, expected):
    session = make_complete_session()
    session.entity_details.status = entity_status
    session.screening.global_status = sanctions
    session.media_report = media_report
    assert risk_triggers(session) == expected

def test_risk_triggers_keeps_t2_when_media_is_missing():
    session = make_complete_session()
    session.entity_details.status = "ACTIVE"
    session.screening.global_status = "possible_match"
    session.media_report = None
    assert risk_triggers(session) == ["T2"]

def test_risk_triggers_keeps_t2_when_media_failed():
    session = make_complete_session()
    session.entity_details.status = "ACTIVE"
    session.screening.global_status = "possible_match"
    session.media_report = {"status": "failed"}
    assert risk_triggers(session) == ["T2"]

def test_risk_triggers_without_entity_details():
    session = make_complete_session()
    session.entity_details = None
    assert risk_triggers(session) == []

@pytest.mark.parametrize("level, triggers, sanctions, media, expected_level, has_warning", [
    ("Low", [], "clear", "completed", "Low", False),
    ("Low", ["T1"], "clear", "completed", "High", False),
    ("Low", [], "partial", "completed", "Medium", True),
    ("Medium", [], "clear", "partial", "High", True),
    ("High", [], "partial", "partial", "High", True),
    ("Low", ["T1"], "failed", "completed", "not_computable", False),
    ("Low", [], "clear", "failed", "not_computable", False),
    ("Low", [], "partial", "failed", "not_computable", False),
])
def test_final_level(level, triggers, sanctions, media, expected_level, has_warning):
    (result, warning) = final_level(level, triggers, sanctions, media)
    assert result == expected_level
    if has_warning:
        assert "Warning" in warning
    else:
        assert warning is None


def test_missing_signals_failed_screening():
    session = make_complete_session()
    session.screening.global_status = "failed"
    assert missing_signals(session) == ["sanctions"]

def test_missing_signals_no_screening():
    session = make_complete_session()
    session.screening = None
    assert missing_signals(session) == ["sanctions"]

def test_missing_signals_nothing_missing():
    session = make_complete_session()
    assert missing_signals(session) == []

def test_missing_signals_no_entity_details():
    session = make_complete_session()
    session.entity_details = None
    assert missing_signals(session) == ["entity_details"]

def test_missing_signals_no_media_report():
    session = make_complete_session()
    session.media_report = None
    assert missing_signals(session) == ["adverse_media"]

def test_missing_signals_failed_media_report():
    session = make_complete_session()
    session.media_report['status'] = "failed"
    assert missing_signals(session) == ["adverse_media"]

def test_missing_signals_session_empty():
    session = Session()
    assert missing_signals(session) == ["adverse_media",  "sanctions", "entity_details"]

def test_load_risk_files():
    lists = load_risk_tables()
    assert lists["country"]
    assert lists["media"]
    assert lists["legal_form"]
    assert lists["complexity"]
    assert lists["risk_weights"]

def test_load_risk_files_sum_weights():
    lists = load_risk_tables()
    assert sum(lists["risk_weights"]["weights"].values()) == 100

@pytest.mark.parametrize("legal, headquarters, expected_score, expected_warnings", [
    ("FR", "FR", 0, 0),
    ("FR", "KP", 100, 1),
    ("KP", "FR", 100, 1),
    (None, "FR", 50, 1),
    (None, None, 50, 2),
    ("BO", "KP", 100, 2),
    ("KP", "BO", 100, 2),
    ("FR", "BO", 70, 1),
    ("KP", "KP", 100, 2)
])
def test_entity_country_score(legal, headquarters, expected_score, expected_warnings):
    details = make_details_with_countries(legal, headquarters)
    (score, warnings) = entity_country_score(details, country_risk_test_table)
    assert score == expected_score
    assert len(warnings) == expected_warnings
    assert all("Warning" in warning for warning in warnings)

def test_compute_risk_not_computable_keeps_triggers():
    session = make_complete_session()
    session.entity_details.status = "ACTIVE"
    session.screening.global_status = "possible_match"
    session.media_report = None
    result = compute_risk(session, load_risk_tables(), date(2026, 12, 16))
    assert result.level == "not_computable"
    assert result.score is None
    assert result.factors == []
    assert result.triggers == ["T2"]
    assert result.missing == ["adverse_media"]

def test_compute_risk_complete_session():
    session = make_complete_session()
    session.entity_details.status = "ACTIVE"
    result = compute_risk(session, load_risk_tables(), date(2026, 12, 16))
    assert result.missing == []
    assert result.triggers == []
    assert result.score is not None
    assert len(result.warnings) == 3
    assert len(result.factors) == 5
    assert result.factors[0] == RiskFactor(name="country", score=50, weight=35)

@pytest.mark.parametrize("sanctions, media_status, expected_level", [
    ("clear", "completed", "Low"),
    ("possible_match", "completed", "High"),
    ("partial", "completed", "Medium"),
    ("possible_match", "partial", "High"),
])
def test_compute_risk_level(sanctions, media_status, expected_level):
    session = make_complete_session()
    session.entity_details.status = "ACTIVE"
    session.screening.global_status = sanctions
    session.media_report = make_report(status=media_status)
    result = compute_risk(session, load_risk_tables(), date(2026, 12, 16))
    assert result.level == expected_level

def test_risk_score_tool_returns_an_assessment():
    session = make_complete_session()
    session.entity_details.status = "ACTIVE"
    result = risk_score(session)
    assert isinstance(result, RiskAssessment)
    assert result.level == "Low"
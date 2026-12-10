from models import ChildrenLinks, EntityDetails, EntityNode, ParentLink
from tools.gleif_client import GleifError
from tools.group_screening import aggregate_status, names_to_screen, screen_group
import pytest
import config

def node(lei, name):
    return EntityNode(lei, name, None, None, None, None, None, None, None)


def test_names_to_screen_covers_entity_parents_and_children():
    details = EntityDetails(
        lei="L1", legal_name="Alpha",
        direct_parent=ParentLink(node=node("L2", "Parent"), exception=None),
        ultimate_parent=ParentLink(node=node("L2", "Parent"), exception=None),
        children=ChildrenLinks(nodes=[node("L3", "Child")]),
        status=None, lei_status=None, legal_address=None,
        headquarters_address=None, identity=None,
    )
    assert names_to_screen(details) == {"L1": "Alpha", "L2": "Parent", "L3": "Child"}

@pytest.mark.parametrize("statuses, complete, expected", [
    (["clear", "possible_match"], True, "possible_match"),
    (["clear", "clear"], True, "clear"),
    (["clear", "failed"], True, "failed"),
    (["failed", "possible_match"], True, "possible_match"),
    (["failed", "failed"], True, "failed"),
    ([], True, "failed"),
    (["clear", "clear"], False, "partial"),
    (["clear", "possible_match"], False, "possible_match"),
    (["clear", "failed"], False, "failed"),
    (["failed", "possible_match"], False, "possible_match"),
    (["failed", "failed"], False, "failed")])

def test_aggregate_status(statuses, complete, expected):
    assert aggregate_status(statuses, complete) == expected

def test_screen_group_flags_a_listed_subsidiary(monkeypatch):
    monkeypatch.setattr(config, "SANCTIONS_INDEX_PATH", "tests/fixtures/sanctions_index.json")
    details = EntityDetails(
        lei="L1", legal_name="Blue River Bakery",
        direct_parent=ParentLink(node=None, exception=None),
        ultimate_parent=ParentLink(node=None, exception=None),
        children=ChildrenLinks(nodes=[node("L3", "ATC Holdings")]),
        status=None, lei_status=None, legal_address=None,
        headquarters_address=None, identity=None,
        structure_complete=True,
    )
    monkeypatch.setattr("tools.group_screening.get_entity_details", lambda lei: details)
    result = screen_group("L1")
    assert result.global_status == "possible_match"
    assert len(result.sanctions_results) == 2

def failing_details(lei):
    raise GleifError("GLEIF down")

def test_screen_group_failed_entity_details(monkeypatch):
    monkeypatch.setattr("tools.group_screening.get_entity_details", failing_details)
    result = screen_group("L1")
    assert result.global_status == "failed"
    assert len(result.sanctions_results) == 0

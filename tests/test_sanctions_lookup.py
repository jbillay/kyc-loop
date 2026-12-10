import config
from tools.sanctions_lookup import sanctions_lookup

def test_same_name_different_case_is_possible_match(monkeypatch):
    monkeypatch.setattr(config, "SANCTIONS_INDEX_PATH", "tests/fixtures/sanctions_index.json")
    result = sanctions_lookup("ALPHA TRADING COMPANY LLC")
    assert result.status == "possible_match"
    assert len(result.hits) == 1
    assert result.hits[0].entry_id == "TEST-1"
    assert result.hits[0].score == 1.0
    assert result.hits[0].listed_name == "Alpha Trading Company LLC"
    assert result.hits[0].sources == ["test_list"]
    assert result.hits[0].programs == ["TEST-PROG"]
    assert result.hits[0].evidences == ["https://example.org/TEST-1"]

def test_failed_loading_index(monkeypatch):
    monkeypatch.setattr(config, "SANCTIONS_INDEX_PATH", "XXX")
    result = sanctions_lookup("ALPHA TRADING COMPANY LLC")
    assert result.status == "failed"
    assert len(result.hits) == 0

def test_clear_result(monkeypatch):
    monkeypatch.setattr(config, "SANCTIONS_INDEX_PATH", "tests/fixtures/sanctions_index.json")
    result = sanctions_lookup("NONEXISTENT COMPANY")
    assert result.status == "clear"
    assert len(result.hits) == 0
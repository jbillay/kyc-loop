from models import InvestigationRecord
from tools.memory_store import describe_history, format_investigations, load_investigations, save_investigation

def make_record(lei="TEST0000000000000002", date="2026-09-20", level="Low"):
    return InvestigationRecord(
        lei=lei, legal_name="Test Ltd", date=date, level=level,
        score=12.5, triggers=[], missing=[],
    )

def test_load_without_file_returns_an_empty_list(tmp_path):
    path = tmp_path / "investigations.json"
    assert load_investigations("TEST0000000000000002", path) == []

def test_saved_record_can_be_loaded(tmp_path):
    path = tmp_path / "investigations.json"
    record = make_record()
    save_investigation(record, path)
    assert load_investigations(record.lei, path) == [record]

def test_saving_keeps_the_previous_records(tmp_path):
    path = tmp_path / "investigations.json"
    old = make_record(date="2026-09-20", level="Low")
    new = make_record(date="2026-12-23", level="High")
    save_investigation(old, path)
    save_investigation(new, path)
    assert load_investigations(old.lei, path) == [old, new]

def test_load_ignores_other_entities(tmp_path):
    path = tmp_path / "investigations.json"
    save_investigation(make_record(lei="TEST0000000000000001"), path)
    assert load_investigations("TEST0000000000000002", path) == []

def test_format_without_investigation():
    assert format_investigations([]) == "No previous investigation for this entity."

def test_format_shows_one_line_per_investigation():
    old = make_record(date="2026-09-20", level="Low")
    new = make_record(date="2026-12-23", level="High")
    new.triggers = ["T1", "T2"]
    new.decision = "rejected"
    text = format_investigations([old, new])
    assert "- 2026-09-20: level Low, score 12.5, triggers: none, decision: none" in text
    assert "- 2026-12-23: level High, score 12.5, triggers: T1, T2, decision: rejected" in text

def test_format_does_not_confuse_zero_with_a_missing_score():
    zero = make_record()
    zero.score = 0.0
    missing = make_record(level="not_computable")
    missing.score = None
    text = format_investigations([zero, missing])
    assert "level Low, score 0.0" in text
    assert "level not_computable, score none" in text

def test_describe_history_reports_a_damaged_file(tmp_path):
    path = tmp_path / "investigations.json"
    path.write_text('[{"lei": "TEST00', encoding="utf-8")
    text = describe_history("TEST0000000000000002", path)
    assert "could not be read" in text
    assert "No previous investigation" not in text
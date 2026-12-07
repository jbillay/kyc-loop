import json
from session import Session
from events import ToolCall
from tracing import trace, trace_event


def test_trace_appends_json_lines(tmp_path):
    path = tmp_path / "trace.jsonl"
    trace(path, "run1", "llm_call", model="x", turn=1)
    trace(path, "run1", "tool_call", name="gleif_search_entity")
    lines = path.read_text(encoding="utf-8").splitlines()
    assert len(lines) == 2
    first = json.loads(lines[0])
    assert first["type"] == "llm_call"
    assert first["model"] == "x"
    assert "ts" in first
    second = json.loads(lines[1])
    assert second["type"] == "tool_call"
    assert second["name"] == "gleif_search_entity"

def test_trace_does_nothing_without_path():
    trace(None, "run1", "llm_call")

def test_trace_event_writes_event_fields(tmp_path):
    path = tmp_path / "trace.jsonl"
    session = Session(trace_path=path)
    trace_event(session, ToolCall(name="gleif_search_entity", arguments={"name": "alpha"}))
    lines = path.read_text(encoding="utf-8").splitlines()
    assert len(lines) == 1
    first = json.loads(lines[0])
    assert first["type"] == "ToolCall"
    assert first["name"] == "gleif_search_entity"
    assert first["run_id"] == session.run_id
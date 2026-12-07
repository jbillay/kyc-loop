import json
from session import Session
from agent import run_agent
from tests.helpers import FakeLLM, llm_response
from events import Error, Report

class FakeRateLimit(Exception):
    status_code = 429

def test_retry_on_429(monkeypatch):
    sleeps = []
    monkeypatch.setattr("llm.time.sleep", sleeps.append)
    session = Session()
    events = []
    llm = FakeLLM([
        FakeRateLimit(),
        llm_response(content="done"),
    ])
    run_agent(session, "alpha", llm, events.append, lambda need: None)
    assert len(sleeps) == 1
    assert events[0].content == "done"
    assert isinstance(events[0], Report)

def test_429_gives_up_after_max_retries(monkeypatch):
    sleeps = []
    monkeypatch.setattr("llm.time.sleep", sleeps.append)
    session = Session()
    events = []
    llm = FakeLLM([
        FakeRateLimit(),
        FakeRateLimit(),
        FakeRateLimit(),
        FakeRateLimit(),
    ])
    run_agent(session, "alpha", llm, events.append, lambda need: None)
    assert len(sleeps) == 3
    assert isinstance(events[0], Error)
    assert len(events) == 1

def test_failed_attempt_is_traced(tmp_path, monkeypatch):
    sleeps = []
    monkeypatch.setattr("llm.time.sleep", sleeps.append)
    path = tmp_path / "trace.jsonl"
    session = Session(trace_path=path)
    events = []
    llm = FakeLLM([
        FakeRateLimit("quota"),
        llm_response(content="done"),
    ])
    run_agent(session, "alpha", llm, events.append, lambda need: None)
    lines = path.read_text(encoding="utf-8").splitlines()
    rows = [json.loads(line) for line in lines]
    assert [r["type"] for r in rows] == ["llm_call", "llm_call", "Report"]
    assert rows[0]["attempt"] == 1
    assert "quota" in rows[0]["error"]
    assert rows[1]["attempt"] == 2
    assert rows[1]["error"] is None


def test_llm_call_records_usage_and_latency(tmp_path):
    path = tmp_path / "trace.jsonl"
    session = Session(trace_path=path)
    events = []
    llm = FakeLLM([
        llm_response(content="done", prompt_tokens=12, completion_tokens=5),
    ])
    run_agent(session, "alpha", llm, events.append, lambda need: None)
    lines = path.read_text(encoding="utf-8").splitlines()
    assert len(lines) == 2
    first = json.loads(lines[0])
    assert first["type"] == "llm_call"
    assert first["prompt_tokens"] == 12
    assert first["completion_tokens"] == 5
    assert first["latency_ms"] >= 0

def test_missing_usage_does_not_break_the_agent(tmp_path):
    path = tmp_path / "trace.jsonl"
    session = Session(trace_path=path)
    events = []
    response = llm_response(content="done")
    response.usage = None
    llm = FakeLLM([response])
    run_agent(session, "alpha", llm, events.append, lambda need: None)
    assert isinstance(events[0], Report)
    first = json.loads(path.read_text(encoding="utf-8").splitlines()[0])
    assert first["prompt_tokens"] is None
import json
from session import Session
from events import ToolCall
from tracing import trace, trace_event
import json
from agent import run_agent
from models import AgentSpec
from session import Session
from subagent import build_sub_session
from tests.helpers import FakeLLM, llm_response, tool_call


def test_trace_appends_json_lines(tmp_path):
    path = tmp_path / "trace.jsonl"
    trace(path, "run1", "llm_call", "main", model="x", turn=1)
    trace(path, "run1", "tool_call", "main", name="gleif_search_entity")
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
    trace(None, "run1", "llm_call", "main")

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

def test_sub_agent_events_carry_their_agent_name(tmp_path):
    path = tmp_path / "trace.jsonl"
    parent = Session(confirmed_lei="TEST0000000000000002", trace_path=str(path))
    events = []
    sub_llm = FakeLLM([
        llm_response(tool_calls=[tool_call("1", "ping", {})]),
        llm_response(content="sub done"),
    ])
    sub_spec = AgentSpec(
        schemas=[{"type": "function", "function": {"name": "ping"}}],
        functions={"ping": lambda: "pong"},
        max_turns=3,
    )

    def fake_delegate(parent_session, client, emit):
        child = build_sub_session(parent_session, "sub prompt", "adverse_media")
        return run_agent(child, "go", sub_llm, emit, lambda need: None, sub_spec)

    llm = FakeLLM([
        llm_response(tool_calls=[tool_call("1", "fake_delegate", {})]),
        llm_response(content="sub done"),
    ])

    main_spec = AgentSpec(
        schemas=[{"type": "function", "function": {"name": "fake_delegate"}}],
        functions={"fake_delegate": fake_delegate},
        max_turns=3,
        delegates={"fake_delegate"}
    )
    run_agent(parent, "go", llm, events.append, lambda need: None, main_spec)

    lines = [json.loads(l) for l in path.read_text(encoding="utf-8").splitlines()]
    delegation = [l for l in lines if l["type"] == "ToolCall" and l.get("name") == "fake_delegate" and l.get("agent") == "main"]
    pings = [l for l in lines if l["type"] == "ToolCall" and l.get("name") == "ping" and l.get("agent") == "adverse_media"]
    assert len(delegation) == 1
    assert len(pings) == 1

def test_trace_lines_carry_the_agent_name(tmp_path):
    path = tmp_path / "trace.jsonl"
    session = Session(trace_path=str(path))
    trace_event(session, ToolCall(name="web_search", arguments={}))
    line = json.loads(path.read_text(encoding="utf-8").splitlines()[0])
    assert line["agent"] == "main"
import json
from models import AgentSpec, CandidateEntity, SearchResult, AgentResult
from session import Session
from agent import run_agent
from events import Report, ToolCall, ToolResult, Error
from tools import TOOL_FUNCTIONS
from tests.helpers import FakeLLM, llm_response, make_complete_session, tool_call, tool_messages
from tools.gleif_client import GleifError
from tools.risk_score import risk_score

fake_candidate = CandidateEntity(lei="12345678901234567890", legal_name="Fake Entity", country="US", city="New York", status="ACTIVE", lei_status="ISSUED")

def test_search_allowed_before_confirmation(monkeypatch):
    def fake_search(name):
        return SearchResult(candidates=[fake_candidate], failed_lookups=0)
    monkeypatch.setitem(TOOL_FUNCTIONS, "gleif_search_entity", fake_search)
    llm = FakeLLM([
        llm_response(tool_calls=[tool_call("c1", "gleif_search_entity", {"name": "alpha"})]),
        llm_response(content="done"),
    ])
    session = Session()
    events = []
    run_agent(session, "alpha", llm, events.append, lambda need: None)
    assert len(events) == 3
    assert events[0].name == "gleif_search_entity"
    assert isinstance(events[1], ToolResult)
    assert events[1].is_error == False
    assert session.candidates == [fake_candidate]

def test_investigate_not_allowed_before_confirmation(monkeypatch):
    calls = []
    def fake_search(name):
        return SearchResult(candidates=[fake_candidate], failed_lookups=0)
    def fake_investigate(**kwargs):
        calls.append(kwargs)            # chaque appel laisse une trace
        return True
    monkeypatch.setitem(TOOL_FUNCTIONS, "gleif_search_entity", fake_search)
    monkeypatch.setitem(TOOL_FUNCTIONS, "get_entity_details", fake_investigate)
    llm = FakeLLM([
        llm_response(tool_calls=[tool_call("c1", "gleif_search_entity", {"name": "alpha"})]),
        llm_response(tool_calls=[tool_call("c2", "get_entity_details", {"LEI": "12345678901234567890"})]),
        llm_response(content="done"),
    ])
    session = Session()
    events = []
    run_agent(session, "alpha", llm, events.append, lambda need: None)
    messages = tool_messages(session)
    assert len(events) == 5
    assert events[0].name == "gleif_search_entity"
    assert events[2].name == "get_entity_details"
    assert isinstance(events[1], ToolResult)
    assert isinstance(events[3], ToolResult)
    assert not events[1].is_error
    assert calls == []
    assert events[3].is_error
    assert events[3].tool_call.name == "get_entity_details"
    assert messages[1]["tool_call_id"] == "c2"
    assert "confirmed LEI" in messages[1]["content"]
    assert "confirmed LEI" in events[3].result
    assert session.candidates == [fake_candidate]
    assert isinstance(events[4], Report)

def test_trigger_entity_details(monkeypatch):
    session = Session()
    calls = []
    events = []
    def fake_search(name):
        return SearchResult(candidates=[fake_candidate], failed_lookups=0)
    def fake_investigate(**kwargs):
        calls.append(kwargs)            # chaque appel laisse une trace
        return True
    monkeypatch.setitem(TOOL_FUNCTIONS, "gleif_search_entity", fake_search)
    monkeypatch.setitem(TOOL_FUNCTIONS, "get_entity_details", fake_investigate)
    llm = FakeLLM([
        llm_response(tool_calls=[tool_call("c1", "gleif_search_entity", {"name": "alpha"})]),
        llm_response(tool_calls=[tool_call("c2", "ask_user_confirmation", {})]),
        llm_response(tool_calls=[tool_call("c3", "get_entity_details", {})]),
        llm_response(content="done"),
    ])
    run_agent(session, "alpha", llm, events.append, lambda need: need.candidates[0].lei)
    messages = tool_messages(session)
    assert len(messages) == 3
    assert len(events) == 7
    assert events[0].name == "gleif_search_entity"
    assert isinstance(events[1], ToolResult)
    assert events[1].is_error == False
    assert session.candidates == [fake_candidate]
    assert events[2].name == "ask_user_confirmation"
    assert messages[1]["tool_call_id"] == "c2"
    assert "User confirmed LEI" in messages[1]["content"]
    assert messages[2]["tool_call_id"] == "c3"
    assert isinstance(events[3], ToolResult)
    assert "User confirmed LEI" in events[3].result
    assert calls == [{"lei": "12345678901234567890"}]
    assert events[4].name == "get_entity_details"
    assert events[4].arguments == {"lei": "12345678901234567890"}
    assert isinstance(events[5], ToolResult)
    assert not events[5].is_error
 
def test_trigger_entity_details_with_wrong_lei(monkeypatch):
    session = Session()
    calls = []
    events = []
    def fake_search(name):
        return SearchResult(candidates=[fake_candidate], failed_lookups=0)
    def fake_investigate(**kwargs):
        calls.append(kwargs)
        return True
    monkeypatch.setitem(TOOL_FUNCTIONS, "gleif_search_entity", fake_search)
    monkeypatch.setitem(TOOL_FUNCTIONS, "get_entity_details", fake_investigate)
    llm = FakeLLM([
        llm_response(tool_calls=[tool_call("c1", "gleif_search_entity", {"name": "alpha"})]),
        llm_response(tool_calls=[tool_call("c2", "ask_user_confirmation", {})]),
        llm_response(tool_calls=[tool_call("c3", "get_entity_details", {"lei": "wrong_lei"})]),
        llm_response(content="done"),
    ])
    run_agent(session, "alpha", llm, events.append, lambda need: need.candidates[0].lei)
    messages = tool_messages(session)
    assert len(events) == 7
    assert events[0].name == "gleif_search_entity"
    assert isinstance(events[1], ToolResult)
    assert events[1].is_error == False
    assert session.candidates == [fake_candidate]
    assert events[2].name == "ask_user_confirmation"
    assert isinstance(events[3], ToolResult)
    assert calls == [{"lei": "12345678901234567890"}]
    assert events[4].name == "get_entity_details"
    assert events[4].arguments == {"lei": "12345678901234567890"}
    assert messages[2]["tool_call_id"] == "c3"
    assert isinstance(events[5], ToolResult)
    assert not events[5].is_error

def test_search_allowed_trigger_exception(monkeypatch):
    def fake_search(name):
        raise GleifError("Simulated search error")
    monkeypatch.setitem(TOOL_FUNCTIONS, "gleif_search_entity", fake_search)
    llm = FakeLLM([
        llm_response(tool_calls=[tool_call("c1", "gleif_search_entity", {"name": "alpha"})]),
        llm_response(content="done"),
    ])
    session = Session()
    events = []
    run_agent(session, "alpha", llm, events.append, lambda need: None)
    assert events[0].name == "gleif_search_entity"
    assert isinstance(events[1], ToolResult)
    assert events[1].tool_call.name == "gleif_search_entity"
    assert events[1].is_error == True
    assert "Simulated search error" in events[1].result
    assert isinstance(events[2], Report)
    assert len(events) == 3
    messages = tool_messages(session)
    assert len(messages) == 1, session.messages
    assert messages[0]["tool_call_id"] == "c1"
    assert "Simulated search error" in messages[0]["content"]

def test_new_search_resets_confirmation(monkeypatch):
    session = Session()
    calls = []
    events = []
    def fake_search(name):
        return SearchResult(candidates=[fake_candidate], failed_lookups=0)
    def fake_investigate(**kwargs):
        calls.append(kwargs)            # chaque appel laisse une trace
        return True
    monkeypatch.setitem(TOOL_FUNCTIONS, "gleif_search_entity", fake_search)
    monkeypatch.setitem(TOOL_FUNCTIONS, "get_entity_details", fake_investigate)
    llm = FakeLLM([
        llm_response(tool_calls=[tool_call("c1", "gleif_search_entity", {"name": "alpha"})]),
        llm_response(tool_calls=[tool_call("c2", "ask_user_confirmation", {})]),
        llm_response(tool_calls=[tool_call("c3", "gleif_search_entity", {"name": "beta"})]),
        llm_response(tool_calls=[tool_call("c4", "get_entity_details", {})]),   # the forbidden call
        llm_response(content="done"),
    ])
    run_agent(session, "alpha", llm, events.append, lambda need: need.candidates[0].lei)
    messages = tool_messages(session)
    assert calls == []
    assert session.confirmed_lei is None
    assert messages[3]["tool_call_id"] == "c4"
    assert "not allowed" in messages[3]["content"]

def test_llm_failure_emits_error():
    session = Session()
    events = []
    llm = FakeLLM([
        Exception("Simulated LLM failure"),
    ])
    result = run_agent(session, "alpha", llm, events.append, lambda need: None)
    assert len(events) == 1
    assert isinstance(events[0], Error)
    assert "Simulated LLM failure" in events[0].message
    assert session.messages == [{"role": "user", "content": "alpha"}]
    assert result.error is not None

def test_llm_call_is_traced(tmp_path):
    path = tmp_path / "trace.jsonl"
    session = Session(trace_path=path)
    events = []
    llm = FakeLLM([
        llm_response(content="done"),
    ])
    run_agent(session, "alpha", llm, events.append, lambda need: None)
    lines = path.read_text(encoding="utf-8").splitlines()
    assert len(lines) == 2
    first = json.loads(lines[0])
    assert first["turn"] == 1
    assert first["type"] == "llm_call"
    assert first["run_id"] == session.run_id
    assert first["decision"] == "answer"

def test_events_are_traced(tmp_path):
    path = tmp_path / "trace.jsonl"
    session = Session(trace_path=path)
    events = []
    llm = FakeLLM([
        llm_response(content="done"),
    ])
    run_agent(session, "alpha", llm, events.append, lambda need: None)
    lines = path.read_text(encoding="utf-8").splitlines()
    types = [json.loads(line)["type"] for line in lines]
    assert types == ["llm_call", "Report"]

def test_run_agent_returns_final_answer():
    session = Session()
    events = []
    llm = FakeLLM([llm_response(content="done")])
    result = run_agent(session, "alpha", llm, events.append, lambda need: None)
    assert result.content == "done"

def test_run_agent_returns_max_turns_error(monkeypatch):
    monkeypatch.setattr("config.max_turns", 0)
    session = Session()
    events = []
    llm = FakeLLM([llm_response(content="done")])
    result = run_agent(session, "alpha", llm, events.append, lambda need: None)
    assert "Maximum turns reached" in result.error

def test_tool_outside_spec_is_refused():
    session = Session()
    session.candidates = [fake_candidate]   # one fictional candidate, so HITL could run
    asked = []
    events = []
    llm = FakeLLM([
        llm_response(tool_calls=[tool_call("1", "ask_user_confirmation", {})]),
        llm_response(content="done"),
    ])
    spec = AgentSpec(schemas=[], functions={}, max_turns=3)

    result = run_agent(session, "alpha", llm, events.append, asked.append, spec=spec)

    assert asked == []                        # the human was never asked
    assert events[1].is_error
    assert "not allowed" in events[1].result
    assert result.content == "done"           # the loop carried on

def test_delegate_tool_receives_the_session_context():
    calls = []

    def fake_delegate(parent, client, emit):
        calls.append((parent, client))
        return AgentResult(content="sub-agent answer")

    spec = AgentSpec(
        schemas=[{"type": "function", "function": {"name": "adverse_media"}}],
        functions={"adverse_media": fake_delegate},
        max_turns=3,
        delegates={"adverse_media"},
    )
    session = Session(confirmed_lei="TEST0000000000000002")
    llm = FakeLLM([
        llm_response(tool_calls=[tool_call("1", "adverse_media", {})]),
        llm_response(content="done"),
    ])

    run_agent(session, "go", llm, lambda event: None, lambda need: None, spec=spec)

    assert calls == [(session, llm)]
    assert tool_messages(session)[0]["content"] == "sub-agent answer"

def test_delegate_error_is_returned_to_the_model():
    calls = []
    
    def fake_delegate(parent, client, emit):
        calls.append((parent, client))
        return AgentResult(content=None, error="sub-agent failed")

    spec = AgentSpec(
        schemas=[{"type": "function", "function": {"name": "adverse_media"}}],
        functions={"adverse_media": fake_delegate},
        max_turns=3,
        delegates={"adverse_media"},
    )
    session = Session(confirmed_lei="TEST0000000000000002")
    llm = FakeLLM([
        llm_response(tool_calls=[tool_call("1", "adverse_media", {})]),
        llm_response(content="done"),
    ])

    result = run_agent(session, "go", llm, lambda event: None, lambda need: None, spec=spec)

    assert calls == [(session, llm)]
    assert tool_messages(session)[0]["content"] == "sub-agent failed"
    assert result.content == "done"

def test_delegate_error_lei_missing():
    calls = []
    
    def fake_delegate(parent, client, emit):
        calls.append((parent, client))
        return AgentResult(content="sub-agent answer")


    spec = AgentSpec(
        schemas=[{"type": "function", "function": {"name": "adverse_media"}}],
        functions={"adverse_media": fake_delegate},
        max_turns=3,
        delegates={"adverse_media"},
    )
    session = Session()
    llm = FakeLLM([
        llm_response(tool_calls=[tool_call("1", "adverse_media", {})]),
        llm_response(content="done"),
    ])

    result = run_agent(session, "go", llm, lambda event: None, lambda need: None, spec=spec)

    assert calls == []
    assert "confirmed LEI" in tool_messages(session)[0]["content"]
    assert result.content == "done"

def test_risk_score_receives_the_session_but_does_not_trace_it():
    session = make_complete_session()
    session.confirmed_lei = "TEST0000000000000002"
    spec = AgentSpec(
        schemas=[{"type": "function", "function": {"name": "risk_score"}}],
        functions={"risk_score": risk_score},
        max_turns=3,
    )
    llm = FakeLLM([
        llm_response(tool_calls=[tool_call("1", "risk_score", {})]),
        llm_response(content="done"),
    ])
    events = []

    run_agent(session, "go", llm, events.append, lambda need: None, spec=spec)

    calls = [event for event in events if isinstance(event, ToolCall)]
    assert calls[0].arguments == {}
    assert session.risk is not None
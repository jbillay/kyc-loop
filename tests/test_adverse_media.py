import json
from session import Session
from subagents.adverse_media import build_user_message, adverse_media_spec, find_unknown_urls, run_adverse_media, validate_report
from models import CandidateEntity
from helpers import fake_response, FakeLLM, llm_response, make_complete_session, tool_call
from agent import run_agent

def test_build_create_message():
    other = CandidateEntity(
        lei="TEST0000000000000001", legal_name="Northwind Trading Ltd",
        country="GB", city="Leeds", status="ACTIVE", lei_status="ISSUED",
    )
    confirmed = CandidateEntity(
        lei="TEST0000000000000002", legal_name="Northwind Trading GmbH",
        country="DE", city="Hamburg", status="ACTIVE", lei_status="ISSUED",
    )
    parent = Session(
        run_id="RUN_ID",
        confirmed_lei="TEST0000000000000002",
        messages=[
            {"role": "system", "content": "I'm a testing agent orchestrator"},
            {"role": "user", "content": "Can you please test session creation"},
            {"role": "assistant", "content": "Yes, I'm doing it now"}
        ],
        candidates=[other, confirmed],
        trace_path="trace.jsonl"
    )
    result = build_user_message(parent)
    assert result.message == (
        "Screen adverse media for this entity: Northwind Trading GmbH, "
        "country DE, LEI TEST0000000000000002."
    )

def test_build_create_message_wihtout_confirmed():
    other = CandidateEntity(
        lei="TEST0000000000000001", legal_name="Northwind Trading Ltd",
        country="GB", city="Leeds", status="ACTIVE", lei_status="ISSUED",
    )
    not_confirmed = CandidateEntity(
        lei="TEST0000000000000002", legal_name="Northwind Trading GmbH",
        country="DE", city="Hamburg", status="ACTIVE", lei_status="ISSUED",
    )
    parent = Session(
        run_id="RUN_ID",
        confirmed_lei="TEST0000000000000099",
        messages=[
            {"role": "system", "content": "I'm a testing agent orchestrator"},
            {"role": "user", "content": "Can you please test session creation"},
            {"role": "assistant", "content": "Yes, I'm doing it now"}
        ],
        candidates=[other, not_confirmed],
        trace_path="trace.jsonl"
    )
    result = build_user_message(parent)
    assert result.message is None
    assert result.error is True 

def test_spec_can_execute_web_search(monkeypatch):
    monkeypatch.setattr(
        "tools.tavily_search.requests.post",
        lambda url, **kwargs: fake_response(200, {"results": []}),
    )
    session = Session(confirmed_lei="TEST0000000000000002")
    llm = FakeLLM([
        llm_response(tool_calls=[tool_call("1", "web_search", {"query": "Northwind fraud"})]),
        llm_response(content="done"),
    ])
    events = []

    run_agent(session, "screen", llm, events.append, lambda need: None, spec=adverse_media_spec)

    assert not events[1].is_error                       # the tool ran
    assert '"status": "completed"' in events[1].result  # and it is the real function

def test_sub_agent_returns_final_answer():
    candidate = CandidateEntity(
        lei="TEST0000000000000002", legal_name="Northwind Trading GmbH",
        country="DE", city="Hamburg", status="ACTIVE", lei_status="ISSUED",
    )
    parent = Session(confirmed_lei=candidate.lei, candidates=[candidate])
    llm = FakeLLM([llm_response(content='```json\n{"status": "completed", "findings": []}\n```')])
    events = []

    result = run_adverse_media(parent, llm, events.append)

    assert result.content == '{"status": "completed", "findings": []}'
    assert parent.media_report["status"] == "completed"

def test_sub_agent_reports_llm_failure():
    candidate = CandidateEntity(
        lei="TEST0000000000000002", legal_name="Northwind Trading GmbH",
        country="DE", city="Hamburg", status="ACTIVE", lei_status="ISSUED",
    )
    parent = Session(confirmed_lei=candidate.lei, candidates=[candidate])
    parent.media_report = {"status": "completed", "findings": []}
    llm = FakeLLM([Exception("Simulated LLM failure")])
    events = []

    result = run_adverse_media(parent, llm, events.append)

    assert result.content is None
    assert "Simulated LLM failure" in result.error
    assert parent.media_report is None

def test_sub_agent_does_not_start_without_entity():
    parent = Session(confirmed_lei="TEST0000000000000099", candidates=[])
    llm = FakeLLM([])
    events = []

    result = run_adverse_media(parent, llm, events.append)

    assert result.content is None
    assert result.error
    assert events == []

def test_report_with_code_fence_is_accepted():
    result = validate_report('```json\n{"status": "completed", "findings": []}\n```')
    assert result.content == '{"status": "completed", "findings": []}'
    assert result.error is None


def test_report_that_is_not_json_is_rejected():
    result = validate_report("I found nothing about this company.")
    assert result.content is None
    assert result.error


def test_report_with_unknown_status_is_rejected():
    result = validate_report('{"status": "done"}')
    assert result.content is None
    assert result.error

def test_report_without_status_is_rejected():
    result = validate_report('{"findings": []}')
    assert result.content is None
    assert result.error

def test_report_that_is_a_list_is_rejected():
    result = validate_report("[1, 2]")
    assert result.content is None
    assert result.error

def run_with_cited_url(monkeypatch, cited_url):
    body = {"results": [{"title": "Real article", "url": "https://example.com/real"}]}
    monkeypatch.setattr("tools.tavily_search.requests.post",
                        lambda url, **kwargs: fake_response(200, body))
    answer = {"status": "completed", "findings": [{"sources": [{"url": cited_url}]}]}
    llm = FakeLLM([
        llm_response(tool_calls=[tool_call("1", "web_search", {"query": "Northwind fraud"})]),
        llm_response(content=json.dumps(answer)),
    ])
    candidate = CandidateEntity(
        lei="TEST0000000000000002", legal_name="Northwind Trading GmbH",
        country="DE", city="Hamburg", status="ACTIVE", lei_status="ISSUED",
    )
    parent = Session(confirmed_lei=candidate.lei, candidates=[candidate])
    return run_adverse_media(parent, llm, lambda event: None)


def test_answer_citing_a_searched_url_is_accepted(monkeypatch):
    result = run_with_cited_url(monkeypatch, "https://example.com/real")
    assert result.error is None


def test_answer_citing_an_invented_url_is_rejected(monkeypatch):
    result = run_with_cited_url(monkeypatch, "https://example.com/invented")
    assert result.content is None
    assert "https://example.com/invented" in result.error

def test_sub_agent_stores_the_report_as_received():
    candidate = CandidateEntity(
        lei="TEST0000000000000002", legal_name="Northwind Trading GmbH",
        country="DE", city="Hamburg", status="ACTIVE", lei_status="ISSUED",
    )
    parent = Session(confirmed_lei=candidate.lei, candidates=[candidate])
    report = {"status": "partial", "findings": [{"severity": "high"}]}
    llm = FakeLLM([llm_response(content=json.dumps(report))])

    run_adverse_media(parent, llm, lambda event: None)

    assert parent.media_report == report

def test_running_adverse_media_clears_the_previous_risk():
    parent = make_complete_session()
    parent.confirmed_lei = "TEST0000000000000002"
    parent.risk = "old assessment"
    llm = FakeLLM([llm_response(content='{"status": "completed", "findings": []}')])

    run_adverse_media(parent, llm, lambda event: None)

    assert parent.risk is None

def test_completed_report_without_findings_is_rejected():
    result = validate_report('{"status": "completed"}')
    assert result.content is None
    assert result.error
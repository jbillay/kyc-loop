from session import Session
from subagent import build_sub_session
import pytest

def test_sub_session_has_clean_context():
    parent = Session(
        run_id="RUN_ID",
        confirmed_lei="XXX",
        messages=[
            {"role": "system", "content": "I'm a testing agent orchestrator"},
            {"role": "user", "content": "Can you please test session creation"},
            {"role": "assistant", "content": "Yes, I'm doing it now"}
        ],
        trace_path="trace.jsonl"
    )   # with some history and a confirmed LEI

    child = build_sub_session(parent, "You are a test agent.", "adverse_media")

    print(child.messages)
    assert len(child.messages) == 1
    assert child.confirmed_lei == "XXX"
    assert child.run_id == parent.run_id
    assert child.messages[0] == {"role": "system", "content": "You are a test agent."}
    assert child.trace_path == parent.trace_path
    assert child.agent == "adverse_media"

def test_sub_session_wihtout_LEI():
    parent = Session(
        run_id="RUN_ID",
        messages=[
            {"role": "system", "content": "I'm a testing agent orchestrator"},
            {"role": "user", "content": "Can you please test session creation"},
            {"role": "assistant", "content": "Yes, I'm doing it now"}
        ],
    )   # with some history and a confirmed LEI
    with pytest.raises(ValueError, match="The confirmed LEI is missing"):
        child = build_sub_session(parent, "You are a test agent.", "adverse_media")



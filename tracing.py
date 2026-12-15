from dataclasses import asdict
import json
from datetime import datetime

def with_trace(emit, session):
    def traced_emit(event):
        trace_event(session, event)
        emit(event)
    return traced_emit

def trace(path, run_id, type, agent, **fields):
    if path is None:
        return
    line = {"run_id": run_id, "ts": datetime.now().isoformat(), "type": type, "agent": agent, **fields}
    with open(path, "a", encoding="utf-8") as f:
        f.write(json.dumps(line) + "\n")

def trace_event(session, event):
    trace(session.trace_path, session.run_id, type(event).__name__, session.agent, **asdict(event))
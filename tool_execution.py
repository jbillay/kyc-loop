import json
from dataclasses import asdict, is_dataclass
from pathlib import Path
import config
from models import EntityDetails, GroupScreeningResult, RiskAssessment, SearchResult
from collections.abc import Callable
from session import Session
from events import NeedConfirmation, Event
from tools.memory_store import describe_history

def _default(obj):
    if is_dataclass(obj):
        return asdict(obj)
    return str(obj)

def _serialize(obj):
    if isinstance(obj, str):
        return obj
    return json.dumps(obj, default=_default, ensure_ascii=False)

def confirm_entity(session: Session, ask: Callable[[NeedConfirmation], str| None]) -> tuple[str, bool]:
    is_error = False
    if session.candidates is None or len(session.candidates) == 0:
        return_result = "Search for candidates first."
        is_error = True
    else:
        existing_leis = [c.lei for c in session.candidates]
        returned_lei = ask(NeedConfirmation(candidates=session.candidates))
        if returned_lei and returned_lei in existing_leis:
            session.set_confirmed_lei(returned_lei)
            history = describe_history(returned_lei, Path(config.MEMORY_PATH))
            return_result = f"User confirmed LEI: {returned_lei}\nPrevious investigations:\n{history}"
        elif returned_lei:
            session.set_confirmed_lei(None)
            return_result = "User did not confirm a valid LEI. Ask the user to select a LEI from the provided candidates."
            is_error = True
        else:
            session.set_confirmed_lei(None)
            return_result = "User did not confirm any LEI. Stop the process and ask the user to select a LEI from the provided candidates."
            is_error = True
    return return_result, is_error

def error_missing_lei(name: str) -> tuple[str, bool]:
    return_result = f"The tool {name} is not allowed to execute without a confirmed LEI. Call gleif_search, then ask_user_confirmation, before using this tool."
    return return_result, True

RESULT_FIELDS = {
    EntityDetails: "entity_details",
    GroupScreeningResult: "screening",
    RiskAssessment: "risk"
}

def get_tool_result(session: Session, name: str, args: dict, functions: dict) -> tuple[str, bool]:
    is_error = False
    result = functions[name](**args)  # appel de la fonction correspondante
    if result is not None:
        return_result = _serialize(result)
    else:
        return_result = "No result returned."
        is_error = True
    if isinstance(result, SearchResult):
        session.candidates = result.candidates
        session.set_confirmed_lei(None)
    field_name = RESULT_FIELDS.get(type(result))
    if field_name:
        session.risk = None
        setattr(session, field_name, result)
    return return_result, is_error

def get_delegated_tool_result(session: Session, name: str, client, emit: Callable[[Event], None], functions: dict) -> tuple[str, bool]:
    result = functions[name](session, client, emit)
    if result.error:
        return result.error, True
    return result.content, False

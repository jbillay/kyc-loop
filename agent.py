import json
import config
from models import AgentResult, AgentSpec
from session import Session
from tools import TOOL_SCHEMAS, TOOL_FUNCTIONS, TOOL_WITH_CONFIRMED_LEI, TOOL_WITHOUT_LEI, TOOL_WITH_SESSION
from collections.abc import Callable
from events import Event, Report, ToolCall, ToolResult, Error, NeedConfirmation
from llm import call_llm
from tracing import with_trace
from tool_execution import get_delegated_tool_result, get_tool_result, confirm_entity, error_missing_lei


def run_agent(session: Session, user_input: str, client, emit: Callable[[Event], None], ask: Callable[[NeedConfirmation], str| None], spec: AgentSpec | None = None) -> AgentResult:
    if spec is None:
        spec = AgentSpec(TOOL_SCHEMAS, TOOL_FUNCTIONS, config.max_turns)
    allowed = {schema["function"]["name"] for schema in spec.schemas}
    max_turns = spec.max_turns
    raw_emit = emit
    emit = with_trace(emit, session)
    session.messages.append({"role": "user", "content": user_input})

    for turn in range(max_turns):
        try:
            response = call_llm(client, session.messages, spec.schemas, session, turn + 1)
        except Exception as e:
            message = f"Error occurred while fetching LLM response: {e}"
            emit(Error(message=message))
            return AgentResult(content=None, error=message)

        message = response.choices[0].message
        session.messages.append(message)

        if not message.tool_calls:
            emit(Report(content=message.content))
            return AgentResult(content=message.content, error=None)

        for call in message.tool_calls:
            try:
                tool_call = None
                name = call.function.name
                if name not in allowed:
                    tool_call = ToolCall(name=name, arguments={})
                    emit(tool_call)
                    (return_result, is_error) = (f"The tool {name} is not allowed for this agent.", True)
                elif name == "ask_user_confirmation":
                    tool_call = ToolCall(name=name, arguments={})
                    emit(tool_call)
                    (return_result, is_error) = confirm_entity(session, ask)
                elif name not in TOOL_WITHOUT_LEI and not session.confirmed_lei:
                    args = json.loads(call.function.arguments)
                    tool_call = ToolCall(name=name, arguments=args)
                    emit(tool_call)
                    (return_result, is_error) = error_missing_lei(tool_call.name)
                elif name in spec.delegates:
                    tool_call = ToolCall(name=name, arguments={})
                    emit(tool_call)
                    (return_result, is_error) = get_delegated_tool_result(session, name, client, raw_emit, spec.functions)
                else:
                    args = json.loads(call.function.arguments)
                    if name in TOOL_WITH_CONFIRMED_LEI:
                        args["lei"] = session.confirmed_lei
                    tool_call = ToolCall(name=name, arguments=args)
                    emit(tool_call)
                    if name in TOOL_WITH_SESSION:
                        args = {"session": session}
                    (return_result, is_error) = get_tool_result(session, name, args, spec.functions)
                emit(ToolResult(tool_call=tool_call, result=return_result, is_error=is_error))
            except Exception as e:
                return_result = f"Error occurred while executing {name}: {e}"
                emit(ToolResult(tool_call=tool_call, result=return_result, is_error=True))
            session.messages.append({"role": "tool", "content": return_result, "tool_call_id": call.id})
    max_turns_message = f"Maximum turns reached without a final answer after {max_turns} turns."
    emit(Error(message=max_turns_message))
    return AgentResult(content=None, error=max_turns_message)
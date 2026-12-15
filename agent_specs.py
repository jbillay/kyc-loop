import config
from models import AgentSpec
from tools import TOOL_SCHEMAS, TOOL_FUNCTIONS
from subagents.adverse_media import run_adverse_media

ADVERSE_MEDIA_FUNCTION = {
    "adverse_media": run_adverse_media
}

ADVERSE_MEDIA_SCHEMA = {
    "type": "function",
    "function": {
        "name": "adverse_media",
        "description": "Screens the confirmed entity for adverse media (negative news, fraud, "
            "investigations, litigation) by running a specialised sub-agent. "
            "Call it only after the entity is confirmed. Takes no argument. "
            "Returns a JSON string with a status ('completed', 'partial' or 'failed'), "
            "a list of findings (theme, severity, summary, sources with URLs) and "
            "limitations. A status 'failed' or 'partial' does not mean there is no "
            "adverse media. An error message instead of JSON means the screening did "
            "not run.",
        "parameters": {"type": "object", "properties": {}},
    },
}

main_agent_spec = AgentSpec(
    schemas=TOOL_SCHEMAS + [ADVERSE_MEDIA_SCHEMA],
    functions={**TOOL_FUNCTIONS, **ADVERSE_MEDIA_FUNCTION},
    max_turns=config.max_turns,
    delegates={"adverse_media"},
)
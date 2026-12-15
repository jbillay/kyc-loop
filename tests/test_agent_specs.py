import agent_specs
from tools import TOOL_SCHEMAS

def test_main_agent_exposes_adverse_media():
    spec = agent_specs.main_agent_spec
    names = {schema["function"]["name"] for schema in spec.schemas}
    assert "adverse_media" in names
    assert "adverse_media" in spec.functions
    assert "adverse_media" in spec.delegates

def test_main_agent_does_not_modify_default_tools():
    assert len(TOOL_SCHEMAS) == 4
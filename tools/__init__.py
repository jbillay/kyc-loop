
from .group_screening import screen_group
from .gleif_details import get_entity_details
from .gleif_search import gleif_search_entity

TOOL_WITHOUT_LEI = ["gleif_search_entity", "ask_user_confirmation"]
TOOL_WITH_CONFIRMED_LEI = ["get_entity_details", "screen_group"]

TOOL_FUNCTIONS = {
    "gleif_search_entity": gleif_search_entity,
    "get_entity_details": get_entity_details,
    "screen_group": screen_group,
}

TOOL_SCHEMAS = [
    {
        "type": "function",
        "function": {
            "name": "gleif_search_entity",
            "description": "Searches for an entity by name and returns matching candidates that needs to be reviewed by the user.",
            "parameters": {
                "type": "object",
                "properties": {
                    "name": {"type": "string", "description": "The name of the entity to search for."}
                },
                "required": ["name"]
            }
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_entity_details",
            "description": "Retrieves the record of the entity confirmed by the user: legal details, addresses, direct and ultimate parent, and subsidiaries (may be partial). Takes no argument.",
            "parameters": {
                "type": "object",
                "properties": {},
                "required": []

            }
        },
    },
    {
        "type": "function",
        "function": {
            "name": "ask_user_confirmation",
            "description": "Asks the user to confirm the entity they want to select before starting the KYC process.",
            "parameters": {"type": "object", "properties": {
                "user_message": {"type": "string", "description": "The message to display to the user to help with the confirmation."},
            }},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "screen_group",
            "description": "Looks up a company in the sanctions list and returns matching candidates for the group which includes the company and its related entities. Status can be 'clear' (no match), 'possible_match' (one or more possible matches), or 'failed' (error loading the sanctions index). A possible_match is not a confirmed identification. A failed status does not mean clear. A partial status means that the screening was not complete due to missing information. Takes no argument",
            "parameters": {
                "type": "object",
                "properties": {},
                "required": []
            }
        }
    }
]

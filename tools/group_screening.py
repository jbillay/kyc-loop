from models import EntityDetails, GroupScreeningResult
from tools.gleif_client import GleifError
from tools.gleif_details import get_entity_details
from tools.sanctions_lookup import sanctions_lookup


def names_to_screen(details: EntityDetails) -> dict[str, str]:
    """
    Given an EntityDetails object, returns a dictionary of LEI to legal name for the entity,
    its direct parent, ultimate parent, and children.
    """
    result = {details.lei: details.legal_name}
    if details.direct_parent and details.direct_parent.node:
        result[details.direct_parent.node.lei] = details.direct_parent.node.legal_name
    if details.ultimate_parent and details.ultimate_parent.node:
        result[details.ultimate_parent.node.lei] = details.ultimate_parent.node.legal_name
    if details.children and details.children.nodes:
        for child in details.children.nodes:
            result[child.lei] = child.legal_name
    return result

def aggregate_status(statuses: list[str], coverage_complete: bool) -> str:
    """
    Aggregates a list of screening statuses into a single status based on the following rules:
    - If any status is "possible_match", the result is "possible_match".
    - If any status is "failed", the result is "failed".
    - If all statuses are "clear", the result is "clear" if coverage_complete is True, otherwise "partial".
    - If the list is empty, the result is "failed".
    """
    if not statuses:
        return "failed"
    if "possible_match" in statuses:
        return "possible_match"
    if "failed" in statuses:
        return "failed"
    if all(status == "clear" for status in statuses):
        return "clear" if coverage_complete else "partial"
    return "failed"

def screen_group(lei: str) -> GroupScreeningResult:
    """
    Screens an entity and its related entities (direct parent, ultimate parent, and children) against sanctions lists.
    Returns a GroupScreeningResult containing the global status and individual sanctions results.
    """
    try:
        details = get_entity_details(lei)
    except GleifError:
        return GroupScreeningResult(global_status="failed", coverage_complete=False, sanctions_results=[])

    entity_to_screen = names_to_screen(details)
    sanctions_results = []
    statuses = []

    for name in entity_to_screen.values():
        result = sanctions_lookup(name)
        sanctions_results.append(result)
        statuses.append(result.status)

    global_status = aggregate_status(statuses, details.structure_complete)
    return GroupScreeningResult(global_status=global_status, coverage_complete=details.structure_complete, sanctions_results=sanctions_results)
import json
from datetime import date

from models import ChildrenLinks, EntityDetails, ParentLink

def diff_month(d1, d2):
    return (d1.year - d2.year) * 12 + d1.month - d2.month

def age_score(creation_date: str, today_date: date) -> tuple[int, str | None]:
    if not creation_date:
        return (50, "Warning: Creation date is missing from GLEIF")
    try:
        creation_date_formated = date.fromisoformat(creation_date[:10])
    except ValueError:
        return (50, "Warning: Creation date is not correct in GLEIF")
    if creation_date_formated > today_date:
        return (50, "Warning: Creation date is in the future in GLEIF")
    tenure = diff_month(today_date, creation_date_formated)
    if tenure >= 120:
        return (0, None)
    elif tenure >=36:
        return (20, None)
    elif tenure >= 12:
        return (60, None)
    else:
        return (100, None)

def country_risk_score(country_code: str, country_risk_table: object) -> tuple[int, str | None]:
    scores = country_risk_table["scores"]
    if not country_code or len(country_code) != 2:
        return (scores["unknown"], "Warning: Country is not correct in GLEIF")
    country_code = country_code.upper()
    if country_code in country_risk_table["black"]:
        return (scores["black"], None)
    if country_code in country_risk_table["grey"]:
        return (scores["grey"], None)
    return (scores["other"], None)

def is_confirmed(finding) -> bool:
    return finding.get("confirmed", False) and finding.get("outcome") != "acquitted"

def calculate_finding_score(finding, media_score_table) -> tuple[int, str | None]:
    confirmation = "confirmed" if is_confirmed(finding) else "unconfirmed"
    severity = finding.get("severity", None)
    fallback = media_score_table.get("unknown_severity", None)
    if severity not in media_score_table["scores"]:
        score = media_score_table["scores"][fallback][confirmation]
        return (score, f"Warning: unknown severity '{severity}', treated as {fallback}")
    score = media_score_table["scores"][severity][confirmation]
    return (score, None)

def media_score(report: dict, media_score_table: object) -> tuple[int, list]:
    final_score = media_score_table["no_findings"]
    final_warning = []
    for finding in report["findings"]:
        (finding_score, warning) = calculate_finding_score(finding, media_score_table)
        final_score = max(finding_score, final_score)
        if warning:
            final_warning.append(warning)
    return (final_score, final_warning)

def legal_form_score(category: str | None, legal_form_table: object) -> tuple[int, str | None]:
    unknown_score = legal_form_table["unknown"]
    scores = legal_form_table["scores"]
    if not category:
        return (unknown_score, "Warning: The legal form is missing")
    if category not in scores:
        return (unknown_score, f"Warning: The legal form '{category}' is unknown")
    return (scores[category], None)

def parent_opacity_score(link: ParentLink, complexity_table: object) -> tuple[int, str | None]:
    exception = link.exception
    node = link.node
    unknown_score = complexity_table["unknown"]
    if link.failed_lookups:
        return (unknown_score, "Warning: the parent structure is not complete")
    if not node and not exception:
        return (unknown_score, "Warning: no parent in the structure")
    if exception:
        if not exception.reason:
            return (unknown_score, "Warning: The exception has no reason")
        else:
            reason = exception.reason
            if reason in complexity_table["exception_scores"]:
                return (complexity_table["exception_scores"][reason], None)
            else:
                return (unknown_score, f"Warning: The exception '{reason}' is unknown")
    return (complexity_table["known_parent"], None)

def group_size_score(children: ChildrenLinks, complexity_table) -> tuple[int, str | None]:
    unknown_score = complexity_table["unknown"]
    group_size = complexity_table["group_size"]
    threshold = group_size["threshold"]
    if children.failed_lookups:
        return (unknown_score, "Warning: The children failed to be gathered completely")
    else:
        if children.direct_children_total <= threshold:
            return (group_size["small"], None)
        return (group_size["large"], None)

def complexity_score(details: EntityDetails, complexity_table) -> tuple[int, list[str]]:
    warnings = []
    (ultimate_parent_score, warning) = parent_opacity_score(details.ultimate_parent, complexity_table)
    if warning:
        warnings.append(warning)
    (direct_parent_score, warning) = parent_opacity_score(details.direct_parent, complexity_table)
    if warning:
        warnings.append(warning)
    (group_size_score_value, warning) = group_size_score(details.children, complexity_table)
    if warning:
        warnings.append(warning)
    final_score = max(ultimate_parent_score, direct_parent_score, group_size_score_value)
    return (final_score, warnings)

def weighted_score(scores: dict, weights: dict) -> float:
    sum_weighted_scores = sum(scores[criterion] * weight for criterion, weight in weights.items())
    final_weighted_score = sum_weighted_scores / 100
    return final_weighted_score

def risk_level(score: float, levels: dict) -> str:
    if score < levels["medium"]:
        return "Low"
    elif score >= levels["medium"] and score < levels["high"]:
        return "Medium"
    else:
        return "High"

def risk_triggers(entity_status: str | None, sanctions_status: str, media_report: dict) -> list[str]:
    triggers = []
    if entity_status != "ACTIVE":
        triggers.append("T1")
    if sanctions_status == "possible_match":
        triggers.append("T2")
    finding_match = any(finding["severity"] == "high" and is_confirmed(finding) for finding in media_report["findings"])
    if finding_match:
        triggers.append("T3")
    return triggers

def final_level(level: str, triggers: list, sanctions_status: str, media_status: str) -> tuple[str, str | None]:
    statuses = [sanctions_status, media_status]
    if "failed" in statuses:
        return ("not_computable", None)
    if triggers:
        level = "High"
    warning = None
    if "partial" in statuses:
        next_level = {"Low": "Medium", "Medium": "High", "High": "High"}
        level = next_level[level]
        warning = "Warning: partial coverage, the risk level was raised"
    return (level, warning)
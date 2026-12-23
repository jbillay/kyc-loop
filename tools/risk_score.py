import json
from datetime import date

from models import ChildrenLinks, EntityDetails, ParentLink, RiskAssessment, RiskFactor
from session import Session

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
        return (scores["black"], f"Warning: the country {country_code} is on the FATF black list")
    if country_code in country_risk_table["grey"]:
        return (scores["grey"], f"Warning: the country {country_code} is on the FATF grey list")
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

def risk_triggers(session: Session) -> list[str]:
    triggers = []
    if session.entity_details and session.entity_details.status != "ACTIVE":
        triggers.append("T1")
    if session.screening and session.screening.global_status == "possible_match":
        triggers.append("T2")
    if session.media_report:
        finding_match = any(finding.get("severity") == "high" and is_confirmed(finding) for finding in session.media_report.get("findings", []))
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

def missing_signals(session: Session) -> list[str]:
    missings = []
    if session.media_report is None or session.media_report["status"] == "failed":
        missings.append("adverse_media")
    if session.screening is None or session.screening.global_status == "failed":
        missings.append("sanctions")
    if session.entity_details is None:
        missings.append("entity_details")
    return missings

def load_risk_tables() -> dict:
    risk_file_list = {
        "country": "data/country_risk.json",
        "media": "data/media_risk.json",
        "legal_form": "data/legal_form_risk.json",
        "complexity": "data/complexity_risk.json",
        "risk_weights": "data/risk_weights.json"
    }
    tables = {}
    for name, filepath in risk_file_list.items():
        with open(filepath, encoding="utf-8") as file:
            tables[name] = json.load(file)
    return tables

def entity_country_score(details: EntityDetails, country_risk_table) -> tuple[int, list[str]]:
    warnings = []
    legal_country = details.legal_address.country if details.legal_address else None
    hq_country = details.headquarters_address.country if details.headquarters_address else None
    (final_score, warning) = country_risk_score(legal_country, country_risk_table)
    if warning:
        warnings.append(warning)
    (hq_score, warning) = country_risk_score(hq_country, country_risk_table)
    final_score = max(hq_score, final_score)
    if warning:
        warnings.append(warning)
    return (final_score, warnings)

def compute_risk(session: Session, tables: dict, today: date) -> RiskAssessment:
    missings = missing_signals(session)
    triggers = risk_triggers(session)
    warnings = []
    if missings:
        return RiskAssessment(level="not_computable", score=None, factors=[], triggers=triggers, warnings=[], missing=missings)
    identity = session.entity_details.identity
    category = identity.category if identity else None
    creation_date = identity.creation_date if identity else None
    (country_score_outcome, country_warnings) = entity_country_score(session.entity_details, tables["country"])
    warnings.extend(country_warnings)
    (media_score_outcome, media_warnings) = media_score(session.media_report, tables["media"])
    warnings.extend(media_warnings)
    (legal_form_score_outcome, legal_form_warnings) = legal_form_score(category, tables["legal_form"])
    if legal_form_warnings:
        warnings.append(legal_form_warnings)
    (complexity_score_outcome, complexity_warnings) = complexity_score(session.entity_details, tables["complexity"])
    warnings.extend(complexity_warnings)
    (age_score_outcome, age_warnings) = age_score(creation_date, today)
    if age_warnings:
        warnings.append(age_warnings)
    scores = { "country": country_score_outcome, "media": media_score_outcome, "legal_form": legal_form_score_outcome, "complexity": complexity_score_outcome, "age": age_score_outcome }
    weighted_score_outcome = weighted_score(scores, tables["risk_weights"]["weights"])
    weights = tables["risk_weights"]["weights"]
    factors = []
    for name, weight in weights.items():
        factors.append(RiskFactor(name=name, score=scores[name], weight=weight))
    level = risk_level(weighted_score_outcome, tables["risk_weights"]["levels"])
    (level, coverage_warning) = final_level(level, triggers, session.screening.global_status, session.media_report["status"])
    if coverage_warning:
        warnings.append(coverage_warning)
    warnings = list(dict.fromkeys(warnings))
    return RiskAssessment(level=level, score=weighted_score_outcome, factors=factors, triggers=triggers, warnings=warnings, missing=missings)

def risk_score(session: Session) -> RiskAssessment:
    tables = load_risk_tables()
    today_date = date.today()
    return compute_risk(session, tables, today_date)

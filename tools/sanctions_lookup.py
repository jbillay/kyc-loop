import json
from difflib import SequenceMatcher

import config
from models import SanctionsHit, SanctionsResult

def sanctions_lookup(name: str) -> SanctionsResult:
    try:
        with open(config.SANCTIONS_INDEX_PATH, encoding="utf-8") as f:
            entries = json.load(f)
    except (OSError, json.JSONDecodeError):
        return SanctionsResult(query=name, status="failed", hits=[])

    hits = []
    for entry in entries:
        if not entry["names"]:
            continue
        scored = []
        for listed in entry["names"]:
            matcher = SequenceMatcher(None, name.lower(), listed.lower())
            if matcher.quick_ratio() < config.SANCTIONS_THRESHOLD:
                continue
            scored.append((matcher.ratio(), listed))
        if not scored:
            continue
        best_score, best_name = max(scored)
        if best_score >= config.SANCTIONS_THRESHOLD:
            hits.append(SanctionsHit(entry_id=entry["id"], listed_name=best_name, score=best_score, sources=entry["sources"], programs=entry["programs"], evidences=entry["evidences"]))
    if hits:
        status = "possible_match"
    else:
        status = "clear"
    return SanctionsResult(query=name, status=status, hits=hits)
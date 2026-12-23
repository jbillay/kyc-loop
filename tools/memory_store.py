import json
from dataclasses import asdict
from pathlib import Path
from models import InvestigationRecord

def read_all(path: Path) -> list[dict]:
    if not path.exists():
        return []
    with open(path, encoding="utf-8") as file:
        return json.load(file)
    
def load_investigations(lei: str, path: Path) -> list[InvestigationRecord]:
    previous_investigations = []
    for data in read_all(path):
        if data["lei"] == lei:
            previous_investigations.append(InvestigationRecord(**data))
    return previous_investigations

def save_investigation(record: InvestigationRecord, path: Path) -> None:
    records = read_all(path)
    records.append(asdict(record))
    with open(path, "w", encoding="utf-8") as file:
        json.dump(records, file, ensure_ascii=False, indent=2)

def format_investigations(records: list[InvestigationRecord]) -> str:
    if not records:
        return "No previous investigation for this entity."
    lines = []
    for record in records:
        triggers = ", ".join(record.triggers) or "none"
        score = "none" if record.score is None else record.score
        decision = record.decision or "none"
        lines.append(f"- {record.date}: level {record.level}, score {score}, triggers: {triggers}, decision: {decision}")
    return "\n".join(lines)

def describe_history(lei: str, path: Path) -> str:
    try:
        records = load_investigations(lei, path)
        return format_investigations(records)
    except Exception:
        return "The investigation history could not be read. Do not say that this entity is new."
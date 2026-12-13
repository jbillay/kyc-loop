from pathlib import Path

SKILLS_DIR = Path(__file__).parent / "skills"

def load_skill(skill_name: str) -> str:
    path = SKILLS_DIR / skill_name / "SKILL.md"
    content = path.read_text(encoding="utf-8")
    parts = content.split("---", 2)  # Split into header and body
    if len(parts) > 2:
        # Remove the header part and return the body
        return parts[2].strip()
    else:
        raise ValueError(f"Skill {skill_name} has no valid header")
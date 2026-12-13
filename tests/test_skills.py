from skill_loader import load_skill
import pytest

def test_load_skill_returns_body_without_header():
    text = load_skill("adverse_media")
    assert text.startswith("# Role")   # starts with the first title of the body
    assert "name: adverse_media" not in text   # the header line "name: adverse_media" is absent

def test_load_skill_keeps_separators_in_body(tmp_path, monkeypatch):
    skill_dir = tmp_path / "demo"
    skill_dir.mkdir()
    (skill_dir / "SKILL.md").write_text("---\nname: demo\n---\n# Demo Skill\n---\nSecurity", encoding="utf-8")
    monkeypatch.setattr("skill_loader.SKILLS_DIR", tmp_path)
    text = load_skill("demo")
    assert text == "# Demo Skill\n---\nSecurity"

def test_load_skill_rejects_invalid_header(tmp_path, monkeypatch):
    skill_dir = tmp_path / "demo"
    skill_dir.mkdir()
    (skill_dir / "SKILL.md").write_text("---\nname: demo\n# Role", encoding="utf-8")
    monkeypatch.setattr("skill_loader.SKILLS_DIR", tmp_path)
    with pytest.raises(ValueError):
        load_skill("demo")
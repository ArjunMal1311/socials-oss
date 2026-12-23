"""The skills gallery in README.md matches the skill folders."""
import importlib.util
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("skills_readme", ROOT / "scripts/skills_readme.py")
sr = importlib.util.module_from_spec(spec)
spec.loader.exec_module(sr)


def make(root, listed, folders):
    (root / "docs").mkdir()
    skills = ", ".join(f'{{ id = "{i}", what = "Does {i}." }}' for i in listed)
    (root / "docs/skills.toml").write_text(f'hidden = []\n[[group]]\ntitle = "Looks"\nabout = ""\nskill = [{skills}]\n')
    for i in folders:
        (root / ".claude/skills" / i).mkdir(parents=True)
        (root / ".claude/skills" / i / "SKILL.md").write_text(f"---\nname: {i}\ndescription: Makes {i}. More words.\n---\n")
    (root / "README.md").write_text(f"top\n{sr.START}\nold\n{sr.END}\nbottom\n")


def test_the_readme_is_up_to_date():
    assert sr.updated(ROOT) == (ROOT / "README.md").read_text(encoding="utf-8"), "run: uv run python scripts/skills_readme.py"


def test_every_preview_belongs_to_a_listed_skill():
    listed = {s["id"] for g in sr.groups(ROOT) for s in g["skill"]}
    assert {p.stem for p in (ROOT / "docs/previews").iterdir()} <= listed


def test_a_new_folder_shows_up_on_its_own(tmp_path):
    make(tmp_path, ["one"], ["one", "two"])
    text = sr.updated(tmp_path)
    assert "**2 skills.**" in text and "### New" in text and "Makes two. |" in text and "old" not in text
    assert text.startswith("top\n") and text.endswith("\nbottom\n")


def test_a_preview_becomes_a_picture(tmp_path):
    make(tmp_path, ["one"], ["one"])
    (tmp_path / "docs/previews").mkdir()
    (tmp_path / "docs/previews/one.webp").write_bytes(b"x")
    assert 'src="docs/previews/one.webp"' in sr.updated(tmp_path)


def test_a_listed_skill_without_a_folder_is_refused(tmp_path):
    make(tmp_path, ["one", "gone"], ["one"])
    with pytest.raises(SystemExit, match="gone"):
        sr.updated(tmp_path)

"""Checks every skill under .claude/skills without its video dependencies:
the SKILL.md front matter, that each Python script compiles, and that every
bundled font ships with its licence."""

import json
import py_compile
import re
from pathlib import Path

import pytest

SKILLS = Path(__file__).resolve().parents[1] / ".claude" / "skills"
VENDORED = {"directing-stickman-videos"}  # third-party, checked upstream
SKIP_DIRS = {"node_modules", ".venv", "__pycache__", "output"}

skill_dirs = sorted(p for p in SKILLS.iterdir() if p.is_dir())
own_skills = [p for p in skill_dirs if p.name not in VENDORED]


def _front_matter(text: str) -> dict:
    m = re.match(r"^---\n(.*?)\n---\n", text, re.S)
    assert m, "SKILL.md must start with --- front matter ---"
    out = {}
    for line in m.group(1).splitlines():
        if ":" in line and not line.startswith(" "):
            k, v = line.split(":", 1)
            out[k.strip()] = v.strip()
    return out


def _files(skill: Path, pattern: str):
    for f in skill.rglob(pattern):
        if not SKIP_DIRS.intersection(f.relative_to(skill).parts):
            yield f


@pytest.mark.parametrize("skill", skill_dirs, ids=lambda p: p.name)
def test_skill_md_names_its_folder(skill):
    fm = _front_matter((skill / "SKILL.md").read_text())
    assert fm.get("name") == skill.name
    assert len(fm.get("description", "")) > 40


@pytest.mark.parametrize("skill", own_skills, ids=lambda p: p.name)
def test_python_scripts_compile(skill, tmp_path):
    for f in _files(skill, "*.py"):
        py_compile.compile(str(f), cfile=str(tmp_path / "x.pyc"), doraise=True)


@pytest.mark.parametrize("skill", own_skills, ids=lambda p: p.name)
def test_every_font_ships_its_licence(skill):
    for font in _files(skill, "*.[ot]tf"):
        family = font.stem.split("-")[0]
        assert (font.parent / f"OFL-{family}.txt").exists(), f"{font.name} has no OFL-{family}.txt"


@pytest.mark.parametrize("skill", own_skills, ids=lambda p: p.name)
def test_scripts_named_in_skill_md_exist(skill):
    text = (skill / "SKILL.md").read_text()
    for rel in set(re.findall(r"\bscripts/[\w./-]+\.(?:py|sh)\b", text)):
        assert (skill / rel).exists(), f"SKILL.md names {rel}, which is missing"


SCENE_SKILLS = ("paper-collage", "flat-glow", "storybook", "type-it-reel")


@pytest.mark.parametrize("rel", ["assets/base.js", "scripts/render.py", "scripts/sound.py"])
def test_scene_skills_share_one_engine(rel):
    """Each scene skill works on its own, so the engine is copied into all four; the copies must not drift apart."""
    assert len({(SKILLS / s / rel).read_bytes() for s in SCENE_SKILLS}) == 1


@pytest.mark.parametrize("skill", SCENE_SKILLS[:3])
def test_every_scene_cue_has_a_sound(skill):
    for scene in (SKILLS / skill / "examples").glob("*.js"):
        cues = set(re.findall(r"\[[\d.]+, '(\w+)'\]", scene.read_text().split("setup(")[0].split("draw(")[0]))
        reel = json.loads((SKILLS / "type-it-reel/examples/three-styles.json").read_text())
        own = json.loads(scene.with_suffix(".sound.json").read_text())
        assert cues and cues <= set(own["effects"]) and cues <= set(reel["effects"])


KIT_SKILLS = ("anthropic", "dan-koe", "kurzgesagt", "low-poly", "minecraft", "ps2", "roblox", "sims", "vox", "zach-d-films")
BUNDLED = KIT_SKILLS + ("animate", "clipify", "pixelfx", "reanimate", "rossark-motion-skill", "manim-composer", "manimce-best-practices")


@pytest.mark.parametrize("skill", BUNDLED)
def test_bundled_skill_keeps_its_licence_and_credit(skill):
    assert any("MIT" in f.read_text() for f in (SKILLS / skill).glob("LICENSE*"))
    assert skill in (SKILLS.parents[1] / "NOTICE").read_text()


def test_kit_is_where_its_skills_look_for_it():
    kit = SKILLS.parent / "kit"
    assert all((kit / f).exists() for f in ("anim.py", "setup.sh", "words.py", "package.json"))
    for font in (kit / "fonts").glob("*.woff2"):
        family = re.split(r"-(?:latin-)?\d", font.stem)[0].replace("-", "").lower()
        assert (kit / "fonts" / f"OFL-{family}.txt").exists(), font.name


@pytest.mark.parametrize("skill", BUNDLED)
def test_bundled_skill_links_resolve(skill):
    for md in (SKILLS / skill).rglob("*.md"):
        for link in re.findall(r"\]\((?!https?:|#|mailto:)([\w./-]+\.(?:md|py|js|mjs|ts|sh|html|json))\)", md.read_text()):
            assert (md.parent / link).exists(), f"{md.relative_to(SKILLS)} links to {link}, which is missing"

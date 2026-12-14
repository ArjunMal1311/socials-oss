"""The stickman-video skill's make_brief.py: a saved script becomes a brief for the stickman video skill.
Run: uv run pytest .claude/skills/stickman-video/tests"""
import importlib.util
import json
from pathlib import Path

_spec = importlib.util.spec_from_file_location("make_brief", Path(__file__).resolve().parents[1] / "scripts" / "make_brief.py")
sm = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(sm)


def test_beats_in_spoken_order_with_directions_split_out():
    beats = {"close": "Save this one.", "beat_10": "Tenth.", "beat_2": "Second [screen: terminal diff]",
             "hook": "Stop scrolling.", "beat_1": "First."}
    lines = sm.lines_from_beats(beats)
    assert lines == ["Stop scrolling.", "First.", "Second [screen: terminal diff]", "Tenth.", "Save this one."]
    narration, notes = sm.narration_and_notes(lines)
    assert narration == ["Stop scrolling.", "First.", "Second", "Tenth.", "Save this one."]
    assert notes == ["screen: terminal diff"]


def test_generated_named_beats_in_spoken_order_whatever_the_stored_order():
    stored = {"ctaClose": "G", "contrast": "D", "hook": "A", "insight": "E", "problem": "B", "ctaSeed": "F", "reveal": "C"}
    assert sm.lines_from_beats(stored) == ["A", "B", "C", "D", "E", "F", "G"]


def test_beats_as_json_text_list_and_verbal_hook():
    assert sm.lines_from_beats(json.dumps({"beat_1": "One."}), hook="Hook.") == ["Hook.", "One."]
    assert sm.lines_from_beats([{"line": "A."}, {"text": "B."}, "C."], hook="H.") == ["H.", "A.", "B.", "C."]
    assert sm.lines_from_beats(None, hook="Only.") == ["Only."]


def test_payload_lines_skip_blanks():
    payload = {"hook": "Hook.", "beats": ["One.", " ", "Two."], "close": ""}
    assert sm.lines_from_payload(payload) == ["Hook.", "One.", "Two."]


def test_brief_has_script_word_for_word_style_and_output():
    brief = sm.build_brief(["Line one.", "Line two."], ["screen: a laptop"], "b9", on_screen_hook="No face",
                           out_dir="/x/out")
    assert "Use the directing-stickman-videos skill" in brief
    assert "Style: B9 Whiteboard Animation. Format: 9:16 only." in brief
    assert "Script (narration, word for word):\nLine one.\nLine two.\n" in brief
    assert "- screen: a laptop" in brief and "Text on screen in the first seconds: No face" in brief
    assert "/x/out/final.mp4" in brief and "non-interactive" not in brief
    assert "non-interactive" in sm.build_brief(["a"], [], unattended=True)


def test_main_from_file_writes_brief_and_narration(tmp_path, capsys, monkeypatch):
    monkeypatch.setattr(sm, "skill_installed", lambda root=None: None)
    script = tmp_path / "s.json"
    script.write_text(json.dumps({"idea_id": "abcdef1234", "hook": "Hook [screen: phone].", "beats": ["One."],
                                  "close": "Bye.", "on_screen_hook": "big text"}))
    assert sm.main(["p", "--file", str(script), "--out", str(tmp_path / "o")]) == 0
    assert (tmp_path / "o" / "narration.txt").read_text() == "Hook.\nOne.\nBye.\n"
    brief = (tmp_path / "o" / "brief.md").read_text()
    assert "- screen: phone" in brief and "big text" in brief
    out = capsys.readouterr().out
    assert "costs nothing" in out.lower() or "nothing (no model" in out
    assert "not found" in out and "make the stickman video from" in out


def test_main_needs_exactly_one_source(capsys):
    assert sm.main(["p"]) == 1
    assert sm.main(["p", "abc", "--file", "x.json"]) == 1


def test_skill_installed_finds_repo_copy(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    assert sm.skill_installed(str(tmp_path)) is None
    d = tmp_path / ".claude" / "skills" / sm.SKILL_NAME
    d.mkdir(parents=True)
    (d / "SKILL.md").write_text("x")
    assert sm.skill_installed(str(tmp_path)) == str(d)


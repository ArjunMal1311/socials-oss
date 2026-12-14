"""Part of the stickman-video skill, not of socials: turns a script into a brief for the bundled
directing-stickman-videos skill (by its authors at https://github.com/doorlessai/stickman-video-director, MIT), which
draws a voiced, captioned whiteboard video from it on your own machine. It reads socials' saved scripts through the
socials package, so run it from the repo root with `uv run`:

    uv run python .claude/skills/stickman-video/scripts/make_brief.py <profile> <idea-id>
    uv run python .claude/skills/stickman-video/scripts/make_brief.py <profile> --file script.json
        [--style B9] [--ratio 9:16] [--language English] [--unattended] [--out DIR]

Writes <out>/brief.md (what you hand the skill) and <out>/narration.txt (the spoken words alone). The default
out is tmp/stickman/<idea-id>/. This step calls no model and no paid API: it costs nothing.
"""
import argparse
import json
import os
import re
import sys
from typing import Any, Dict, List, Optional, Tuple

from pathlib import Path

ROOT = str(Path(__file__).resolve().parents[4])   # the repo: .claude/skills/stickman-video/scripts/<this file>
SKILL_NAME = "directing-stickman-videos"
SKILL_REPO = "https://github.com/doorlessai/stickman-video-director"
DEFAULT_STYLE = "B9"
STYLE_NAMES = {
    "B1": "Minimal Line Art", "B2": "Colorful Hand-Drawn", "B3": "Retro TV", "B4": "Survival Thriller",
    "B5": "Avatar Explainer", "B6": "Dynamic Meme", "B7": "Pixel Theater", "B8": "Greek Mythology",
    "B9": "Whiteboard Animation", "B10": "Slice of Life",
}
DIRECTION = re.compile(r"\[([^\]]*)\]")
UNATTENDED = ("This is a non-interactive run: there is nobody to answer questions. Take every choice yourself, following "
              "the skill's own defaults, and do not stop for approval.")


def _split(text: str) -> Tuple[str, List[str]]:
    """(spoken words, [directions]) for one script line: `[screen: ...]` parts are directions, not narration."""
    notes = [n.strip() for n in DIRECTION.findall(text) if n.strip()]
    spoken = re.sub(r"\s+", " ", DIRECTION.sub(" ", text)).strip()
    spoken = re.sub(r"\s+([.,!?;:])", r"\1", spoken)
    return spoken, notes


def _line_text(value: Any) -> str:
    if isinstance(value, dict):
        for key in ("line", "text", "dialogue", "spoken", "voiceover", "narration"):
            if value.get(key):
                return str(value[key])
        return ""
    return "" if value is None else str(value)


# The script generator's beats in spoken order. Postgres JSONB does not keep key order, so order comes from here.
GENERATED_ORDER = ("hook", "problem", "reveal", "contrast", "insight", "ctaSeed", "ctaClose")


def _beat_order(keys: List[str]) -> List[str]:
    """Keys in spoken order: hook, beat_1..beat_N by number, the generator's named beats, unknown keys as stored,
    then close / ctaClose."""
    def rank(item: Tuple[int, str]) -> Tuple[int, int]:
        position, key = item
        if key == "hook":
            return (0, 0)
        if key in ("close", "ctaClose"):
            return (2, 0)
        number = re.fullmatch(r"beat_?(\d+)", key)
        if number:
            return (1, int(number.group(1)))
        if key in GENERATED_ORDER:
            return (1, 1000 + GENERATED_ORDER.index(key))
        return (1, 2000 + position)
    return [key for _, key in sorted(enumerate(keys), key=rank)]


def lines_from_beats(script_beats: Any, hook: Optional[str] = None) -> List[str]:
    """The script's lines in spoken order from a `scripts.script_beats` value: a dict (hook, beat_1.., close)
    or a list. `hook` (verbal_hook) leads when the beats do not hold one."""
    if isinstance(script_beats, str):
        try:
            script_beats = json.loads(script_beats)
        except ValueError:
            script_beats = [script_beats]
    lines: List[str] = []
    if isinstance(script_beats, dict):
        if hook and not script_beats.get("hook"):
            lines.append(hook)
        lines += [_line_text(script_beats[k]) for k in _beat_order(list(script_beats))]
    elif isinstance(script_beats, list):
        lines = ([hook] if hook else []) + [_line_text(b) for b in script_beats]
    elif hook:
        lines = [hook]
    return [line for line in lines if line and line.strip()]


def lines_from_payload(payload: Dict[str, Any]) -> List[str]:
    """Lines from a write-script JSON file: hook, beats, close."""
    lines = [payload.get("hook") or ""] + [_line_text(b) for b in payload.get("beats") or []] + [payload.get("close") or ""]
    return [line for line in lines if line and str(line).strip()]


def narration_and_notes(lines: List[str]) -> Tuple[List[str], List[str]]:
    spoken, notes = [], []
    for line in lines:
        words, directions = _split(str(line))
        if words:
            spoken.append(words)
        notes += directions
    return spoken, notes


def build_brief(narration: List[str], notes: List[str], style: str = DEFAULT_STYLE, ratio: str = "9:16",
                language: str = "English", on_screen_hook: str = "", unattended: bool = False,
                out_dir: str = "out") -> str:
    style = style.upper()
    name = STYLE_NAMES.get(style, "")
    parts = [f"Use the {SKILL_NAME} skill to make this video.", "",
             f"Style: {style}{(' ' + name) if name else ''}. Format: {ratio} only. Language: {language}. "
             "Voice: the skill's default free edge-tts voice.", "",
             "Script (narration, word for word):", *narration]
    if on_screen_hook:
        parts += ["", f"Text on screen in the first seconds: {on_screen_hook}"]
    if notes:
        parts += ["", "Visual notes from the script (ideas for what to draw; never spoken):", *[f"- {n}" for n in notes]]
    parts += [""]
    if unattended:
        parts += [UNATTENDED]
    parts += [f"Put the finished MP4 at {out_dir}/final.mp4 and write {out_dir}/NOTES.md listing what you did, which "
              "checks you ran and their results."]
    return "\n".join(parts) + "\n"


def skill_installed(root: Optional[str] = None) -> Optional[str]:
    """Where the stickman skill is installed (this repo's .claude/skills, then ~/.claude/skills), or None."""
    for base in (os.path.join(root or ROOT, ".claude", "skills"),
                 os.path.join(os.path.expanduser("~"), ".claude", "skills")):
        path = os.path.join(base, SKILL_NAME)
        if os.path.isfile(os.path.join(path, "SKILL.md")):
            return path
    return None


def load_saved(profile: str, idea_prefix: str) -> Tuple[str, Dict[str, Any]]:
    """(full idea id, script row) for the script saved for this idea. Raises ValueError when there is none."""
    try:
        from socials.db.ideas import InstagramIdeasStorage
        from socials.db.scripts import InstagramScriptsStorage
    except ImportError:
        raise ValueError("socials is not importable: run this from the socials repo with `uv run python ...`, or use --file")
    idea_id = InstagramIdeasStorage(profile).resolve_idea_id(profile, idea_prefix)
    row = InstagramScriptsStorage(profile).get_script_by_idea(idea_id)
    if not row:
        raise ValueError(f"idea {idea_id[:8]} has no script yet: run `socials instagram {profile} script {idea_id[:8]}` "
                         "or the write-script skill first")
    return idea_id, row


def main(argv: Optional[List[str]] = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    p = argparse.ArgumentParser(prog="make_brief.py", description=__doc__.split("\n")[0])
    p.add_argument("profile")
    p.add_argument("idea", nargs="?", help="idea id (or its first characters) whose saved script to use")
    p.add_argument("--file", help="a script JSON written by the write-script skill, instead of an idea id")
    p.add_argument("--style", default=DEFAULT_STYLE, help="the skill's style code; the bundled copy has B9 (whiteboard), "
                   "which needs no paid API; other styles need the full skill")
    p.add_argument("--ratio", default="9:16")
    p.add_argument("--language", default="English")
    p.add_argument("--unattended", action="store_true", help="tell the skill to take every choice itself")
    p.add_argument("--out", help="folder for brief.md and the video (default tmp/stickman/<idea-id>)")
    a = p.parse_args(argv)

    if bool(a.idea) == bool(a.file):
        print("Give an idea id or --file <script.json> (one of them).")
        return 1
    if a.file:
        with open(a.file, encoding="utf-8") as f:
            payload = json.load(f)
        lines, on_screen = lines_from_payload(payload), payload.get("on_screen_hook") or ""
        label = str(payload.get("idea_id") or os.path.splitext(os.path.basename(a.file))[0])[:8]
    else:
        try:
            idea_id, row = load_saved(a.profile, a.idea)
        except ValueError as e:
            print(e)
            return 1
        lines = lines_from_beats(row.get("script_beats"), row.get("verbal_hook"))
        on_screen, label = row.get("written_hook") or "", idea_id[:8]

    narration, notes = narration_and_notes(lines)
    if not narration:
        print("The script has no spoken lines to narrate.")
        return 1
    out = os.path.abspath(a.out or os.path.join(ROOT, "tmp", "stickman", label))
    os.makedirs(out, exist_ok=True)
    brief = build_brief(narration, notes, a.style, a.ratio, a.language, on_screen, a.unattended, os.path.join(out, "out"))
    with open(os.path.join(out, "brief.md"), "w", encoding="utf-8") as f:
        f.write(brief)
    with open(os.path.join(out, "narration.txt"), "w", encoding="utf-8") as f:
        f.write("\n".join(narration) + "\n")

    words = sum(len(line.split()) for line in narration)
    print(f"Brief: {out}/brief.md ({len(narration)} lines, {words} words, about {words / 2.6:.0f} s of narration)")
    print("Cost of this step: nothing (no model, no paid API).")
    installed = skill_installed()
    if not installed:
        print("Stickman skill: not found in .claude/skills/directing-stickman-videos (restore it with "
              "`git checkout -- .claude/skills`).")
    elif not os.path.isdir(os.path.join(installed, "node_modules")):
        print("Stickman skill: not set up yet. Run `bash .claude/skills/stickman-video/scripts/setup.sh` once.")
    if a.style.upper() != DEFAULT_STYLE:
        print(f"Style {a.style.upper()}: the bundled copy only carries B9's references; install the full skill from "
              f"{SKILL_REPO} for other styles.")
    print(f"Next, in Claude Code from this folder: \"make the stickman video from {out}/brief.md\" "
          "(the stickman-video skill).")
    return 0


if __name__ == "__main__":
    sys.exit(main())

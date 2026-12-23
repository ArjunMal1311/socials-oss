"""Prints a saved script the way it is said on camera, then how to film it and what to do after."""
from typing import Any, Dict

FILMING = """Film it:
  - phone upright (9:16), light on your face, not behind you
  - phone close enough to hear you well, a little space above your head
  - one take; leave the pauses and mistakes in, they are cut later
  - save it as takes/<name>.mp4 in this folder
Then ask Claude Code: "use filler-cut on takes/<name>.mp4", and "use bold-caption-edit" on the clean clip.
No camera? Ask for "a stickman video of idea {idea}"."""


def _text(value: Any) -> str:
    if isinstance(value, dict):
        return " | ".join(f"{k}: {_text(v)}" for k, v in value.items() if v not in (None, "", [], {}))
    if isinstance(value, list):
        return " ".join(_text(v) for v in value)
    return str(value).strip()


def script_text(row: Dict[str, Any]) -> str:
    """The script as plain text; lines the row doesn't have are left out."""
    from socials.pipeline.script.script_generator import _load_json_field
    hook, beats = _text(row.get("verbal_hook") or ""), _load_json_field(row.get("script_beats"))
    lines = [f"ON SCREEN  {_text(row['written_hook'])}"] if row.get("written_hook") else []
    lines += [f"SAY        {hook}"] if hook else []
    parts = list(beats.values()) if isinstance(beats, dict) else beats if isinstance(beats, list) else [beats] if beats else []
    lines += [f"           {t}" for t in map(_text, parts) if t and t != hook]
    lines += [f"CAPTION    {_text(row['caption'])}"] if row.get("caption") else []
    lines += [f"COMMENT    {_text(row['manychat_trigger'])}"] if row.get("manychat_trigger") else []
    return "\n".join(lines)


def show(row: Any, idea_id: str) -> None:
    if isinstance(row, dict) and (text := script_text(row)):
        print(f"\n{text}\n\n{FILMING.format(idea=str(idea_id)[:8])}")

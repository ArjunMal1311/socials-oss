"""map-timeline: example pictures are credited, and whatever the user has not attached is named."""
import importlib.util
import json
from pathlib import Path

import pytest

SKILL = Path(__file__).resolve().parents[1] / ".claude/skills/map-timeline"
_spec = importlib.util.spec_from_file_location("map_timeline_render", SKILL / "scripts/render.py")
render = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(render)


def _write(tmp_path, **change):
    for name in ("map.jpg", "a.png", "b.png"):
        (tmp_path / name).write_bytes(b"x")
    spec = {"map": "map.jpg", "focus": [0.3, 0.4], "place": "Here", "pictures": ["a.png", {"src": "b.png", "w": 0.4}],
            "caption": "what changed?", "dates": [{"year": 1900 + i, "label": f"thing {i}"} for i in range(3)], **change}
    path = tmp_path / "t.json"
    path.write_text(json.dumps(spec))
    return path


def test_every_example_picture_is_credited():
    credits = (SKILL / "example/CREDITS.md").read_text()
    pictures = [f.name for f in (SKILL / "example").iterdir() if f.suffix not in (".md", ".json")]
    assert pictures and all(f"`{name}`" in credits for name in pictures)


def test_the_example_loads():
    spec, sound = render.load(SKILL / "example/timeline.json")
    assert len(spec["pictures"]) == 2 and sound is None


def test_a_good_spec_loads(tmp_path):
    spec, sound = render.load(_write(tmp_path))
    assert spec["map"] == tmp_path / "map.jpg" and spec["pictures"][1]["w"] == 0.4 and spec["dates"][0]["year"] == "1900" and sound is None


@pytest.mark.parametrize("change, says", [
    ({"map": None}, "map picture is missing: ask the user"),
    ({"pictures": []}, "1 to 4 files: ask the user"),
    ({"pictures": ["gone.png"]}, "picture 1 was not found"),
    ({"sound": "gone.mp3"}, "sound file was not found"),
    ({"focus": [2, 0]}, "focus"),
    ({"zoom": 20}, "zoom"),
    ({"caption": "x" * 29}, "caption"),
    ({"dates": [{"year": "1900", "label": "one"}]}, "3 to 7"),
])
def test_what_is_missing_is_named(tmp_path, change, says):
    with pytest.raises(SystemExit) as e:
        render.load(_write(tmp_path, **change))
    assert says in str(e.value)

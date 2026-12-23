"""reel-check: faults in the file, and the check on its report."""
import importlib.util
import shutil
import subprocess
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / ".claude/skills/reel-check/scripts/reel_check.py"
spec = importlib.util.spec_from_file_location("reel_check", SCRIPT)
rc = importlib.util.module_from_spec(spec)
spec.loader.exec_module(rc)

GOOD = {"width": 1080, "height": 1920, "seconds": 30.0, "sound": True, "lufs": -14.0, "silences": [], "first_frame_light": 90}
VIEWS = {"AAA111bbb": 21198}
LINK = "[21,198 views](https://www.instagram.com/reel/AAA111bbb/)"
REPORT = f"""## Faults in the file
None

## Different from your best reels
### The first line is slower
At 0:00 the topic comes late. Your reel with {LINK} names it at once.

## Same as your best reels
The layout.

## What this cannot tell
It compares 6 reels and does not predict.
"""


def test_a_good_file_has_no_faults():
    assert rc.faults(GOOD) == []


@pytest.mark.parametrize("change, words", [
    ({"width": 1920, "height": 1080}, "not 9:16"),
    ({"width": 540, "height": 960}, "export at 1080x1920"),
    ({"first_frame_light": 3}, "almost black"),
    ({"sound": False}, "no sound"),
    ({"lufs": -31.0}, "too quiet"),
    ({"lufs": -4.0}, "too loud"),
    ({"lufs": -70.0}, "silent"),
    ({"silences": [[0.0, 0.9]]}, "first 0.9 s"),
    ({"silences": [[12.0, 13.5]]}, "silence at 0:12"),
])
def test_each_fault_is_found(change, words):
    found = rc.faults({**GOOD, **change})
    assert len(found) == 1 and words in found[0]


def test_short_pauses_and_a_quiet_ending_are_fine():
    assert rc.faults({**GOOD, "silences": [[0.0, 0.2], [5.0, 5.6], [28.0, 30.0]]}) == []


def test_a_right_report_passes():
    assert rc.problems(REPORT, {**GOOD, "faults": []}, VIEWS) == []


@pytest.mark.parametrize("old, new, words", [
    ("## What this cannot tell", "## Notes", "section missing"),
    ("0:00", "the start", "needs a time"),
    ("0:00", "4:10", "needs a time"),
    ("21,198 views", "50,000 views", "has 21,198 views"),
    (LINK, "the best one", "needs a link"),
    ("AAA111bbb", "ZZZ999yyy", "not one of the reels"),
    ("The layout.", "This will get 10k views.", "promises a number"),
])
def test_a_wrong_report_is_refused(old, new, words):
    assert any(words in p for p in rc.problems(REPORT.replace(old, new), {**GOOD, "faults": []}, VIEWS))


def test_a_fault_left_out_is_refused():
    assert any("not in the report" in p for p in rc.problems(REPORT, {**GOOD, "faults": ["the file has no sound"]}, VIEWS))


@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="needs ffmpeg")
def test_facts_from_a_real_file(tmp_path):
    video = tmp_path / "v.mp4"
    subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=black:s=360x640:r=30:d=3", "-f", "lavfi", "-i",
                    "sine=d=3,volume=enable='lt(t,1)':volume=0", "-shortest", str(video)], check=True)
    f = rc.facts(video)
    assert (f["width"], f["height"], f["fps"], f["sound"]) == (360, 640, 30.0, True)
    text = " ".join(rc.faults(f))
    assert "almost black" in text and "nothing is heard for the first 1.0 s" in text and "export at 1080x1920" in text


def test_a_missing_picture_stops_the_check(tmp_path):
    pytest.importorskip("PIL")
    with pytest.raises(SystemExit):
        rc.picture(tmp_path / "out.jpg", [("best", tmp_path / "gone")])


def test_a_first_reel_needs_no_other_reels():
    first = "## Faults in the file\nNone\n\n## What this cannot tell\nThere was nothing to compare with.\n"
    assert rc.problems(first, {**GOOD, "faults": []}, {}, compared=False) == []
    assert rc.groups(None)["best"] == []

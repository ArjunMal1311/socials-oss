"""Talking-clip skills: an HDR phone clip works and keeps its colours, and filler-cut catches a restart around an "uh"."""
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

SKILLS = Path(__file__).resolve().parents[1] / ".claude/skills"
CLEAN = SKILLS / "filler-cut/scripts/clean.py"
CUTTERS = [p for p in [*sorted(SKILLS.glob("*/scripts/prep.py")), CLEAN] if "concat=n={len(segs)}:v=1" in p.read_text()]
HELPERS = re.compile(r"^def probe\(clip\):.*?(?=^def (?!sdr\())", re.S | re.M)
needs_ffmpeg = pytest.mark.skipif(not shutil.which("ffmpeg"), reason="needs ffmpeg")


def _clip(path, transfer=None):
    video = ["-c:v", "libx264", "-pix_fmt", "yuv420p"]
    if transfer:
        video += ["-vf", f"setparams=color_primaries=bt2020:color_trc={transfer}:colorspace=bt2020nc:range=tv"]
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc2=s=90x160:r=30:d=2", "-f", "lavfi", "-i", "sine=d=2",
                    *video, "-c:a", "aac", "-shortest", str(path)], check=True)
    return path


def _video(path):
    out = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=pix_fmt,color_transfer", "-of", "json",
                          str(path)], capture_output=True, text=True, check=True).stdout
    return json.loads(out)["streams"][0]


def _clean(tmp_path, clip, spoken):
    (tmp_path / "assets").mkdir()
    words = [{"w": w, "s": round(0.1 + i * 0.25, 2), "e": round(0.3 + i * 0.25, 2)} for i, w in enumerate(spoken.split())]
    (tmp_path / "assets/words.json").write_text(json.dumps(words))
    subprocess.run([sys.executable, str(CLEAN), str(clip), str(tmp_path)], check=True, capture_output=True)
    return json.loads((tmp_path / "assets/report.json").read_text())


@pytest.mark.parametrize("path", CUTTERS, ids=lambda p: p.parts[-3])
def test_every_cutter_reads_and_converts_hdr_the_same_way(path):
    text = path.read_text()
    assert HELPERS.search(text)[0] == HELPERS.search(CLEAN.read_text())[0]
    assert "{sdr(clip)}" in text and ".split(\",\"))" not in text


@needs_ffmpeg
@pytest.mark.parametrize("spoken, kept", [
    ("I, uh, I want this", "I want this"),
    ("without, uh, um, without opening it", "without opening it"),
    ("we we want this", "we want this"),
    ("I want this", "I want this"),
])
def test_filler_cut_restarts(tmp_path, spoken, kept):
    report = _clean(tmp_path, _clip(tmp_path / "in.mp4"), spoken)
    assert " ".join(w["w"].strip(",") for w in report["words"]) == kept


@needs_ffmpeg
@pytest.mark.parametrize("transfer", ["arib-std-b67", "smpte2084"])
def test_hdr_clip_comes_out_in_normal_colours(tmp_path, transfer):
    if " zscale " not in subprocess.run(["ffmpeg", "-hide_banner", "-filters"], capture_output=True, text=True).stdout:
        pytest.skip("this ffmpeg has no zscale")
    clip = _clip(tmp_path / "in.mp4", transfer)
    assert _video(clip)["color_transfer"] == transfer
    _clean(tmp_path, clip, "so this works")
    assert _video(tmp_path / "assets/clean.mp4") == {"pix_fmt": "yuv420p", "color_transfer": "bt709"}

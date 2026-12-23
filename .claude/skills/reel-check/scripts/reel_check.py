"""reel-check: a checklist for a finished video before it is posted. It finds faults in the file and puts the video next to
the reels that did best and worst on the same account. It does not predict views (SKILL.md says why).

    reel_check.py new    <video.mp4> --against tmp/why-stuck/<handle>    facts, faults and pictures of the new video
    reel_check.py report <video.mp4> --against ...                       check report.md: shape, times, real view counts

`--against` is a finished why-stuck folder (own.json, look.json, video/). Leave it out for a first reel: then only the file is
checked. Nothing here spends money.
"""
import argparse
import importlib.util
import json
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

_WHY_STUCK = Path(__file__).resolve().parents[2] / "why-stuck/scripts/why_stuck.py"
if not _WHY_STUCK.exists():
    sys.exit("FAIL: reel-check needs the full repo: git clone https://github.com/ArjunMal1311/socials-oss")
_spec = importlib.util.spec_from_file_location("why_stuck", _WHY_STUCK)
ws = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(ws)

SECTIONS = ("## Faults in the file", "## Different from your best reels", "## Same as your best reels", "## What this cannot tell")
ROWS = 3                 # best and weak reels shown next to the new one
QUIET, LOUD = -20.0, -9.0          # LUFS; Instagram reels sit around -14
START_SILENCE, PAUSE = 0.4, 1.0    # seconds


def folder(a) -> Path:
    name = re.sub(r"[^\w-]+", "-", a.video.stem)
    return a.against / "checks" / name if a.against else Path("tmp/reel-check") / name


def clock(seconds: float) -> str:
    return f"{int(seconds) // 60}:{int(seconds) % 60:02d}"


def facts(video: Path) -> Dict[str, Any]:
    """Picture size, sound level and silences, read from the file."""
    probe = json.loads(ws.run("ffprobe", "-v", "quiet", "-show_entries", "stream=codec_type,width,height,avg_frame_rate:format=duration",
                              "-of", "json", str(video)) or "{}")
    streams = probe.get("streams") or []
    v = next((s for s in streams if s.get("codec_type") == "video"), None)
    if not v:
        ws.fail(f"{video} is not a readable video")
    top, bottom = (v.get("avg_frame_rate") or "0/1").split("/")
    out: Dict[str, Any] = {"seconds": round(float(probe["format"]["duration"]), 1), "width": v["width"], "height": v["height"],
                           "fps": round(float(top) / (float(bottom) or 1), 1), "sound": any(s.get("codec_type") == "audio" for s in streams)}
    light = re.findall(r"YAVG=([\d.]+)", ws.run("ffmpeg", "-hide_banner", "-t", "3", "-i", str(video), "-an", "-vf",
                                                "fps=2,scale=180:-2,signalstats,metadata=print", "-f", "null", "-"))
    if light:
        out["first_frame_light"] = round(float(light[0]))
    if out["sound"]:
        heard = ws.run("ffmpeg", "-hide_banner", "-i", str(video), "-vn", "-af", "silencedetect=n=-38dB:d=0.3,ebur128=peak=true", "-f", "null", "-")
        level = re.findall(r"I:\s+(-?[\d.]+) LUFS", heard)
        starts = [max(float(x), 0.0) for x in re.findall(r"silence_start: (-?[\d.]+)", heard)]
        ends = [float(x) for x in re.findall(r"silence_end: ([\d.]+)", heard)]
        ends += [out["seconds"]] * (len(starts) - len(ends))
        out["lufs"] = float(level[-1]) if level else None
        out["silences"] = [[round(s, 1), round(e, 1)] for s, e in zip(starts, ends)]
    return out


def faults(f: Dict[str, Any]) -> List[str]:
    """Things wrong with the file itself, whatever the content."""
    out = []
    if abs(f["width"] / f["height"] - 9 / 16) > 0.01:
        out.append(f"the picture is {f['width']}x{f['height']}, not 9:16: Instagram will add bars or crop it")
    elif f["width"] < 720:
        out.append(f"the picture is only {f['width']}x{f['height']}: export at 1080x1920")
    if f.get("first_frame_light") is not None and f["first_frame_light"] < 20:
        out.append("the first frame is almost black")
    if not f["sound"]:
        return out + ["the file has no sound"]
    if f.get("lufs") is not None and not QUIET <= f["lufs"] <= LOUD:
        out.append("the file is silent" if f["lufs"] <= -60 else
                   f"the sound is too {'quiet' if f['lufs'] < QUIET else 'loud'} ({f['lufs']:.0f} LUFS; aim for about -14)")
    for start, end in f.get("silences") or []:
        if start <= 0.05 and end >= START_SILENCE:
            out.append(f"nothing is heard for the first {end:.1f} s")
        elif end - start >= PAUSE and end < f["seconds"] - 0.5:
            out.append(f"{end - start:.1f} s of silence at {clock(start)}")
    return out


def groups(against: Path) -> Dict[str, Any]:
    if not against:
        return {"look": {"views": {}, "measured": {}}, "best": [], "weak": [], "top": []}
    own, look = ws.load(against / "own.json"), ws.load(against / "look.json")
    return {"own": own, "look": look, **{g: [c for c in look["groups"].get(g, []) if c in look["views"]] for g in ("best", "weak", "top")}}


def picture(path: Path, rows: List[tuple]) -> None:
    """Labelled rows of opening frames; each row is (label, frame path without the .N.jpg)."""
    from PIL import Image, ImageDraw, ImageFont
    font = ImageFont.load_default(size=26)
    im = Image.new("RGB", (1080, 424 * len(rows)), "white")
    d = ImageDraw.Draw(im)
    for i, (label, base) in enumerate(rows):
        d.text((8, i * 424 + 4), label, font=font, fill="black")
        for j in range(len(ws.FRAME_TIMES)):
            frame = Path(f"{base}.{j}.jpg")
            if not frame.exists():
                ws.fail(f"no picture for {Path(base).name}: is its video in {Path(base).parent}?")
            im.paste(Image.open(frame), (j * 216, i * 424 + 38))
    im.save(path, quality=85)
    print("picture:", path)


def cmd_new(a) -> None:
    g, out = groups(a.against), folder(a)
    out.mkdir(parents=True, exist_ok=True)
    f = facts(a.video)
    link = out / "new.mp4"
    link.unlink(missing_ok=True)
    link.symlink_to(a.video.resolve())
    m = {**ws.measure(link), **ws.hear({"new": link}).get("new", {})}
    data = {"video": str(a.video), "size": a.video.stat().st_size, **f, **m, "faults": faults(f)}
    vids = (a.against or out) / "video"
    shown = {name: [c for c in g[name] if (vids / f"{c}.mp4").exists()][:ROWS] for name in ("best", "weak")}
    for c in shown["best"] + shown["weak"]:
        if not (vids / f"{c}.0.jpg").exists():
            ws.measure(vids / f"{c}.mp4")
    picture(out / "opening.jpg", [("THE NEW VIDEO   at 0 / 0.6 / 1.4 / 2.2 / 3.0 s", out / "new")]
            + [(f"{name}   {g['look']['views'][c]:,} views   {c}", vids / c) for name in ("best", "weak") for c in shown[name]])
    ws.run("ffmpeg", "-v", "error", "-y", "-i", str(a.video), "-vf", f"fps={24 / max(f['seconds'], 1):.4f},scale=200:-2,tile=8x3",
           "-frames:v", "1", str(out / "whole.jpg"))
    print(f"picture: {out / 'whole.jpg'}  (the whole video, one frame every {f['seconds'] / 24:.1f} s)")
    try:
        from socials.ai import reel_digest
        said = reel_digest.speech(str(a.video))
        data["words"] = said and said["lines"]
    except ImportError:
        data["words"] = None
    ws.save(out / "check.json", data)
    med = {n: {k: ws.statistics.median(v) for k in ("seconds", "cuts_15s", "words_per_min")
               if (v := [g["look"]["measured"][c][k] for c in g[n] if k in g["look"]["measured"].get(c, {})])} for n in ("best", "weak", "top")}
    if not a.against:
        print("\nNothing to compare with yet, so only the file is checked.")
    print(f"\n{'':16}{'NEW':>8}{'BEST':>8}{'WEAK':>8}{'TOP':>8}")
    for key, label in (("seconds", "seconds"), ("cuts_15s", "cuts in 15 s"), ("words_per_min", "words a minute")):
        print(f"{label:16}{data.get(key, '-'):>8}" + "".join(f"{med[n].get(key, '-'):>8}" for n in ("best", "weak", "top")))
    print("sound:", f"{f['lufs']} LUFS" if f.get("lufs") is not None else "none")
    print("FAULTS IN THE FILE:", *(data["faults"] or ["none"]), sep="\n  - ")
    print("\nOPENING WORDS\n  new:", data.get("says", "(no speech heard)"))
    for n in ("best", "weak"):
        for c in shown[n]:
            print(f"  {n} {g['look']['views'][c]:,}:", g["look"]["measured"].get(c, {}).get("says", "(no speech heard)"))
    print("\nWHAT IS SAID, WITH TIMES")
    for start, _, text in data["words"] or []:
        print(f"  {clock(start)} {text}")


def problems(text: str, data: Dict[str, Any], views: Dict[str, int], compared: bool = True) -> List[str]:
    """What is wrong with a report. Without reels to compare with, only the first and last section are needed."""
    def part(name: str) -> str:
        m = re.search(re.escape(name) + r"\n(.*?)(?=\n## |\Z)", text, re.S)
        return m.group(1) if m else ""

    out = [f"section missing: {s}" for s in (SECTIONS if compared else SECTIONS[::3]) if s not in text]
    out += [f"this fault is not in the report, word for word: {f}" for f in data["faults"] if f not in part(SECTIONS[0])]
    points = re.split(r"^### ", part(SECTIONS[1]), flags=re.M)[1:]
    if len(points) > 3:
        out.append(f"{len(points)} differences; keep the 3 that matter most")
    for i, point in enumerate(points, 1):
        times = [int(a) * 60 + int(b) for a, b in re.findall(r"\b(\d{1,2}):(\d\d)\b", point)]
        if not times or max(times) > data["seconds"] + 1:
            out.append(f"difference {i} needs a time inside the video, like 0:03")
        if not re.search(ws.REEL_PATH, point):
            out.append(f"difference {i} needs a link to one of the compared reels")
    for label, code in re.findall(r"\[([^\]]*)\]\([^)]*" + ws.REEL_PATH + r"[^)]*\)", text):
        if code not in views:
            out.append(f"{code} is not one of the reels compared")
        elif label.replace(",", "").split()[:1] != [str(views[code])]:
            out.append(f"{code} has {views[code]:,} views; start the link text with that number, not {label!r}")
    if re.search(r"(?i)\b(?:will|should|could|expect\w*|likely)\b[^.\n]{0,40}\b\d[\d,.]*\s*[km]?\+?\s*(?:views|plays)", text):
        out.append("it promises a number of views; nobody can know that")
    return out


def cmd_report(a) -> None:
    path = folder(a) / "report.md"
    if not path.exists():
        ws.fail(f"{path} is missing")
    data = ws.load(folder(a) / "check.json")
    if data["size"] != a.video.stat().st_size:
        ws.fail("the video changed since `new` was run; run it again")
    bad = problems(path.read_text(encoding="utf-8"), data, groups(a.against)["look"]["views"], bool(a.against))
    if bad:
        ws.fail("; ".join(bad))
    print("PASS")


def main(argv: Optional[List[str]] = None) -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("new", "report"):
        p = sub.add_parser(name)
        p.add_argument("video", type=Path)
        p.add_argument("--against", type=Path, help="a finished why-stuck folder; leave out for a first reel")
    a = ap.parse_args(argv)
    if not a.video.exists():
        ws.fail(f"{a.video} does not exist")
    {"new": cmd_new, "report": cmd_report}[a.cmd](a)


if __name__ == "__main__":
    sys.exit(main())

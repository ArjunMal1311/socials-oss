#!/usr/bin/env python3
"""Render a map-timeline spec. The map, pictures and sound are the user's own files; none ship with this skill.

    python3 render.py --check                         what this computer has
    python3 render.py timeline.json --sheet s.jpg     12 frames on one image: look at this first
    python3 render.py timeline.json --out video.mp4   1080x1920 video
"""
import argparse
import base64
import json
import mimetypes
import shutil
import subprocess
import sys
import tempfile
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

SCENE = Path(__file__).with_name("scene.html")
SLOTS = {1: [(.5, .24, .62)], 2: [(.5, .23, .62), (.5, .78, .6)], 3: [(.5, .22, .6), (.29, .77, .46), (.73, .8, .46)],
         4: [(.28, .22, .46), (.73, .25, .46), (.28, .77, .46), (.73, .8, .46)]}


def load(path):
    """Read and check a spec. Every problem is listed at once, so the user can be asked for all of it in one message."""
    try:
        spec, base = json.loads(Path(path).read_text(encoding="utf-8")), Path(path).resolve().parent
    except (OSError, ValueError) as e:
        sys.exit(f"FAIL: could not read {path}: {e}")
    bad = []

    def attached(value, what):
        if not isinstance(value, str) or not value:
            bad.append(f"{what} is missing: ask the user to attach theirs")
        elif not (base / value).is_file():
            bad.append(f"{what} was not found at {base / value}: ask the user to attach theirs")
        else:
            return base / value

    def text(value, what, most):
        if not isinstance(value, str) or not value.strip() or len(value) > most:
            bad.append(f"{what} must be text of 1 to {most} characters")

    def number(value, low, high):
        return isinstance(value, (int, float)) and not isinstance(value, bool) and low <= value <= high

    spec["map"] = attached(spec.get("map"), "the map picture")
    pics = spec.get("pictures")
    if not isinstance(pics, list) or not 1 <= len(pics) <= 4:
        bad.append("pictures needs 1 to 4 files: ask the user to attach theirs")
        pics = []
    done = []
    for i, p in enumerate(pics):
        p = {"src": p} if isinstance(p, str) else p if isinstance(p, dict) else {}
        x, y, w = SLOTS[len(pics)][i]
        q = {"x": p.get("x", x), "y": p.get("y", y), "w": p.get("w", w), "src": attached(p.get("src"), f"picture {i + 1}")}
        if not all(number(q[k], 0.02, 1) for k in "xyw"):
            bad.append(f"picture {i + 1}: x, y and w go from 0.02 to 1")
        done.append(q)
    spec["pictures"] = done
    focus = spec.get("focus")
    if not isinstance(focus, list) or len(focus) != 2 or not all(number(v, 0, 1) for v in focus):
        bad.append("focus must be [across, down], each 0 to 1")
    if not number(spec.setdefault("zoom", 3), 1, 8):
        bad.append("zoom goes from 1 to 8")
    text(spec.get("place"), "place", 24)
    text(spec.get("caption"), "caption", 28)
    dates = spec.get("dates")
    if not isinstance(dates, list) or not 3 <= len(dates) <= 7:
        bad.append("dates needs 3 to 7 entries")
    else:
        for i, d in enumerate(dates):
            d = dates[i] = d if isinstance(d, dict) else {}
            if isinstance(d.get("year"), int):
                d["year"] = str(d["year"])
            text(d.get("year"), f"date {i + 1}: year", 12)
            text(d.get("label"), f"date {i + 1}: label", 34)
    sound = attached(spec["sound"], "the sound file") if spec.get("sound") else None
    if bad:
        sys.exit("FAIL:\n" + "\n".join(f"- {b}" for b in bad))
    spec.setdefault("accent", "#d8432b")
    spec.setdefault("paper", "#e9dfcc")
    spec["font"] = ", ".join(filter(None, [spec.get("font") and json.dumps(spec["font"]), "Georgia, 'Times New Roman', serif"]))
    spec["hand"] = ", ".join(filter(None, [spec.get("hand") and json.dumps(spec["hand"]), "'Segoe Print', 'Bradley Hand', 'Comic Neue', cursive"]))
    return spec, sound


def inline(path):
    kind = mimetypes.guess_type(path.name)[0] or "image/png"
    return f"data:{kind};base64," + base64.b64encode(path.read_bytes()).decode()


def page(spec):
    spec = {**spec, "map": inline(spec["map"]), "pictures": [{**p, "src": inline(p["src"])} for p in spec["pictures"]]}
    return f"<script>window.SPEC={json.dumps(spec).replace('</', '<' + chr(92) + '/')}</script>" + SCENE.read_text(encoding="utf-8")


def launch(p):
    for kw in ({"channel": "chrome"}, {}, {"channel": "msedge"}):
        try:
            return p.chromium.launch(args=["--force-color-profile=srgb"], **kw)
        except Exception:
            continue
    sys.exit("FAIL: no browser. Install Google Chrome or run: python3 -m playwright install chromium")


def shots(html, times, write):
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        b = launch(p)
        pg = b.new_page()
        pg.goto(Path(html).as_uri())
        pg.wait_for_function("window.ready || window.failed", timeout=120000)
        if pg.evaluate("window.failed || null"):
            sys.exit(f"FAIL: a picture could not be opened: {pg.evaluate('window.failed')}")
        seconds = pg.evaluate("DURATION")
        for t in times(seconds) if callable(times) else times:
            write(base64.b64decode(pg.evaluate("t => shot(t)", t)))
        b.close()
    return seconds


def render_part(job):
    html, a, z, fps, out = job
    enc = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "image2pipe", "-framerate", str(fps), "-c:v", "mjpeg", "-i", "-",
                            "-vf", "scale=out_range=tv:out_color_matrix=bt709,format=yuv420p", "-c:v", "libx264", "-crf", "18", "-threads", "2",
                            "-g", str(fps), "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709", out], stdin=subprocess.PIPE)
    shots(html, [i / fps for i in range(a, z)], enc.stdin.write)
    enc.stdin.close()
    return enc.wait()


def video(html, sound, out, fps, tmp):
    seconds = shots(html, [], None)
    n, jobs = round(seconds * fps), 3
    cut = [round(n * i / jobs) for i in range(jobs + 1)]
    with ProcessPoolExecutor(jobs) as ex:
        if any(ex.map(render_part, [(str(html), cut[i], cut[i + 1], fps, f"{tmp}/{i}.mp4") for i in range(jobs)])):
            sys.exit("FAIL: ffmpeg could not write the video")
    Path(tmp, "parts.txt").write_text("".join(f"file '{i}.mp4'\n" for i in range(jobs)))
    cmd = ["ffmpeg", "-v", "error", "-y", "-f", "concat", "-i", f"{tmp}/parts.txt"]
    if sound:
        cmd += ["-i", str(sound), "-map", "0:v", "-map", "1:a", "-af", f"apad,atrim=0:{n / fps},afade=t=out:st={n / fps - .6}:d=0.6,loudnorm=I=-14:TP=-1.5",
                "-ar", "48000", "-c:a", "aac", "-b:a", "192k", "-t", str(n / fps)]
    subprocess.run(cmd + ["-c:v", "copy", "-movflags", "+faststart", str(out)], check=True)
    print(f"video: {out} ({n / fps:.1f} s, {'with your sound' if sound else 'silent'})")


def check():
    r = {"ffmpeg": bool(shutil.which("ffmpeg")), "playwright": False, "browser": False}
    try:
        from playwright.sync_api import sync_playwright
        r["playwright"] = True
        with sync_playwright() as p:
            launch(p).close()
            r["browser"] = True
    except (ImportError, SystemExit):
        pass
    r["ready"] = all(r.values())
    print(json.dumps(r))
    return 0 if r["ready"] else 1


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("spec", nargs="?")
    ap.add_argument("--sheet")
    ap.add_argument("--out")
    ap.add_argument("--fps", type=int, default=60)
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args()
    if a.check:
        sys.exit(check())
    if not a.spec or not (a.sheet or a.out):
        ap.error("give a spec, and --sheet or --out")
    spec, sound = load(a.spec)
    with tempfile.TemporaryDirectory() as tmp:
        html = Path(tmp, "scene.html")
        html.write_text(page(spec), encoding="utf-8")
        if a.sheet:
            got = []
            shots(html, lambda d: [d * i / 11 for i in range(12)], got.append)
            for i, f in enumerate(got):
                Path(tmp, f"{i:02d}.jpg").write_bytes(f)
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", f"{tmp}/%02d.jpg", "-vf", "scale=320:-1,tile=6x2:padding=6", "-frames:v", "1", a.sheet], check=True)
            print("sheet:", a.sheet)
        if a.out:
            video(html, sound, a.out, a.fps, tmp)


if __name__ == "__main__":
    main()

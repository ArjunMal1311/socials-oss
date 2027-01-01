"""duo-explainer, end to end: research pages in, checked reel out.

  python duo.py page <reel-folder> <url>      save the page's text (to check facts) and a screenshot (for a card)
  python duo.py render <reel-folder>          everything else: footage, characters, cards, voices, pace, render, check

The reel folder holds script.json (see SKILL.md). render exits 1 and says why if anything is missing or the
finished reel fails a check; it also writes sheet.jpg (8 frames) to look at before posting.
"""
import hashlib
import html.parser
import json
import os
import random
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from PIL import Image

import make

HERE = Path(__file__).resolve().parent
CACHE = Path(os.environ.get("DUO_CACHE", Path.home() / ".cache" / "duo-explainer"))
# Orbital - No Copyright Gameplay: vertical Minecraft parkour, free to use, credit requested, no re-uploads.
ORBITAL = ["7yl7Wc1dtWc", "s600FYgI5-s", "-LZceM7L8AE", "tCBOhczn6Ok", "yve_DhR1F8s"]
CREDIT = "Gameplay: Orbital - No Copyright Gameplay"
PACE = (3.9, 4.5)  # words per second, the fast pace these reels use
MAX_WORDS, MAX_GAP, LUFS = 110, 0.35, (-15.0, -13.0)


def fail(msg):
    raise SystemExit(f"FAIL: {msg}")


def slug(url):
    s = re.sub(r"[^a-z0-9]+", "-", url.lower().split("://")[-1]).strip("-")[:60]
    return f"{s}-{hashlib.md5(url.encode()).hexdigest()[:6]}"


def chrome():
    for name in ("google-chrome", "chromium", "chromium-browser", "google-chrome-stable"):
        if shutil.which(name):
            return name
    fail("no Chrome or Chromium found")


class _Text(html.parser.HTMLParser):
    def __init__(self):
        super().__init__()
        self.skip, self.out = 0, []

    def handle_starttag(self, tag, attrs):
        self.skip += tag in ("script", "style", "noscript")

    def handle_endtag(self, tag):
        self.skip -= tag in ("script", "style", "noscript")

    def handle_data(self, data):
        if not self.skip and data.strip():
            self.out.append(data.strip())


def page(folder, url):
    pages = folder / "pages"
    pages.mkdir(parents=True, exist_ok=True)
    base = pages / slug(url)
    prof = tempfile.mkdtemp(prefix="duo-chrome-")
    common = [chrome(), "--headless=new", "--disable-gpu", "--hide-scrollbars", "--no-first-run",
              f"--user-data-dir={prof}", "--virtual-time-budget=12000"]
    shot = base.with_suffix(".png")

    def run(args):  # some pages keep loading forever; try twice, then give up cleanly
        for _ in range(2):
            try:
                return subprocess.run(common + args, capture_output=True, text=True, timeout=90).stdout
            except subprocess.TimeoutExpired:
                print(f"{url}: Chrome timed out, retrying...")
        return None

    try:
        dom = run(["--dump-dom", url])
        if dom is None:
            fail(f"{url} did not load in time twice. Use another page with the same facts.")
        p = _Text()
        p.feed(dom)
        text = "\n".join(p.out)
        if len(text) < 200:
            fail(f"{url} gave almost no text; the page may need a login or block headless browsers. Use another page.")
        shot.unlink(missing_ok=True)
        run(["--force-device-scale-factor=2", "--window-size=540,1100", f"--screenshot={shot}", url])
        if not shot.exists():
            fail(f"{url}: the text loaded but the screenshot did not. Run the same command again, or use another page.")
        base.with_suffix(".txt").write_text(f"{url}\n\n{text}")  # written last: a saved source always has both files
    finally:
        shutil.rmtree(prof, ignore_errors=True)
    print(f"text:       {base.with_suffix('.txt')}  ({len(text)} chars)\nscreenshot: {shot}  (1080x2200; the bottom may be blank)")


def footage(folder, spec):
    """Cut a fresh piece of Orbital parkour (downloaded once, cached) unless the script names its own."""
    if spec.get("background"):
        path = folder / spec["background"]
        return path if path.exists() else fail(f"background {path} not found")
    vid = random.Random(folder.name).choice(ORBITAL)
    src = CACHE / f"orbital-{vid}.mp4"
    if not src.exists():
        CACHE.mkdir(parents=True, exist_ok=True)
        print(f"downloading gameplay once (300-550 MB) into {CACHE} ...")
        r = subprocess.run([sys.executable, "-m", "yt_dlp", "-q", "--no-warnings", "-f", "bv*[height<=1920]", "--remux-video", "mp4",
                            "-o", str(src), f"https://www.youtube.com/watch?v={vid}"], capture_output=True, text=True)
        if r.returncode or not src.exists():
            fail(f"gameplay download failed: {r.stderr.strip()[-300:]}\nUpdate yt-dlp (pip install -U 'yt-dlp[default]') and retry.")
    dur = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(src)],
                               capture_output=True, text=True).stdout)
    start = random.Random(folder.name + "start").uniform(10, max(11, dur - 100))
    out = folder / "work" / "gameplay.mp4"
    out.parent.mkdir(exist_ok=True)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{start:.1f}", "-t", "80", "-i", str(src), "-an", "-c:v", "libx264",
                    "-preset", "veryfast", "-crf", "18", "-r", "60", str(out)], check=True)
    return out


def cards(folder, lines):
    """Turn {"page": url, "crop": [x0, y0, x1, y1]} into a cropped image card."""
    done = {}
    for i, line in enumerate(lines):
        c = line.get("card")
        if not c:
            fail(f"line {i + 1} has no card")
        if isinstance(c, dict) and "page" in c:
            shot = folder / "pages" / f"{slug(c['page'])}.png"
            if not shot.exists():
                fail(f"line {i + 1}: run  duo.py page {folder} {c['page']}  first")
            if "crop" not in c:
                fail(f"line {i + 1}: look at {shot} and add \"crop\": [x0, y0, x1, y1] (pixels, 1080 wide)")
            x0, y0, x1, y1 = c["crop"]
            if x1 - x0 < 500 or not 150 <= y1 - y0 <= 700:
                fail(f"line {i + 1}: crop {c['crop']} must be at least 500 wide and 150-700 tall; crop to the part that matters")
            key = (c["page"], tuple(c["crop"]))
            if key not in done:
                img = Image.open(shot).convert("RGB")
                if x1 > img.width or y1 > img.height:
                    fail(f"line {i + 1}: crop {c['crop']} is outside the screenshot ({img.width}x{img.height})")
                path = folder / "work" / f"card{len(done):02d}.png"
                img.crop((x0, y0, x1, y1)).save(path)
                done[key] = path.name
            line["card"] = {"image": f"work/{done[key]}"}
        elif isinstance(c, dict) and "image" in c and not (folder / c["image"]).exists():
            fail(f"line {i + 1}: card image {c['image']} not found")


def validate(folder, spec):
    lines = spec.get("lines") or fail("script.json has no lines")
    sources = spec.get("sources") or fail("script.json needs \"sources\": the pages every fact was checked on")
    for url in sources:
        if not (folder / "pages" / f"{slug(url)}.txt").exists():
            fail(f"source not fetched: run  duo.py page {folder} {url}")
    for i, line in enumerate(lines):
        if line.get("who") not in ("A", "B") or not line.get("text"):
            fail(f"line {i + 1} needs \"who\": \"A\" or \"B\" and \"text\"")
        if i and line["who"] == lines[i - 1]["who"]:
            fail(f"line {i + 1}: A and B must take turns")
    words = sum(len(l["text"].split()) for l in lines)
    if words > MAX_WORDS:
        fail(f"script is {words} words; keep it under {MAX_WORDS} (about 25 seconds)")
    return words


def tuned_speech(lines, words, tmp):
    """Re-voice until the pace sits in the fast band. Kokoro's speed is not linear, so once one take is too slow
    and one too fast, the next speed is interpolated between them."""
    target, slow, fast = sum(PACE) / 2, None, None
    for _ in range(6):
        audio, spans = make.speak(lines, tmp)
        pace = words / (len(audio) / make.SR)
        print(f"voice speed {make.SPEED:.3f}: {pace:.2f} words/s")
        if PACE[0] <= pace <= PACE[1]:
            return audio, spans
        if pace < PACE[0]:
            slow = (make.SPEED, pace)
        else:
            fast = (make.SPEED, pace)
        if slow and fast:
            (s0, p0), (s1, p1) = slow, fast
            make.SPEED = s0 + (s1 - s0) * (target - p0) / (p1 - p0)
        else:
            make.SPEED = min(1.8, max(0.8, make.SPEED * target / pace))
    fail("could not bring the pace into 3.9-4.5 words/s; shorten long words or numbers in the script")


def check(out, words):
    probe = json.loads(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=codec_type,width,height,r_frame_rate:"
                                       "format=duration", "-of", "json", str(out)], capture_output=True, text=True).stdout)
    v = next(s for s in probe["streams"] if s["codec_type"] == "video")
    dur = float(probe["format"]["duration"])
    log = subprocess.run(["ffmpeg", "-nostats", "-i", str(out), "-af", "ebur128,silencedetect=noise=-40dB:d=0.2", "-f", "null", "-"],
                         capture_output=True, text=True).stderr
    lufs = float(re.findall(r"I:\s+(-?[\d.]+) LUFS", log)[-1])
    gaps = [(float(s), float(d)) for s, d in zip(re.findall(r"silence_start: ([\d.]+)", log),
                                                    re.findall(r"silence_duration: ([\d.]+)", log))]
    gap = max([d for s, d in gaps if s + d < dur - 0.3] or [0])
    report = {"file": str(out), "seconds": round(dur, 1), "size": f"{v['width']}x{v['height']}", "fps": v["r_frame_rate"],
              "words": words, "pace": round(words / dur, 2), "lufs": lufs, "longest_gap_s": gap, "credit": CREDIT,
              "problems": []}
    if (v["width"], v["height"]) != (1080, 1920) or v["r_frame_rate"] != "60/1":
        report["problems"].append("not 1080x1920 at 60 fps")
    if not PACE[0] <= report["pace"] <= PACE[1]:
        report["problems"].append(f"pace {report['pace']} outside {PACE}")
    if not LUFS[0] <= lufs <= LUFS[1]:
        report["problems"].append(f"loudness {lufs} LUFS outside {LUFS}")
    if gap > MAX_GAP:
        report["problems"].append(f"a {gap:.2f} s pause in the speech")
    sheet = Image.new("RGB", (8 * 270, 480))
    for k in range(8):
        t = dur * (k + 0.5) / 8
        f = out.parent / "work" / f"sheet{k}.png"
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{t:.2f}", "-i", str(out), "-frames:v", "1", "-vf", "scale=270:480", str(f)])
        sheet.paste(Image.open(f), (k * 270, 0))
    sheet.save(out.parent / "sheet.jpg")
    (out.parent / "report.json").write_text(json.dumps(report, indent=2))
    print(json.dumps(report, indent=2))
    if report["problems"]:
        raise SystemExit(1)
    print(f"PASS. Look at {out.parent / 'sheet.jpg'}, then watch it once with sound.")


def render(folder):
    script = folder / "script.json"
    if not script.exists():
        fail(f"{script} not found")
    spec = json.loads(script.read_text())
    words = validate(folder, spec)
    (folder / "work").mkdir(exist_ok=True)
    cards(folder, spec["lines"])
    for who in "ab":
        spec[who] = str((folder / spec[who]) if spec.get(who) else HERE / "characters" / f"{who}.png")
        if not Path(spec[who]).exists():
            fail(f"character {spec[who]} not found")
    spec["background"] = str(footage(folder, spec))
    make.SPEED = spec.get("speed", make.SPEED)
    tmp = Path(tempfile.mkdtemp(prefix="duo-"))
    try:
        speech = tuned_speech(spec["lines"], words, tmp)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    out = folder / f"{folder.name}.mp4"
    make.render(spec, folder, out, speech=speech)
    check(out, words)


if __name__ == "__main__":
    if len(sys.argv) < 3 or sys.argv[1] not in ("page", "render"):
        raise SystemExit(__doc__)
    folder = Path(sys.argv[2]).resolve()
    page(folder, sys.argv[3]) if sys.argv[1] == "page" else render(folder)

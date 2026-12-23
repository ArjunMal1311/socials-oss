#!/usr/bin/env python3
"""Turn a scene file into a page that plays in any browser, a video, or single frames.

    python3 scripts/render.py SCENE.js --html page.html            # one self-contained HTML file (fonts inside)
    python3 scripts/render.py SCENE.js --sheet sheet.jpg           # 12 frames on one image: look at this first
    python3 scripts/render.py SCENE.js --still 2.5 --out f.png     # one frame
    python3 scripts/render.py SCENE.js --out video.mp4             # 1080x1920 video, silent
    python3 scripts/render.py SCENE.js --out video.mp4 --sound sound.json   # with voice and effects (scripts/sound.py)
    python3 scripts/render.py --check                              # what this computer has

Needs Python 3.9+, Playwright (pip install playwright) with Google Chrome or its Chromium, and ffmpeg.
The same copy lives in paper-collage, flat-glow, storybook and type-it-reel.
"""
import argparse
import base64
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

SKILL = Path(__file__).resolve().parents[1]
FAMILY = {"EBGaramond": "EB Garamond", "DMSerifDisplay": "DM Serif Display", "Inter": "Inter", "JetBrainsMono": "JetBrains Mono"}
PAGE = """<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>%s</title>
<style>%s
html,body{margin:0;height:100%%;background:#111;overflow:hidden}body{display:grid;place-items:center}
#stage{display:block;height:100vh;width:auto;max-width:100vw;object-fit:contain}
#hint{display:none;position:fixed;bottom:5vh;padding:10px 18px;border-radius:99px;background:#000a;color:#fff;font:600 15px system-ui;pointer-events:none}</style></head>
<body><canvas id="stage"></canvas><div id="hint">Click for sound</div>%s<script>%s</script></body></html>"""


def font_css(*skills):
    seen, out = set(), []
    for skill in skills:
        for f in sorted((Path(skill) / "fonts").glob("*.ttf")):
            if f.name in seen:
                continue
            seen.add(f.name)
            italic = f.stem.endswith("-Italic")
            fam = f.stem.split("-")[0]
            data = base64.b64encode(f.read_bytes()).decode()
            out.append(f"@font-face{{font-family:'{FAMILY.get(fam, fam)}';font-style:{'italic' if italic else 'normal'};"
                       f"font-weight:100 900;src:url(data:font/ttf;base64,{data})}}")
    return "\n".join(out)


def page(title, css, js, audio=None):
    tag = ""
    if audio:
        tag = '<audio id="sound" src="data:audio/mpeg;base64,%s"></audio>' % base64.b64encode(Path(audio).read_bytes()).decode()
    return PAGE % (title, css, tag, js.replace("</script", "<\\/script"))


def scene_page(scene, audio=None):
    a = SKILL / "assets"
    js = "\n".join([(a / "base.js").read_text(), (a / "kit.js").read_text(), "(()=>{" + Path(scene).read_text() + "\n})();",
                    "start(()=>prepare(SCENES[0]));"])
    return page(Path(scene).stem, font_css(SKILL), js, audio)


def _open(p, html):
    args = ["--force-color-profile=srgb", "--hide-scrollbars", "--mute-audio", "--font-render-hinting=none"]
    err = ""
    for kw in ({"channel": "chrome"}, {}, {"channel": "msedge"}):
        try:
            b = p.chromium.launch(headless=True, args=args, **kw)
            break
        except Exception as e:
            err = str(e).splitlines()[0]
    else:
        sys.exit(f"FAIL: no browser found ({err}). Install Google Chrome or run: python3 -m playwright install chromium")
    pg = b.new_page(viewport={"width": 540, "height": 960})
    pg.set_default_timeout(180000)
    pg.add_init_script("window.__RENDERER__=true")
    pg.on("pageerror", lambda e: print("  page error:", e, flush=True))
    pg.goto(Path(html).as_uri())
    pg.wait_for_function("window.ready===true||!!window.renderError")
    e = pg.evaluate("window.renderError||null")
    if e:
        sys.exit(f"FAIL: the scene could not start: {e}")
    return b, pg


def info(html):
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        b, pg = _open(p, html)
        out = pg.evaluate("({duration:window.DURATION,cues:window.CUES})")
        b.close()
    return out


def frames(html, times):
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        b, pg = _open(p, html)
        out = [base64.b64decode(pg.evaluate("t=>window.shot(t)", t)) for t in times]
        b.close()
    return out


def _part(job):
    from playwright.sync_api import sync_playwright
    html, a, z, fps, out = job
    enc = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "image2pipe", "-framerate", str(fps), "-c:v", "mjpeg", "-i", "-",
                            "-vf", "scale=out_range=tv:out_color_matrix=bt709,format=yuv420p", "-c:v", "libx264", "-preset", "medium", "-crf", "16",
                            "-threads", "2", "-g", str(fps), "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709", out],
                           stdin=subprocess.PIPE)
    with sync_playwright() as p:
        b, pg = _open(p, html)
        for i in range(a, z):
            enc.stdin.write(base64.b64decode(pg.evaluate("t=>window.shot(t)", i / fps)))
        enc.stdin.close()
        rc = enc.wait()
        b.close()
    return rc


def video(html, out, fps=60, jobs=None, duration=None):
    """Render the page in parallel parts and join them. Returns seconds."""
    d = duration or info(html)["duration"]
    n = round(d * fps)
    jobs = min(jobs or max(1, min(3, (os.cpu_count() or 2) // 3)), max(1, n // 30))
    with tempfile.TemporaryDirectory() as tmp:
        cut = [round(n * i / jobs) for i in range(jobs + 1)]
        todo = [(str(html), cut[i], cut[i + 1], fps, f"{tmp}/{i}.mp4") for i in range(jobs)]
        with ProcessPoolExecutor(jobs) as ex:
            if any(ex.map(_part, todo)):
                sys.exit("FAIL: ffmpeg could not write a part")
        Path(tmp, "l.txt").write_text("".join(f"file '{i}.mp4'\n" for i in range(jobs)))
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-i", f"{tmp}/l.txt", "-c", "copy", "-movflags", "+faststart", str(out)], check=True)
    got = subprocess.run(["ffprobe", "-v", "error", "-count_packets", "-select_streams", "v", "-show_entries", "stream=nb_read_packets", "-of", "csv=p=0", str(out)],
                         capture_output=True, text=True).stdout.strip().strip(",")
    if got != str(n):
        sys.exit(f"FAIL: {got} frames in the video, expected {n}")
    return n / fps


def sheet(html, out, n=12, times=None):
    d = info(html)["duration"]
    ts = times or [d * i / (n - 1) for i in range(n)]
    with tempfile.TemporaryDirectory() as tmp:
        for i, f in enumerate(frames(html, ts)):
            Path(tmp, f"{i:03d}.jpg").write_bytes(f)
        cols = min(6, len(ts))
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", f"{tmp}/%03d.jpg", "-vf", f"scale=320:-1,tile={cols}x{-(-len(ts) // cols)}:padding=6", "-frames:v", "1", str(out)], check=True)


def check():
    r = {"playwright": False, "ffmpeg": bool(shutil.which("ffmpeg")), "browser": False,
         "elevenlabs_key": bool(os.environ.get("ELEVENLABS_API_KEY"))}
    try:
        from playwright.sync_api import sync_playwright
        r["playwright"] = True
        with sync_playwright() as p:
            for kw in ({"channel": "chrome"}, {}):
                try:
                    p.chromium.launch(headless=True, **kw).close()
                    r["browser"] = True
                    break
                except Exception:
                    pass
    except ImportError:
        pass
    r["ready"] = r["playwright"] and r["ffmpeg"] and r["browser"]
    print(json.dumps(r, indent=1))
    return 0 if r["ready"] else 1


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("scene", nargs="?")
    ap.add_argument("--out")
    ap.add_argument("--html")
    ap.add_argument("--sheet")
    ap.add_argument("--still")
    ap.add_argument("--sound")
    ap.add_argument("--fps", type=int, default=60)
    ap.add_argument("--jobs", type=int)
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args()
    if a.check:
        sys.exit(check())
    if not a.scene:
        ap.error("give a scene file")
    if re.search(r"\b(Math\.random|Date\.now|performance\.now)\b", Path(a.scene).read_text()):
        sys.exit("FAIL: the scene uses the clock or Math.random; use t and rng(seed), or parts will not match when joined")
    with tempfile.TemporaryDirectory() as tmp:
        html = Path(tmp, "p.html")
        html.write_text(scene_page(a.scene), encoding="utf-8")
        audio = None
        if a.sheet:
            sheet(html, a.sheet)
            print("sheet:", a.sheet)
        if a.still:
            d = info(html)["duration"]
            Path(tmp, "f.jpg").write_bytes(frames(html, [d if a.still == "end" else float(a.still)])[0])
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", f"{tmp}/f.jpg", a.out or "still.png"], check=True)
            return
        if a.sound:
            import sound
            meta = info(html)
            audio = Path(tmp, "a.mp3")
            sound.mix(json.loads(Path(a.sound).read_text()), meta["cues"], meta["duration"], audio, base=Path(a.sound).parent)
        if a.html:
            Path(a.html).write_text(scene_page(a.scene, audio), encoding="utf-8")
            print("page:", a.html)
        if a.out:
            silent = Path(tmp, "v.mp4")
            d = video(html, silent, a.fps, a.jobs)
            if audio:
                sound.mux(silent, audio, a.out)
            else:
                shutil.copy(silent, a.out)
            print(f"video: {a.out} ({d:.2f} s, 1080x1920, {a.fps} fps{', with sound' if audio else ', silent'})")


if __name__ == "__main__":
    main()

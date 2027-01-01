#!/usr/bin/env python3
"""Record a web page drawn in code as a vertical video, one exact frame at a time (added by socials-oss).

    python3 scripts/render.py page.html out.mp4 --seconds 6 [--fps 60]
    python3 scripts/render.py page.html sheet.jpg --seconds 6      # 12 frames on one image: look at this first

The page sets window.renderAt(ms), which draws the frame for that time and nothing else.
Needs Python 3.9+, Playwright (pip install playwright) with Google Chrome or its Chromium, and ffmpeg.
"""
import argparse
import functools
import http.server
import subprocess
import sys
import threading
from pathlib import Path


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("page")
    ap.add_argument("out")
    ap.add_argument("--seconds", type=float, required=True)
    ap.add_argument("--fps", type=int, default=60)
    a = ap.parse_args()
    from playwright.sync_api import sync_playwright

    page = Path(a.page).resolve()
    # modules do not load from file://, so serve the page's folder on this computer only
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=str(page.parent)))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    sheet = a.out.lower().endswith((".jpg", ".png"))
    n = 12 if sheet else round(a.seconds * a.fps)
    times = [i * a.seconds * 1000 / n for i in range(n)]
    out = (["-vf", "scale=270:-2,tile=6x2", "-frames:v", "1"] if sheet else
           ["-vf", "scale=out_range=tv:out_color_matrix=bt709,format=yuv420p", "-c:v", "libx264", "-crf", "16", "-movflags", "+faststart"])
    ff = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "image2pipe", "-framerate", str(a.fps), "-c:v", "mjpeg", "-i", "-", *out, a.out],
                          stdin=subprocess.PIPE)
    errors = []
    with sync_playwright() as p:
        try:
            b = p.chromium.launch(channel="chrome")
        except Exception:
            b = p.chromium.launch()
        pg = b.new_page(viewport={"width": 1080, "height": 1920})
        pg.on("pageerror", lambda e: errors.append(str(e)))
        pg.goto(f"http://127.0.0.1:{srv.server_address[1]}/{page.name}")
        try:
            pg.wait_for_function("typeof window.renderAt==='function'", timeout=15000)
        except Exception:
            sys.exit(f"FAIL: the page never set window.renderAt ({'; '.join(errors) or 'no error shown'})")
        for t in times:
            pg.evaluate("t=>{window.renderAt(t)}", t)
            ff.stdin.write(pg.screenshot(type="jpeg", quality=95))
        b.close()
    ff.stdin.close()
    if ff.wait() or errors:
        sys.exit(f"FAIL: {'; '.join(errors) or 'ffmpeg could not write the file'}")
    print(f"{a.out}: {n} frames")


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""Turn take.json into a one-take product film: one unbroken shot that ends where it began.

    python3 scripts/take.py take.json --plan                        # the steps with their times, and everything that is wrong
    python3 scripts/take.py take.json --sheet sheet.jpg             # four moments of every step on one image: look before rendering
    python3 scripts/take.py take.json --still 7.4 --out f.png       # one frame at full size
    python3 scripts/take.py take.json --out take.mp4                # 1080x1080, 60 fps, with sound
    python3 scripts/take.py take.json --out tall.mp4 --size tall    # tall 1080x1920, wide 1920x1080
    python3 scripts/take.py --check                                 # what this computer has

Options: --from 5 --to 9 renders a part, --fps 30 is a quick draft, --silent leaves the sound out.
Needs Python 3.9+, Playwright with Chrome, ffmpeg, numpy and scipy. SKILL.md explains take.json.
"""
import argparse
import asyncio
import base64
import json
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.dont_write_bytecode = True                                   # keep the skill's folder clean
import sound                                                     # noqa: E402
from browser import chrome                                       # noqa: E402
from shoot import find                                           # noqa: E402

BEAT = .5                                                        # every press falls on a beat of the music
SIZES = {"square": [1080, 1080], "wide": [1920, 1080], "tall": [1080, 1920]}
BEATS = {"name": 5, "open": 2, "click": 3, "wall": 6, "page": 3, "close": 5}
AFTER = {"name": [None], "open": ["name", "click", "wall"], "click": ["open", "page", "click"], "wall": ["open"], "page": ["open"], "close": ["click"]}


class Wrong(Exception):
    pass


def size_of(f):
    out = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height", "-of", "csv=p=0:s=x", str(f)], capture_output=True, text=True, check=True).stdout
    return [int(x) for x in out.strip().strip("x").split("x")[:2]]


class Take:
    def __init__(self, path, shape):
        self.file = Path(path).resolve()
        self.dir, self.shape, self.size = self.file.parent, shape, SIZES[shape]
        try:
            raw = json.loads(self.file.read_text(encoding="utf-8"))
        except json.JSONDecodeError as e:
            raise Wrong(f"{path} is not valid JSON: {e}") from None
        self.problems, self.warnings, self.pages, self.clips = [], [], {}, {}
        self.product = {"ink": "#141215", "paper": "#f3f1ed", **raw["product"]}
        for k in ("name", "color"):
            if not self.product.get(k):
                raise Wrong(f'product has no "{k}"')
        if len(self.product["name"]) > 14:
            self.warnings.append(f'the name "{self.product["name"]}" is long: the dot after it will be small')
        self.steps = [{**{k: v for k, v in s.items() if k not in SIZES}, **s.get(shape, {})} for s in raw["steps"]]
        self.build()

    def path(self, name):
        if not (self.dir / name).exists():
            raise Wrong(f"there is no file {name} next to {self.file.name}")
        return (self.dir / name).resolve()

    def page(self, name):
        if name not in self.pages:
            pic = next((p for p in (self.dir / f"{name}.png", self.dir / f"{name}.jpg") if p.exists()), None)
            if not pic:
                raise Wrong(f"there is no {name}.png: make it with scripts/shoot.py")
            d = json.loads(self.path(f"{name}.json").read_text(encoding="utf-8"))
            w, _ = size_of(pic)
            self.pages[name] = {**d, "url": pic.as_uri(), "scale": w / d["size"][0]}
        return self.pages[name]

    def box(self, shot, what, pad=0):
        """[x, y, width, height] in pixels of the picture, from a text on the page, several texts, or numbers."""
        d = self.page(shot)
        if isinstance(what, dict):
            return self.box(shot, what["around"], what.get("pad", 0))
        if isinstance(what, list) and all(isinstance(x, (int, float)) for x in what):
            b = what
        else:
            got = []
            for w in [what] if isinstance(what, str) else what:
                i = find(d["items"], w)
                if not i:
                    raise Wrong(f'"{w}" is not on the page {shot}. Look with: python3 scripts/shoot.py {shot} --find "..."')
                got.append(i["box"])
            x, y = min(b[0] for b in got), min(b[1] for b in got)
            b = [x, y, max(b[0] + b[2] for b in got) - x, max(b[1] + b[3] for b in got) - y]
        px, py = pad if isinstance(pad, list) else (pad, pad)
        return [round(v * d["scale"], 1) for v in (b[0] - px, b[1] - py, b[2] + 2 * px, b[3] + 2 * py)]

    def clip(self, name):
        if name not in self.clips:
            self.clips[name] = {"file": str(self.path(name))}
        return name

    def build(self):
        t, view = 0., None
        for i, s in enumerate(self.steps):
            kind, prev = s.get("do"), self.steps[i - 1].get("do") if i else None
            if kind not in BEATS:
                raise Wrong(f'step {i + 1}: "do" must be one of {", ".join(BEATS)}')
            if prev not in AFTER[kind]:
                raise Wrong(f'step {i + 1}: "{kind}" must come after {" or ".join(x or "nothing: it is the first step" for x in AFTER[kind])}, not after {prev}')
            beats = s.get("beats", BEATS[kind])
            s.update(t0=t, d=beats * BEAT, t1=t + beats * BEAT)
            try:
                view = self.step(i, s, kind, view)
            except (Wrong, KeyError) as e:
                self.problems.append(f'step {i + 1} ({kind}): {e if isinstance(e, Wrong) else f"needs {e}"}')
            t = s["t1"]
        last = self.steps[-1]
        if last["do"] != "close":
            raise Wrong('the last step must be "close", or the film cannot loop')
        extra = (-round(t / BEAT) % 4) * BEAT                      # whole bars, so the music loops too
        last["d"], last["t1"], self.seconds = last["d"] + extra, t + extra, t + extra
        for i, s in enumerate(self.steps):
            if s.get("text"):
                later = [x["t0"] for x in self.steps[i + 1:] if x["do"] != "click" or x.get("to")]
                s["till"] = later[0] - .1
                if (s["till"] - s["t0"] - .5) < .28 * len(s["text"].split()) + .4:
                    self.warnings.append(f'step {i + 1}: "{s["text"]}" is on screen for only {s["till"] - s["t0"]:.1f} s; add "beats" or cut words')
        if not 14 <= self.seconds <= 34:
            self.warnings.append(f"{self.seconds:.0f} seconds; 18 to 28 fit this format")

    def edges(self, i, s):
        """A card must not cut through a line of text."""
        d, cut = self.page(s["shot"]), []
        x, y, w, h = (v / d["scale"] for v in s["look"])
        for t in d["items"]:
            a, b, c, e = t["box"]
            across, down = min(a + c, x + w) - max(a, x), min(b + e, y + h) - max(b, y)
            if e <= 44 and c <= w * 1.5 and across > 4 and down > 3 and (across < c - 4 or down < e - 3):
                cut.append(t["text"][:40])
        if cut:
            self.warnings.append(f"step {i + 1}: the edge of the card cuts through " + ", ".join(f'"{t}"' for t in list(dict.fromkeys(cut))[:4]))

    def step(self, i, s, kind, view):
        s["move"] = {"open": .8, "wall": .75, "page": 1.0}.get(kind, 0)
        prev = self.steps[i - 1] if i else {}
        if kind == "name":
            s.setdefault("button", "Open")
            s["hold"] = max(.6, s["d"] - 1.5)
        if kind == "open":
            if prev.get("do") == "wall":
                s.setdefault("clip", prev["clips"][prev["pick"]] if isinstance(prev.get("pick"), int) else prev.get("pick"))
            if s.get("clip"):
                self.clip(s["clip"])
            else:
                s["look"] = self.box(s["shot"], s["look"], s.get("pad", 0))
                self.edges(i, s)
            return i
        if kind == "wall":
            if not self.steps[view].get("clip"):
                raise Wrong('the step before a wall must open a "clip"')
            first = self.steps[view]["clip"]
            s["clips"] = [self.clip(c) for c in ([] if first in s["clips"] else [first]) + s["clips"]]
            if len(s["clips"]) < 4:
                raise Wrong("a wall needs at least 4 clips")
            if s["pick"] not in s["clips"]:
                raise Wrong(f'"pick" must be one of the clips, not {s["pick"]}')
            s["pick"] = s["clips"].index(s["pick"])
            return i
        if kind == "page":
            if not self.steps[view].get("clip"):
                raise Wrong('the step before a page must open a "clip", which then flies to its place "at" on the page')
            s.update({"from": view, "at": self.box(s["shot"], s["at"]), "look": self.box(s["shot"], s["look"], s.get("pad", 0))})
            s["round"] = s.get("round", 18) * self.page(s["shot"])["scale"]
            return i
        if kind == "click":
            s["of"], shot = i - 1, self.steps[view].get("shot")
            if not shot:
                raise Wrong("there is nothing to press in a clip; press something on a screenshot")
            s["box"] = self.box(shot, s["on"], s.get("pad", 0))
            s["wait"], s["push"] = s.get("wait", .1), s.get("push", 1.12)
            if s.get("to"):
                s["to"] = self.box(shot, s["to"])
            elif self.steps[view]["do"] == "open":
                x, y, w, h = self.steps[view]["look"]
                bx, by, bw, bh = s["box"]
                if bx < x - 8 or by < y - 8 or bx + bw > x + w + 8 or by + bh > y + h + 8:
                    raise Wrong(f'"{s["on"]}" is outside of what step {view + 1} shows: make its "look" bigger, or add "to"')
        return view

    def for_page(self, frames, fps, shutter):
        steps = json.loads(json.dumps(self.steps))
        for s in steps:
            s.pop("on", None)
        return {"size": self.size, "product": self.product, "steps": steps, "seconds": self.seconds, "fps": fps, "shutter": shutter,
                "shots": {k: v["url"] for k, v in self.pages.items()}, "sizes": {k: [x * v["scale"] for x in v["size"]] for k, v in self.pages.items()}, "clips": frames}


def cut_clips(take, tmp):
    """Every clip as pictures, 30 a second, at most 8 seconds of it. Three at a time."""
    out, jobs = {}, []
    for k, (name, c) in enumerate(take.clips.items()):
        d = Path(tmp, f"c{k}")
        d.mkdir()
        w, h = size_of(c["file"])
        z = min(1, take.size[1] / h)
        jobs.append((name, d, ["ffmpeg", "-v", "error", "-i", c["file"], "-an", "-t", "8", "-vf", f"fps=30,scale={round(w * z / 2) * 2}:{round(h * z / 2) * 2}", "-q:v", "3", "-threads", "2", f"{d}/%04d.jpg"]))
    for k in range(0, len(jobs), 3):
        for x in [subprocess.Popen(j[2]) for j in jobs[k:k + 3]]:
            if x.wait():
                sys.exit("ffmpeg could not read one of the clips")
    for name, d, _ in jobs:
        files = sorted(d.glob("*.jpg"))
        w, h = size_of(files[0])
        out[name] = {"frames": d.as_uri(), "count": len(files), "w": w, "h": h}
    return out


async def pages(p, data, n, cpu):
    b, card, slow = await chrome(p, cpu)

    async def one():
        pg = await b.new_page(viewport={"width": 640, "height": 640})
        pg.set_default_timeout(600000)
        errors = []
        pg.on("pageerror", lambda e: errors.append(str(e)))
        await pg.goto((HERE.parent / "assets" / "page.html").as_uri())
        try:
            await pg.wait_for_function("window.loaded === true", timeout=20000)
            await pg.evaluate("f => start(f)", data)
        except Exception as e:
            sys.exit(f"The film could not start: {errors[0] if errors else str(e)[:600]}")
        return pg
    print(f"drawing on {card}", flush=True)
    return b, [await one() for _ in range(n)]


async def stills(take, times, cpu, shutter=1):
    from playwright.async_api import async_playwright
    with tempfile.TemporaryDirectory(prefix="take-") as tmp:
        data = take.for_page(await asyncio.to_thread(cut_clips, take, tmp), 60, shutter)
        async with async_playwright() as p:
            b, pgs = await pages(p, data, min(3, len(times)), cpu)
            out = [None] * len(times)

            async def work(k):
                for i in range(k, len(times), len(pgs)):
                    out[i] = base64.b64decode(await pgs[k].evaluate("t => frame(t)", times[i]))
            await asyncio.gather(*[work(k) for k in range(len(pgs))])
            await b.close()
    return out


async def render(take, a, silent):
    from playwright.async_api import async_playwright
    first, last = a.start or 0, min(take.seconds, a.end or take.seconds)
    n, t0 = round((last - first) * a.fps), time.time()
    with tempfile.TemporaryDirectory(prefix="take-") as tmp:
        data = take.for_page(await asyncio.to_thread(cut_clips, take, tmp), a.fps, 8 if a.fps > 30 else 12)
        async with async_playwright() as p:
            b, pgs = await pages(p, data, a.tabs, a.cpu)
            enc = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "image2pipe", "-framerate", str(a.fps), "-c:v", "mjpeg", "-i", "-", "-vf",
                                    "scale=out_range=tv:out_color_matrix=bt709,format=yuv420p,setparams=color_primaries=bt709:color_trc=bt709:colorspace=bt709", "-c:v", "libx264", "-preset", "medium",
                                    "-crf", "17", "-maxrate", "18M", "-bufsize", "30M", "-g", str(a.fps * 2), "-movflags", "+faststart", str(silent)], stdin=subprocess.PIPE)
            done, written = {}, 0

            async def work(k):
                for i in range(k, n, len(pgs)):
                    while i > written + 40:
                        await asyncio.sleep(.02)
                    done[i] = base64.b64decode(await pgs[k].evaluate("t => frame(t)", first + i / a.fps))

            async def write():
                nonlocal written
                while written < n:
                    if written not in done:
                        await asyncio.sleep(.004)
                        continue
                    await asyncio.to_thread(enc.stdin.write, done.pop(written))
                    written += 1
                    if written % max(1, n // 6) == 0 and written < n:
                        print(f"{written} of {n} frames, about {(time.time() - t0) / written * (n - written):.0f} s left", flush=True)
            await asyncio.gather(write(), *[work(k) for k in range(len(pgs))])
            enc.stdin.close()
            await b.close()
            if enc.wait():
                sys.exit("ffmpeg could not write the film")
    print(f"picture: {n} frames in {time.time() - t0:.0f} s")


def inspect(out, want, fps, whole, silent):
    """Look at the finished file: all frames there, sound at the right level, and the last frame like the first."""
    r = json.loads(subprocess.run(["ffprobe", "-v", "error", "-count_packets", "-show_entries", "stream=codec_type,nb_read_packets", "-of", "json", str(out)], capture_output=True, text=True, check=True).stdout)["streams"]
    frames, bad = int(next(s for s in r if s["codec_type"] == "video")["nb_read_packets"]), []
    if frames != round(want * fps):
        bad.append(f"{frames} frames, expected {round(want * fps)}")
    if whole:
        with tempfile.TemporaryDirectory() as tmp:
            for name, at in (("a", 0), ("z", frames - 1)):
                subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(out), "-vf", f"select=eq(n\\,{at}),scale=270:-2", "-frames:v", "1", f"{tmp}/{name}.png"], check=True)
            log = subprocess.run(["ffmpeg", "-hide_banner", "-i", f"{tmp}/a.png", "-i", f"{tmp}/z.png", "-lavfi", "psnr", "-f", "null", "-"], capture_output=True, text=True).stderr
        same = re.search(r"average:(\S+)", log)[1]
        print(f"loop: first and last frame match at {same} dB")
        if same != "inf" and float(same) < 34:
            bad.append("the last frame does not look like the first one, so the loop jumps")
    if not silent:
        log = subprocess.run(["ffmpeg", "-hide_banner", "-i", str(out), "-af", "ebur128=peak=true", "-vn", "-f", "null", "-"], capture_output=True, text=True).stderr
        i, peak = float(re.findall(r"I:\s+(-?[\d.]+) LUFS", log)[-1]), float(re.findall(r"Peak:\s+(-?[\d.]+) dBFS", log)[-1])
        print(f"sound: {i:.1f} LUFS, peak {peak:.1f} dB")
        if whole and (not -16 < i < -12.5 or peak > -.5):
            bad.append(f"loudness is off: {i} LUFS, peak {peak} dB")
    for b in bad:
        print("WRONG:", b)
    return not bad


def check():
    r = {"ffmpeg": bool(shutil.which("ffmpeg") and shutil.which("ffprobe")), "playwright": False, "browser": False, "numpy and scipy": False}
    try:
        import numpy  # noqa: F401
        import scipy  # noqa: F401
        r["numpy and scipy"] = True
    except ImportError:
        pass
    try:
        from playwright.async_api import async_playwright
        r["playwright"] = True

        async def go():
            async with async_playwright() as p:
                b, card, _ = await chrome(p)
                await b.close()
                return card
        r["draws on"] = asyncio.run(go())
        r["browser"] = True
    except (ImportError, SystemExit):
        pass
    r["ready"] = all(r[k] for k in ("ffmpeg", "playwright", "browser", "numpy and scipy"))
    print(json.dumps(r, indent=1))
    return 0 if r["ready"] else 1


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("take", nargs="?")
    p.add_argument("--out")
    p.add_argument("--plan", action="store_true")
    p.add_argument("--sheet")
    p.add_argument("--still", type=float)
    p.add_argument("--size", choices=SIZES, default="square")
    p.add_argument("--fps", type=int, default=60)
    p.add_argument("--from", dest="start", type=float)
    p.add_argument("--to", dest="end", type=float)
    p.add_argument("--tabs", type=int, default=3)
    p.add_argument("--silent", action="store_true")
    p.add_argument("--cpu", action="store_true", help="draw without a graphics card")
    p.add_argument("--check", action="store_true")
    a = p.parse_args()
    if a.check:
        sys.exit(check())
    if not a.take:
        p.error("give a take.json")
    try:
        take = Take(a.take, a.size)
    except (Wrong, OSError) as e:
        sys.exit(f"WRONG: {e}")
    if a.plan or take.problems:
        for i, s in enumerate(take.steps):
            about = s.get("button") or s.get("text") or (f"press {json.dumps(s['on'], ensure_ascii=False)}" if s.get("on") else s.get("clip") or "")
            print(f"{i + 1:3}  {s['t0']:5.1f} - {s['t1']:5.1f}  {s['do']:6} {about}")
        print(f"     {take.seconds:.0f} seconds, {len(take.clips)} clips")
    for w in take.warnings:
        print("look at:", w)
    if take.problems:
        sys.exit("\n".join(["", *("WRONG: " + x for x in take.problems)]))
    if a.sheet:
        ts = [s["t0"] + s["d"] * q for s in take.steps for q in (.12, .3, .6, .97)]
        w = {"square": 270, "wide": 400, "tall": 190}[a.size]
        with tempfile.TemporaryDirectory() as tmp:
            for i, x in enumerate(asyncio.run(stills(take, ts, a.cpu))):
                subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", "-", "-vf", f"scale={w}:-2,drawtext=text='{ts[i]:.1f}':x=6:y=5:fontsize=18:fontcolor=lime:box=1:boxcolor=black@.6", "-q:v", "3", f"{tmp}/{i:03d}.jpg"], input=x, check=True)
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", f"{tmp}/%03d.jpg", "-vf", f"tile=8x{-(-len(ts) // 8)}:padding=5:color=0x444444", "-frames:v", "1", "-q:v", "3", a.sheet], check=True)
        print("look at:", a.sheet)
    if a.still is not None:
        f = Path(a.out or "still.png")
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", "-", str(f)], input=asyncio.run(stills(take, [a.still], a.cpu, 8))[0], check=True)
        print("look at:", f)
        return
    if a.out:
        first, want = a.start or 0, min(take.seconds, a.end or take.seconds) - (a.start or 0)
        with tempfile.TemporaryDirectory(prefix="take-") as tmp:
            pic, wav = Path(tmp, "p.mp4"), Path(tmp, "s.wav")
            if not a.silent:
                sound.mix(take, wav)
            asyncio.run(render(take, a, pic))
            if a.silent:
                shutil.copy(pic, a.out)
            else:
                subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(pic), "-ss", str(first), "-t", str(want), "-i", str(wav), "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-c:a", "aac", "-b:a", "224k", "-movflags", "+faststart", str(a.out)], check=True)
        ok = inspect(a.out, want, a.fps, want == take.seconds, a.silent)
        print(f"{'film' if ok else 'NOT GOOD YET'}: {a.out}  ({want:.1f} s, {'x'.join(map(str, take.size))}, {a.fps} fps{', silent' if a.silent else ''})")
        sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()

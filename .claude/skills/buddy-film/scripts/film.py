#!/usr/bin/env python3
"""Turn film.json into a buddy film: a small character with two eyes shows what your product does, in 30 to 40 seconds.

    python3 scripts/film.py film.json --plan                       # scenes, times, numbers without a source, and what breaks DESIGN.md
    python3 scripts/film.py film.json --sheet sheet.jpg            # four moments of every scene on one image: look before rendering
    python3 scripts/film.py film.json --still 7.4 9 --out f.png    # these moments at full size
    python3 scripts/film.py film.json --out film.mp4               # 1920x1080, 60 fps, with sound
    python3 scripts/film.py film.json --out tall.mp4 --size tall   # tall 1080x1920, square 1080x1080
    python3 scripts/film.py --check                                # what this computer has

Options: --from 5 --to 9 renders a part, --fps 30 is a quick draft, --silent leaves the sound out.
Needs Python 3.9+, Playwright with Chrome, ffmpeg, numpy and scipy. SKILL.md explains film.json, DESIGN.md the rules.
"""
import argparse
import asyncio
import base64
import json
import math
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

BEAT = .5                                                        # 120 beats a minute; every scene starts on a beat
SIZES = {"wide": [1920, 1080], "tall": [1080, 1920], "square": [1080, 1080]}
SHAPES = ("ball", "tile", "play", "drop", "ghost", "flower")
ICONS = tuple("check x mail chat heart play star bell calendar chart doc folder search lock bolt globe person camera music cart code pen clock back question phone plus film".split())
NEEDS = {"meet": ["cards"], "swap": ["old", "new"], "split": ["say"], "chips": ["chips"], "dot": ["say"], "phone": ["say"], "desk": ["windows"], "type": ["say", "out"], "link": ["from", "to"],
         "pile": ["word", "then", "cards"], "relay": ["say", "steps", "ask"], "night": ["say", "clock"], "call": ["say"], "end": []}
GROUND = {"dot": "white", "phone": "color", "split": "split", "pile": "color", "night": "dark", "end": "white"}
HEADS = {"meet": ["say"], "swap": ["old", "new"], "link": ["from", "to"], "pile": ["word", "then"], "relay": ["say", "end"]}
SMALLEST = {"wide": 70, "tall": 58, "square": 52}                # a headline smaller than this cannot be read on a phone


class Wrong(Exception):
    pass


def size_of(f):
    out = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height", "-of", "csv=p=0:s=x", str(f)], capture_output=True, text=True, check=True).stdout
    return [int(x) for x in out.strip().strip("x").split("x")[:2]]


def luminance(h):
    h = h.lstrip("#")
    h = "".join(c * 2 for c in h) if len(h) == 3 else h
    v = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    r, g, b = [x / 12.92 if x <= .03928 else ((x + .055) / 1.055) ** 2.4 for x in v]
    return .2126 * r + .7152 * g + .0722 * b


def contrast(a, b):
    x, y = sorted((luminance(a), luminance(b)), reverse=True)
    return (x + .05) / (y + .05)


class Film:
    def __init__(self, path, shape="wide"):
        self.file = Path(path).resolve()
        self.dir, self.shape, self.size = self.file.parent, shape, SIZES[shape]
        try:
            raw = json.loads(self.file.read_text(encoding="utf-8"))
        except json.JSONDecodeError as e:
            raise Wrong(f"{path} is not valid JSON: {e}") from None
        self.problems, self.warnings, self.pages, self.clips = [], [], {}, {}
        self.product, self.facts, self.music = {"ink": "#111113", **raw["product"]}, raw.get("facts", []), raw.get("music")
        for k in ("name", "color"):
            if not self.product.get(k):
                raise Wrong(f'product has no "{k}"')
        for k in ("color", "ink"):
            if not re.fullmatch(r"#[0-9a-fA-F]{6}", self.product[k]):
                raise Wrong(f'product "{k}" must look like #d9532c, not {self.product[k]}')
        if self.product.get("font"):
            self.product["font"] = self.path(self.product["font"]).as_uri()
        self.buddy = self.make_buddy(raw.get("buddy", {}))
        self.scenes = [{**{k: v for k, v in s.items() if k not in SIZES}, **s.get(shape, {})} for s in raw["scenes"]]
        self.build()

    def make_buddy(self, b):
        b = {"shape": "ball", "color": self.product["color"], **b}
        if b.get("logo"):
            b["pic"] = self.picture({"pic": b.pop("logo")})
        elif b["shape"] not in SHAPES:
            raise Wrong(f'the buddy\'s "shape" must be one of {", ".join(SHAPES)}, or give it a "logo"')
        return b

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
            self.pages[name] = {**d, "url": pic.as_uri(), "scale": size_of(pic)[0] / d["size"][0]}
        return self.pages[name]

    def box(self, shot, what, pad=0):
        """[x, y, width, height] in pixels of the picture, from a text on the page, several texts, or numbers."""
        d = self.page(shot)
        if what == "page":
            what = [0, 0, *d["size"]]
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
        return [round(v * d["scale"], 1) for v in (b[0] - pad, b[1] - pad, b[2] + 2 * pad, b[3] + 2 * pad)]

    def picture(self, m):
        """A real screen, a clip or a picture file, ready for the page."""
        if m.get("shot"):
            return {"url": self.page(m["shot"])["url"], "crop": self.box(m["shot"], m.get("look", "page"), m.get("pad", 0))}
        if m.get("clip"):
            self.clips[m["clip"]] = {"file": str(self.path(m["clip"])), "from": m.get("from", 0)}
            return {"clip": m["clip"]}
        if m.get("pic"):
            f = self.path(m["pic"])
            return {"url": f.as_uri(), "size": [100, 100] if f.suffix == ".svg" else size_of(f)}
        raise Wrong('a picture needs "shot", "clip" or "pic"')

    def icon(self, i):
        if "." in i:
            return {"pic": self.picture({"pic": i})}
        if i not in ICONS:
            raise Wrong(f'there is no icon "{i}". Use a file (icons/mail.svg) or one of: {", ".join(ICONS)}')
        return i

    def card(self, x):
        if isinstance(x, str):
            return {"title": x}
        x = dict(x)
        if any(x.get(k) for k in ("shot", "clip", "pic")):
            return {"media": self.picture(x)}
        if x.get("icon"):
            x["icon"] = self.icon(x["icon"])
        elif not (x.get("title") or x.get("value")):
            raise Wrong('a card needs "title", "value", "icon", "shot", "clip" or "pic"')
        return x

    def build(self):
        t, scenes = 0., self.scenes
        for i, s in enumerate(scenes):
            kind = s.get("do")
            if kind not in NEEDS:
                raise Wrong(f'scene {i + 1}: "do" must be one of {", ".join(NEEDS)}')
            missing = [k for k in NEEDS[kind] if not s.get(k)]
            if missing:
                self.problems.append(f'scene {i + 1} ({kind}) needs "{missing[0]}"')
                s["d"] = 2
            try:
                if not missing:
                    self.scene(s, kind)
                    s["d"] = s.get("beats", self.beats(s, kind)) * BEAT
            except (Wrong, KeyError, TypeError) as e:
                self.problems.append(f'scene {i + 1} ({kind}): {e if isinstance(e, Wrong) else f"check {e}"}')
                s["d"] = 2
            s.update(t0=t, t1=t + s["d"])
            t = s["t1"]
        if scenes[0]["do"] != "meet" or scenes[-1]["do"] != "end":
            self.problems.append('the first scene must be "meet" and the last one "end"')
        extra = -round(t / BEAT) % 4 * BEAT                       # whole bars, so the music ends where the film does
        scenes[-1]["d"] += extra
        scenes[-1]["t1"] = self.seconds = t + extra
        self.rules()

    def beats(self, s, kind):
        if kind == "phone":
            return 4 + max(1, len(s.get("chat", [])))
        if kind == "desk":
            return (0 if not s.get("say") else 4 if len(s["say"].split()) > 4 else 3) + 4 + (len(s["windows"]) > 1)
        if kind == "relay":
            return math.ceil((min(4, len(s["steps"])) * .5 + 3.5) / BEAT)
        if kind == "swap":
            return 5 if max(len(s["old"].split()), len(s["new"].split())) > 2 else 4
        return {"meet": 6, "split": 5, "chips": 4, "dot": 4, "type": 8, "link": 5, "pile": 7, "night": 13, "call": 5, "end": 7}[kind]

    def scene(self, s, kind):
        if kind == "meet":
            s.setdefault("say", "Introducing")
        if kind in ("meet", "pile"):
            s["cards"] = [self.card(x) for x in s["cards"]]
        if s.get("show"):
            show = s.pop("show")
            s["media"] = self.picture(show)
            if show.get("mark"):
                s["mark"] = self.box(show["shot"], show["mark"], show.get("mark_pad", 0))
        if kind == "type":
            s["out"] = [self.card({"icon": x} if isinstance(x, str) else x) for x in s["out"]]
            if len(s["say"].split()) < 3:
                raise Wrong('"say" needs at least three words: the first one fills the frame, the rest follows')
        if kind == "desk":
            for w in s["windows"]:
                w["media"] = self.picture(w)
                for k in ("shot", "clip", "pic", "look"):
                    w.pop(k, None)
        if kind == "split" and not (s.get("media") or s.get("icons") or s.get("notes")):
            raise Wrong('needs "show" (a real screen), "icons" or "notes" for its second half')
        if kind == "phone" and not (s.get("media") or s.get("chat")):
            raise Wrong('needs "chat" or "show" (a real screen, as a phone shows it)')
        if kind == "night" and (not isinstance(s["say"], list) or len(s["say"]) != 2 or not all(re.fullmatch(r"\d{1,2}:\d\d", x) for x in s["clock"])):
            raise Wrong('"say" is a list of two short lines, "clock" is from and to in 24 hours: ["23:40", "6:10"]')
        for k in ("icons", "marks"):
            if s.get(k):
                s[k] = [self.icon(x) for x in s[k]]

    # ---- DESIGN.md, the part a computer can check
    def words(self, s):
        """Every text of a scene that somebody will read, as (where, text)."""
        for k in ("say", "old", "new", "from", "to", "word", "then", "end", "title", "sub", "status", "ask", "button", "label"):
            v = s.get(k)
            for x in v if isinstance(v, list) else [v] if isinstance(v, str) else []:
                yield k, x
        for k in ("chips", "done"):
            yield from ((k, x) for x in s.get(k, []))
        for m in s.get("chat", []):
            yield "chat", m.get("me") or m.get("it")
        for k in ("cards", "notes", "steps", "windows", "out"):
            for x in s.get(k, []):
                for q in ("title", "text", "value", "who", "button"):
                    if isinstance(x.get(q), str):
                        yield k, x[q]
                yield from ((k, r) for r in x.get("rows", []))

    def rules(self):
        S, warn = self.scenes, self.warnings.append
        for i, s in enumerate(S):
            kind = s["do"]
            for k in HEADS.get(kind, ["say"]):
                for x in s[k] if isinstance(s.get(k), list) else [s.get(k)]:
                    if not isinstance(x, str):
                        continue
                    if len(x.split()) > 7 and kind != "end":
                        warn(f'scene {i + 1}: "{x}" has {len(x.split())} words; 7 is the most anyone reads here, 2 to 5 is best')
                    if x.count("\n") > 1:
                        warn(f"scene {i + 1}: more than two lines")
            for k, x in self.words(s):
                for n in re.findall(r"\d[\d.,:]*", x or ""):
                    if not any(n.strip(".,:") in f.get("claim", "") and f.get("source") for f in self.facts):
                        self.problems.append(f'scene {i + 1}: "{x}" has the number {n} without a source. Add it to "facts" as {{"claim": "...{n}...", "source": "..."}} or take it out')
            if i and kind == S[i - 1]["do"]:
                warn(f"scenes {i} and {i + 1} are both {kind}: change one, or the film feels stuck")
        for k in {s["do"] for s in S}:
            if sum(s["do"] == k for s in S) > 2:
                warn(f'"{k}" is used more than twice')
        g = [s.get("bg") or GROUND.get(s["do"], "paper") for s in S]
        for i in range(len(g) - 4):
            if len({"light" if x in ("paper", "split") else x for x in g[i:i + 5]}) == 1:
                warn(f"scenes {i + 1} to {i + 5} all stand on the same ground: put a dot, phone or night scene in between")
                break
        if g.count("color") > 2:
            warn("the full colour fills the frame more than twice: it is only strong when it is rare")
        if "dark" not in g and "color" not in g:
            warn("no scene changes the light: add a phone or a night scene in the second half")
        if not 20 <= self.seconds <= 45:
            warn(f"{self.seconds:.0f} seconds; 25 to 40 fit this format")
        if contrast(self.product["ink"], "#f5f1ec") < 7:
            warn("the ink is too light to read on paper: take a nearly black version of it")
        if not self.pages and not self.clips:
            warn("nothing real is shown: one screen of the product or one thing it made is worth more than any drawing")
        for c in self.facts:
            if not c.get("source"):
                self.problems.append(f'the fact "{c.get("claim")}" has no source')

    def for_page(self, frames, fps, shutter):
        return {"size": self.size, "product": self.product, "buddy": self.buddy, "scenes": json.loads(json.dumps(self.scenes)), "seconds": self.seconds, "fps": fps, "shutter": shutter, "clips": frames}


def judge(film, looks):
    """What the page says can be read at every moment, checked against DESIGN.md."""
    W, H = film.size
    out, seen, over = [], {}, {}
    for t, r in looks:
        k = next((i for i, s in enumerate(film.scenes) if t < s["t1"]), len(film.scenes) - 1)
        bx, by, br = r["buddy"]
        for w in r["words"]:
            if w["role"] == "deco":
                continue
            m = seen.setdefault((k, w["role"], w["text"]), {"n": 0, "out": 0, "hit": 0, **w, "size": 0})
            m["n"] += 1
            m["out"] += not (w["x"] >= 14 and w["x"] + w["w"] <= W - 14 and w["y"] >= 10 and w["y"] + w["h"] <= H - 10)
            near = math.hypot(max(w["x"] - bx, 0, bx - w["x"] - w["w"]), max(w["y"] + w["h"] * .12 - by, 0, by - w["y"] - w["h"] * .8))
            m["hit"] += near < br * .8
            m["size"] = max(m["size"], w["size"])
        read = [w for w in r["words"] if w["role"] != "deco"] if film.scenes[k]["do"] not in ("meet", "pile") else []
        for i, a in enumerate(read):
            for b in read[i + 1:]:
                if min(a["x"] + a["w"], b["x"] + b["w"]) - max(a["x"], b["x"]) > 12 and min(a["y"] + a["h"], b["y"] + b["h"]) - max(a["y"], b["y"]) > .3 * min(a["h"], b["h"]):
                    over[k, a["text"], b["text"]] = over.get((k, a["text"], b["text"]), 0) + 1
    step = looks[1][0] - looks[0][0] if len(looks) > 1 else .1
    for (k, role, text), m in seen.items():
        kind, name = film.scenes[k]["do"], f'scene {k + 1}: "{text}"'
        if role == "head":
            if m["size"] < SMALLEST[film.shape] and kind != "end":
                out.append(f"{name} is only {m['size']:.0f} px high: use fewer words")
            need = .25 + .1 * len(text.split())                  # after the last letter has arrived; people read along while it comes in
            if m["n"] * step < need:
                out.append(f"{name} can be read for only {m['n'] * step:.1f} s, it needs {need:.1f}: more beats or fewer words")
            if m["out"] > 2 and kind not in ("link", "relay", "pile"):
                out.append(f"{name} runs out of the frame")
            if m["hit"] * step > .7 and kind != "pile":
                out.append(f"the buddy covers {name}")
        elif kind in ("meet", "pile"):
            continue                                             # cards that fly past are seen, not read
        elif m["size"] < 22:
            out.append(f"{name} is tiny ({m['size']:.0f} px): shorten it")
        c = contrast(m["color"], m["bg"])
        if c < (3 if m["size"] > 60 else 4):
            out.append(f"{name} is hard to read on its ground (contrast {c:.1f})")
    out += [f'scene {k + 1}: "{a}" and "{b}" lie on top of each other' for (k, a, b), n in over.items() if n * step > .4]
    return out


def cut_clips(film, tmp):
    """Every clip as pictures, 30 a second, at most 8 seconds of it. Three at a time."""
    out, jobs = {}, []
    for k, (name, c) in enumerate(film.clips.items()):
        d = Path(tmp, f"c{k}")
        d.mkdir()
        w, h = size_of(c["file"])
        z = min(1, 900 / max(w, h))
        jobs.append((name, d, ["ffmpeg", "-v", "error", "-ss", str(c["from"]), "-i", c["file"], "-an", "-t", "8", "-vf", f"fps=30,scale={round(w * z / 2) * 2}:{round(h * z / 2) * 2}", "-q:v", "3", "-threads", "2", f"{d}/%04d.jpg"]))
    for k in range(0, len(jobs), 3):
        for x in [subprocess.Popen(j[2]) for j in jobs[k:k + 3]]:
            if x.wait():
                sys.exit("ffmpeg could not read one of the clips")
    for name, d, _ in jobs:
        files = sorted(d.glob("*.jpg"))
        if not files:
            sys.exit(f'{name} has no pictures after "from"')
        w, h = size_of(files[0])
        out[name] = {"frames": d.as_uri(), "count": len(files), "w": w, "h": h}
    return out


async def pages(p, data, n, cpu):
    b, card, slow = await chrome(p, cpu)
    sounds = []

    async def one():
        pg = await b.new_page(viewport={"width": 640, "height": 640})
        pg.set_default_timeout(600000)
        errors = []
        pg.on("pageerror", lambda e: errors.append(str(e)))
        await pg.goto((HERE.parent / "assets" / "page.html").as_uri())
        try:
            await pg.wait_for_function("window.loaded === true", timeout=20000)
            sounds[:] = await pg.evaluate("f => start(f)", data)
        except Exception as e:
            sys.exit(f"The film could not start: {errors[0] if errors else str(e)[:600]}")
        return pg
    print(f"drawing on {card}" + (" (slow: use --fps 30)" if slow else ""), flush=True)
    return b, [await one() for _ in range(n)], sounds


async def ask(film, jobs, cpu, shutter=1):
    """Runs (javascript, argument) pairs on the page, three at a time."""
    from playwright.async_api import async_playwright
    with tempfile.TemporaryDirectory(prefix="film-") as tmp:
        data = film.for_page(await asyncio.to_thread(cut_clips, film, tmp), 60, shutter)
        async with async_playwright() as p:
            b, pgs, _ = await pages(p, data, min(3, len(jobs)), cpu)
            out = [None] * len(jobs)

            async def work(k):
                for i in range(k, len(jobs), len(pgs)):
                    out[i] = await pgs[k].evaluate(*jobs[i])
            await asyncio.gather(*[work(k) for k in range(len(pgs))])
            await b.close()
    return out


async def render(film, a, silent):
    from playwright.async_api import async_playwright
    first, last = a.start or 0, min(film.seconds, a.end or film.seconds)
    n, t0 = round((last - first) * a.fps), time.time()
    with tempfile.TemporaryDirectory(prefix="film-") as tmp:
        data = film.for_page(await asyncio.to_thread(cut_clips, film, tmp), a.fps, 8 if a.fps > 30 else 10)
        async with async_playwright() as p:
            b, pgs, sounds = await pages(p, data, a.tabs, a.cpu)
            enc = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "image2pipe", "-framerate", str(a.fps), "-c:v", "mjpeg", "-i", "-", "-vf",
                                    "scale=out_range=tv:out_color_matrix=bt709,format=yuv420p,setparams=color_primaries=bt709:color_trc=bt709:colorspace=bt709", "-c:v", "libx264", "-preset", "medium",
                                    "-crf", "16", "-maxrate", "20M", "-bufsize", "32M", "-g", str(a.fps * 2), "-movflags", "+faststart", str(silent)], stdin=subprocess.PIPE)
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
                    if written % max(1, n // 5) == 0 and written < n:
                        print(f"{written} of {n} frames, about {(time.time() - t0) / written * (n - written):.0f} s left", flush=True)
            await asyncio.gather(write(), *[work(k) for k in range(len(pgs))])
            enc.stdin.close()
            await b.close()
            if enc.wait():
                sys.exit("ffmpeg could not write the film")
    print(f"picture: {n} frames in {time.time() - t0:.0f} s")
    return sounds


def inspect(out, want, fps, whole, silent):
    """Look at the finished file: all frames there, nothing frozen, sound at the right level."""
    r = json.loads(subprocess.run(["ffprobe", "-v", "error", "-count_packets", "-show_entries", "stream=codec_type,nb_read_packets", "-of", "json", str(out)], capture_output=True, text=True, check=True).stdout)["streams"]
    frames, bad = int(next(s for s in r if s["codec_type"] == "video")["nb_read_packets"]), []
    if frames != round(want * fps):
        bad.append(f"{frames} frames, expected {round(want * fps)}")
    log = subprocess.run(["ffmpeg", "-hide_banner", "-i", str(out), "-an", "-vf", "scale=480:-2,freezedetect=n=0.0004:d=1.3", "-f", "null", "-"], capture_output=True, text=True).stderr
    for at, d in zip(re.findall(r"freeze_start: ([\d.]+)", log), re.findall(r"freeze_duration: ([\d.]+)", log)):
        if whole and float(at) + float(d) < want - 2:
            bad.append(f"nothing moves for {float(d):.1f} s from {float(at):.1f} s on")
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
                b, card, slow = await chrome(p)
                await b.close()
                return card, not slow
        r["draws on"], r["fast"] = asyncio.run(go())
        r["browser"] = True
    except (ImportError, SystemExit):
        pass
    r["ready"] = all(r[k] for k in ("ffmpeg", "playwright", "browser", "numpy and scipy"))
    print(json.dumps(r, indent=1))
    return 0 if r["ready"] else 1


def sheet(film, out, cpu):
    ts = [s["t0"] + s["d"] * q for s in film.scenes for q in (.1, .36, .62, .88)]
    w = {"square": 270, "wide": 420, "tall": 200}[film.shape]
    looks = [round(i * .1, 2) for i in range(int(film.seconds * 10))]
    got = asyncio.run(ask(film, [("t => frame(t)", t) for t in ts] + [("t => read(t)", t) for t in looks], cpu))
    with tempfile.TemporaryDirectory() as tmp:
        for i, x in enumerate(got[:len(ts)]):
            name = f"{i // 4 + 1} {film.scenes[i // 4]['do']}  " if i % 4 == 0 else ""
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", "-", "-vf", f"scale={w}:-2,drawtext=text='{name}{ts[i]:.1f}':x=6:y=5:fontsize=16:fontcolor=lime:box=1:boxcolor=black@.6", "-q:v", "2", f"{tmp}/{i:03d}.jpg"], input=base64.b64decode(x), check=True)
        cols = 8 if film.shape != "wide" else 4
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", f"{tmp}/%03d.jpg", "-vf", f"tile={cols}x{-(-len(ts) // cols)}:padding=5:color=0x444444", "-frames:v", "1", "-q:v", "2", out], check=True)
    for x in judge(film, list(zip(looks, got[len(ts):]))):
        print("look at:", x)
    print("look at:", out)


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("film", nargs="?")
    p.add_argument("--out")
    p.add_argument("--plan", action="store_true")
    p.add_argument("--sheet")
    p.add_argument("--still", type=float, nargs="+")
    p.add_argument("--size", choices=SIZES, default="wide")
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
    if not a.film:
        p.error("give a film.json")
    try:
        film = Film(a.film, a.size)
    except (Wrong, OSError, KeyError) as e:
        sys.exit(f"WRONG: {f'film.json needs {e}' if isinstance(e, KeyError) else e}")
    if a.plan or film.problems:
        for i, s in enumerate(film.scenes):
            says = " / ".join(x.replace("\n", " ") for k in HEADS.get(s["do"], ["say"]) for x in (s[k] if isinstance(s.get(k), list) else [s.get(k)]) if isinstance(x, str))
            print(f"{i + 1:3}  {s['t0']:5.1f} - {s['t1']:5.1f}  {s['do']:6} {says}")
        print(f"     {film.seconds:.0f} seconds, {len(film.clips)} clips, {len(film.facts)} facts")
        for f in film.facts:
            print(f"     fact: {f.get('claim')}  <-  {f.get('source')}")
    for w in film.warnings:
        print("look at:", w)
    if film.problems:
        sys.exit("\n".join(["", *("WRONG: " + x for x in film.problems)]))
    if a.sheet:
        sheet(film, a.sheet, a.cpu)
    if a.still:
        f = Path(a.out or "still.png")
        for t, x in zip(a.still, asyncio.run(ask(film, [("t => frame(t)", t) for t in a.still], a.cpu, 8))):
            g = f if len(a.still) == 1 else f.with_name(f"{f.stem}-{t:g}{f.suffix}")
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", "-", str(g)], input=base64.b64decode(x), check=True)
            print("look at:", g)
        return
    if a.out:
        first, want = a.start or 0, min(film.seconds, a.end or film.seconds) - (a.start or 0)
        with tempfile.TemporaryDirectory(prefix="film-") as tmp:
            pic, wav = Path(tmp, "p.mp4"), Path(tmp, "s.wav")
            sounds = asyncio.run(render(film, a, pic))
            if a.silent:
                shutil.copy(pic, a.out)
            else:
                sound.mix(film, sounds, wav)
                subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(pic), "-ss", str(first), "-t", str(want), "-i", str(wav), "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-c:a", "aac", "-b:a", "224k", "-movflags", "+faststart", str(a.out)], check=True)
        ok = inspect(a.out, want, a.fps, want == film.seconds, a.silent)
        print(f"{'film' if ok else 'NOT GOOD YET'}: {a.out}  ({want:.1f} s, {'x'.join(map(str, film.size))}, {a.fps} fps{', silent' if a.silent else ''})")
        sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()

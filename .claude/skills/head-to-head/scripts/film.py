#!/usr/bin/env python3
"""Turn film.json into a head-to-head film: three colours, torn letters, and real numbers drawn to scale.

    python3 scripts/film.py film.json --plan                        # every number with its source, the ratios, the times, and what is wrong
    python3 scripts/film.py film.json --sheet sheet.jpg             # four moments of every scene on one image: look before rendering
    python3 scripts/film.py film.json --still 7.4 --out f.png       # one frame at full size
    python3 scripts/film.py film.json --out film.mp4                # 1920x1080, 60 fps, with sound
    python3 scripts/film.py film.json --out tall.mp4 --size tall    # tall 1080x1920, square 1080x1080
    python3 scripts/film.py --check                                 # what this computer has

Options: --from 5 --to 9 renders a part (with --sheet: 24 moments of that part), --fps 30 is a quick draft, --silent leaves the sound out.
Needs Python 3.9+, Playwright with Chrome, ffmpeg, numpy and scipy. SKILL.md explains film.json.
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

SIZES = {"wide": [1920, 1080], "square": [1080, 1080], "tall": [1080, 1920]}
SCENES = ("smash", "gone", "scale", "race", "number", "tanks", "work", "grid", "words", "end")
NEEDS = {"smash": ["object"], "gone": ["words"], "scale": ["few", "many", "stamp"], "race": ["title", "fast", "slow", "than"], "tanks": ["title", "bars", "stamp"],
         "work": ["left", "right"], "grid": ["type", "clip", "lanes"], "words": ["words", "total"], "end": []}


class Wrong(Exception):
    pass


def size_of(f):
    out = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height", "-of", "csv=p=0:s=x", str(f)], capture_output=True, text=True, check=True).stdout
    return [int(x) for x in out.strip().strip("x").split("x")[:2]]


def seconds_of(f):
    return float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(f)], capture_output=True, text=True, check=True).stdout)


def places(v):
    """How many decimals the number was given with, two at most."""
    return min(2, len(repr(v).split(".")[1])) if isinstance(v, float) and v % 1 else 0


def say(v, unit):
    """528 s -> 8 min 48 s, 4113 ms -> 4.11 s, 452 KB -> 452 KB, 12 $ -> $12"""
    if unit == "s" and v >= 100:
        h, m, s = int(v // 3600), int(v // 60) % 60, int(v % 60)
        return f"{h} h {m:02d} min" if h else f"{m} min {s:02d} s"
    if unit == "ms" and v >= 1000:
        return f"{v / 1000:.2f}".rstrip("0").rstrip(".") + " s"
    n = f"{v:,.{places(v)}f}"
    return f"${n}" if unit == "$" else f"{n}%" if unit == "%" else f"{n} {unit}".strip()


def times(big, small):
    """The ratio as it may be said: rounded down, so the film never claims more than was measured."""
    r = big / small
    if r >= 20:
        return f"{int(r):,}"
    r = math.floor(r * 10 + 1e-9) / 10
    return f"{r:.1f}".removesuffix(".0")


class Film:
    def __init__(self, path, shape):
        self.file = Path(path).resolve()
        self.dir, self.shape, self.size = self.file.parent, shape, SIZES[shape]
        try:
            raw = json.loads(self.file.read_text(encoding="utf-8"))
        except json.JSONDecodeError as e:
            raise Wrong(f"{path} is not valid JSON: {e}") from None
        self.problems, self.warnings, self.pages, self.clips, self.numbers, self.said = [], [], {}, {}, [], []
        self.product = {"dark": "#0a0908", "light": "#faf8f4", **raw["product"]}
        for k in ("name", "color"):
            if not self.product.get(k):
                raise Wrong(f'product has no "{k}"')
        for k in ("color", "dark", "light"):
            if not re.fullmatch(r"#[0-9a-fA-F]{6}", self.product[k]):
                raise Wrong(f'product "{k}" must look like #d9532c, not {self.product[k]}')
        light = [sum(q * ((v / 12.92) if v <= .04045 else ((v + .055) / 1.055) ** 2.4) for q, v in zip((.2126, .7152, .0722), (int(self.product[k][j:j + 2], 16) / 255 for j in (1, 3, 5)))) for k in ("color", "dark")]
        contrast = (max(light) + .05) / (min(light) + .05)
        if contrast < 3.5:
            self.warnings.append(f'the colour {self.product["color"]} is hard to see on {self.product["dark"]} (contrast {contrast:.1f}, it needs 3.5): take a lighter one of the brand')
        self.music, self.scenes, self.hits = raw.get("music"), [], []
        t = 0.
        for i, s in enumerate(raw["scenes"]):
            s = {**{k: v for k, v in s.items() if k not in SIZES}, **s.get(shape, {})}
            kind = s.get("do")
            if kind not in SCENES or kind == "number":
                raise Wrong(f'scene {i + 1}: "do" must be one of {", ".join(x for x in SCENES if x != "number")}')
            missing = [k for k in NEEDS.get(kind, []) if k not in s]
            if missing:
                self.problems.append(f'scene {i + 1} ({kind}) needs {", ".join(missing)}')
                continue
            self.where = f"scene {i + 1} ({kind})"
            try:
                made = getattr(self, kind)(s)
            except (Wrong, KeyError, TypeError) as e:
                self.problems.append(f'{self.where}: {e if isinstance(e, Wrong) else f"needs {e}" if isinstance(e, KeyError) else f"something has the wrong shape ({e})"}')
                continue
            for m in made if isinstance(made, list) else [made]:
                m.update(t0=round(t, 3), t1=round(t + m["d"], 3), i=len(self.scenes))
                self.hits += [round(t + h, 3) for h in m.pop("hits", [])]
                self.scenes.append(m)
                t += m["d"]
        self.seconds = t
        kinds = [s["do"] for s in self.scenes]
        if not self.problems:
            if kinds[-1] != "end":
                self.problems.append('the last scene must be "end": the name, the link, and how it was measured')
            if len(self.numbers) < 2:
                self.warnings.append("there is nothing to compare in this film; it lives on two or three real comparisons")
            if not 20 <= t <= 45:
                self.warnings.append(f"{t:.1f} seconds; 28 to 40 fit this format")

    # ---- what the scenes are made of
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

    def box(self, shot, what):
        d = self.page(shot)
        pad = what.get("pad", 0) if isinstance(what, dict) else 0
        what = what["around"] if isinstance(what, dict) else what
        if isinstance(what, str):
            i = find(d["items"], what)
            if not i:
                raise Wrong(f'"{what}" is not on the page {shot}. Look with: python3 scripts/shoot.py {shot} --find "..."')
            what = i["box"]
        x, y, w, h = what
        return [round(v * d["scale"], 1) for v in (x - pad, y - pad, w + 2 * pad, h + 2 * pad)]

    def show(self, m):
        """A picture in a scene: {"shot", "look"}, {"clip"}, or a list of them next to each other."""
        if isinstance(m, list):
            return {"row": [self.show(x) for x in m]}
        if isinstance(m, str):
            m = {"clip": m}
        if m.get("clip"):
            return {"clip": self.clip(m["clip"]), "sharp": bool(m.get("sharp"))}
        if m.get("shot"):
            return {"shot": m["shot"], "look": self.box(m["shot"], m["look"])}
        raise Wrong('a picture is {"shot": ..., "look": ...} or {"clip": ...}')

    def clip(self, name):
        if name not in self.clips:
            self.clips[name] = {"file": str(self.path(name))}
        return name

    def number(self, n):
        """Every number needs a source: where it was measured, or the page it stands on."""
        v = n["value"]
        if isinstance(v, bool) or not isinstance(v, (int, float)) or v <= 0:
            raise Wrong(f'"value" must be a number above 0, not {v!r}')
        if len(str(n.get("source", "")).strip()) < 8:
            raise Wrong(f'the number {v} ("{n.get("label", "")}") has no "source". Say how it was measured or where it is written; without that it may not be in the film')
        u = n.get("unit", "")
        out = {**n, "unit": u, "places": places(v), "text": n.get("says") or say(v, u), "format": "$#" if u == "$" else "#%" if u == "%" else f"# {u}".strip()}
        self.numbers.append((self.where, out))
        return out

    def ratio(self, stamp, a, b):
        """A sticker that begins with × gets the ratio of the two numbers, worked out here."""
        if not stamp.startswith("×"):
            if re.search(r"\d+(\.\d+)?\s*[×x]", stamp):
                raise Wrong(f'write the sticker as "× {stamp.split(None, 1)[-1]}": the tool works out the number')
            return stamp
        text = f"{times(max(a, b), min(a, b))}{stamp}"
        self.said.append((self.where, text, max(a, b) / min(a, b)))
        return text

    # ---- the scenes: what is in them, and when things happen (seconds since the scene began)
    def smash(self, s):
        o = s["object"]
        if o.get("phone"):
            o = {"phone": [self.clip(c) for c in o["phone"]]}
        elif o.get("model") or o.get("logo"):
            k = "model" if o.get("model") else "logo"
            o = {**o, k: self.path(o[k]).as_uri()}
        else:
            raise Wrong('"object" is {"phone": [clips]}, {"model": "models/clock.gltf"} or {"logo": "old-way.svg"}')
        place = s.get("at", o.get("at"))
        if place is not None:
            if not (isinstance(place, list) and len(place) == 3 and all(isinstance(q, (int, float)) for q in place)):
                raise Wrong(f'"at" is the place of the hit, [x, y, z], not {place}')
            o["at"] = place
        return {"do": "smash", "object": o, "d": 1.5, "at": {"hit": 1.0}}

    def gone(self, s):
        start = s.get("start", "No more")
        long = [w for w in s["words"] if len(w) > 12]
        if long:
            self.warnings.append(f"{self.where}: {', '.join(long)} is long; words of 5 to 10 letters look best")
        first = [k * .25 for k in range(len(start.split()))]
        w0 = first[-1] + .25
        words = [w0] + [w0 + 1 + .5 * k for k in range(len(s["words"]) - 1)]
        last = max(words[-1], w0 + .5)
        return {"do": "gone", "start": start, "words": s["words"], "d": last + 1.5, "at": {"start": first, "words": words, "slash": w0 + .5, "drain": last + .75}, "hits": [*first, *words, w0 + .5]}

    def scale(self, s):
        few, many = self.number(s["few"]), self.number(s["many"])
        if few["unit"] != many["unit"] or few["value"] >= many["value"]:
            raise Wrong('"few" and "many" need the same unit, and few must be the smaller one')
        per = s.get("block", few["value"] if many["value"] / few["value"] <= 3000 and few["value"] % 1 or few["unit"] else 1)
        few["blocks"], many["blocks"] = max(1, round(few["value"] / per)), round(many["value"] / per)
        if many["blocks"] > 4000:
            raise Wrong(f'{many["blocks"]:,} blocks are too many to see: give "block", how much one block stands for')
        drawn, true = many["blocks"] / few["blocks"], many["value"] / few["value"]
        if abs(drawn / true - 1) > .08:
            self.warnings.append(f"{self.where}: with this block the picture shows {drawn:.0f}×, but it is {true:.0f}×. Take a block that goes into {few['value']:g} without a rest, such as {few['value']:g} or {few['value'] / 2:g}")
        return {"do": "scale", "few": few, "many": many, "note": s.get("note", ""), "stamp": self.ratio(s["stamp"], few["value"], many["value"]), "than": s.get("than", ""), "d": 4.0, "at": {"pull": .75, "full": 2.0, "stamp": 2.5}, "hits": [0, 2.5]}

    def race(self, s):
        fast, slow = self.number(s["fast"]), self.number(s["slow"])
        if fast["unit"] != slow["unit"] or fast["unit"] not in ("s", "ms"):
            raise Wrong('a race is about time: both units "s", or both "ms". For sizes, prices and counts use "tanks" or "scale"')
        r = slow["value"] / fast["value"]
        if r < 2:
            raise Wrong(f"{r:.1f}× is too close for a race. Use tanks, or leave it out")
        if r > 100:
            self.warnings.append(f"{self.where}: {r:.0f}× is more than an eye can follow in a race; tanks or scale show it better")
        fast["show"], slow["show"], d = self.show(s["fast"]["show"]), self.show(s["slow"]["show"]), 4.0
        real = slow["value"] / (1000 if slow["unit"] == "ms" else 1) / (d - .35)
        k = max(real, 1 / real)
        speed = "real time" if k < 1.05 else f"{'sped up' if real > 1 else 'slowed'} {k:,.0f}×" if k >= 10 else f"{'sped up' if real > 1 else 'slowed'} {k:.1f}×"
        self.said.append((self.where, f"{times(slow['value'], fast['value'])}× {s['than']}", r))
        return [{"do": "race", "title": s["title"], "fast": fast, "slow": slow, "wins": int(r + 1e-9), "flash": math.ceil(.35 * r / (d - .35)), "tick": math.ceil(r / (d - .35) / 6), "speed": speed, "d": d, "at": {"end": d - .25, "rise": d - .3}},
                {"do": "number", "number": f"{times(slow['value'], fast['value'])}×", "text": s["than"], "fine": s.get("fine", f"{fast['text']} against {slow['text']}"), "d": 2.5, "at": {"text": .5}, "hits": [0, .5]}]

    def tanks(self, s):
        bars = sorted((self.number(b) for b in s["bars"]), key=lambda b: b["value"])
        ours = [b for b in bars if b.get("ours")]
        if len(ours) != 1 or not 2 <= len(bars) <= 4 or len({b["unit"] for b in bars}) > 1:
            raise Wrong('"bars" needs 2 to 4 numbers with the same unit, and exactly one with "ours": true')
        other = max((b for b in bars if not b.get("ours")), key=lambda b: abs(math.log(b["value"] / ours[0]["value"])))
        if s.get("against"):
            other = next((b for b in bars if b["label"] == s["against"]), None) or self.bad(f'"against" must be the label of a bar, not {s["against"]}')
        at = [0. if b.get("ours") else .5 + .25 * k for k, b in enumerate(bars)]
        flood = bool(self.scenes and self.scenes[-1]["do"] == "number")
        return {"do": "tanks", "title": s["title"], "bars": bars, "flood": flood, "stamp": self.ratio(s["stamp"], ours[0]["value"], other["value"]), "than": s.get("than", ""), "d": 4.0, "at": {"bars": at, "stamp": 2.5}, "hits": [2.5]}

    def words_with_numbers(self):
        """Numbers that stand in plain words: the tool cannot check them, so a person has to."""
        out = []
        for s in self.scenes:
            bits = [s.get(k, "") for k in ("title", "note", "than", "text", "total", "link")] + [s.get("stamp", "")] * (not any(s.get("stamp") == q for _, q, _ in self.said)) + s.get("lines", []) + s.get("how", [])
            if s["do"] == "work":
                bits += s["left"]["type"] + [q[k] for q in s["right"]["steps"] for k in ("text", "small")]
            out += [b for b in bits if re.search(r"\d", b)]
        return list(dict.fromkeys(out))

    def bad(self, text):
        raise Wrong(text)

    def work(self, s):
        steps = [{"text": q["text"], "small": q.get("small", ""), "show": self.show(q["show"])} for q in s["right"]["steps"]]
        if not 3 <= len(steps) <= 6:
            raise Wrong('"right" needs 3 to 6 "steps"')
        lines = s["left"]["type"]
        if any(len(q) > 32 for q in lines) or len(lines) > 9:
            self.warnings.append(f"{self.where}: up to 9 lines of 32 letters fit on the left")
        at = [.5 + .5 * k for k in range(len(steps))]
        stamp = at[-1] + 1
        return {"do": "work", "left": s["left"], "right": {**s["right"], "steps": steps}, "stamp": s.get("stamp", ""), "d": stamp + 2, "at": {"steps": at, "typed": stamp - .25, "stamp": stamp}, "hits": [stamp] if s.get("stamp") else []}

    def grid(self, s):
        lanes = [self.number(x) for x in s["lanes"]]
        if any(x["unit"] not in ("s", "ms") for x in lanes) or len({x["unit"] for x in lanes}) > 1 or len(lanes) > 3:
            raise Wrong('"lanes" are 1 to 3 times, all in "s" or all in "ms"; yours first')
        name = self.clip(s["clip"])
        w, h = size_of(self.clips[name]["file"])
        W, H = self.size
        room = (W - 88) / (H * (.66 if self.shape != "tall" else .52))
        fit = min(((abs(math.log((room * r / c) / (w / h))), r, c) for r in range(1, 4) for c in range(2, 8) if 5 <= r * c <= 12))
        n, long = fit[1] * fit[2], min(8, seconds_of(self.clips[name]["file"]))
        stamp = s.get("stamp", "")
        if stamp.startswith("×") and len(lanes) > 1:
            stamp = self.ratio(stamp, lanes[0]["value"], lanes[-1]["value"])
        fill = max(.75, round(min(1.5, len(s["type"]) / 40) * 4) / 4)
        return {"do": "grid", "type": s["type"], "clip": name, "columns": fit[2], "moments": [round((k + .5) / n * long, 2) for k in range(n)], "lanes": lanes, "colour": s.get("colour", False), "stamp": stamp, "than": s.get("than", ""),
                "d": fill + 3.75 if (fill + 3.75) % .5 == 0 else fill + 4, "at": {"fill": fill, "end": fill + 2, "stamp": fill + 2.25}, "hits": [fill + 2.25] if stamp else []}

    def words(self, s):
        words = [{"text": q} if isinstance(q, str) else {**q, **({"clip": self.clip(q["clip"])} if q.get("clip") else {})} for q in s["words"]]
        each = .5
        total = each * len(words) + (0 if (each * len(words)) % .5 == 0 else .25)
        return {"do": "words", "words": words, "title": s.get("title", ""), "total": s["total"], "colour": s.get("colour", True), "d": total + 1.5, "at": {"words": [each * k for k in range(len(words))], "total": total}, "hits": [each * k for k in range(len(words))] + [total]}

    def end(self, s):
        how = s.get("how", [])
        how = [how] if isinstance(how, str) else how
        if self.numbers and not how:
            self.problems.append(f'{self.where}: needs "how": one or two lines that say when and on what the numbers were measured')
        mark = self.path(s["mark"]).as_uri() if s.get("mark") else None
        return {"do": "end", "name": s.get("name", self.product["name"]), "mark": mark, "lines": s.get("lines", []), "link": s.get("link", ""), "how": how, "d": 5.0, "at": {"land": .5, "name": .75, "line": 1.25, "link": 1.5}, "hits": [.75]}

    def for_page(self, frames):
        return {"size": self.size, "product": self.product, "scenes": self.scenes, "seconds": self.seconds, "hits": self.hits, "look": {"dot": 3, "u": min(self.size) / 1080},
                "shots": {k: v["url"] for k, v in self.pages.items()}, "clips": frames}


def cut_clips(film, tmp):
    """Every clip as pictures, 30 a second, at most 8 seconds of it. Three at a time."""
    out, jobs = {}, []
    for k, (name, c) in enumerate(film.clips.items()):
        d = Path(tmp, f"c{k}")
        d.mkdir()
        w, h = size_of(c["file"])
        z = min(1, film.size[1] / h)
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
        pg.on("console", lambda m: m.type == "error" and errors.append(m.text))
        await pg.goto((HERE.parent / "assets" / "page.html").as_uri())
        try:
            await pg.wait_for_function("window.loaded === true", timeout=20000)
            await pg.evaluate("f => start(f)", data)
            await pg.evaluate("t => frame(t)", 0)
            if errors:
                raise RuntimeError
        except Exception as e:
            sys.exit(f"The film could not start: {errors[0] if errors else str(e)[:600]}")
        return pg
    print(f"drawing on {card}", flush=True)
    return b, [await one() for _ in range(n)]


async def stills(film, ts, cpu):
    from playwright.async_api import async_playwright
    with tempfile.TemporaryDirectory(prefix="film-") as tmp:
        data = film.for_page(await asyncio.to_thread(cut_clips, film, tmp))
        async with async_playwright() as p:
            b, pgs = await pages(p, data, min(3, len(ts)), cpu)
            out = [None] * len(ts)

            async def work(k):
                for i in range(k, len(ts), len(pgs)):
                    out[i] = base64.b64decode(await pgs[k].evaluate("t => frame(t)", ts[i]))
            await asyncio.gather(*[work(k) for k in range(len(pgs))])
            await b.close()
    return out


async def render(film, a, silent):
    from playwright.async_api import async_playwright
    first, last = a.start or 0, min(film.seconds, a.end or film.seconds)
    n, t0 = round((last - first) * a.fps), time.time()
    with tempfile.TemporaryDirectory(prefix="film-") as tmp:
        data = film.for_page(await asyncio.to_thread(cut_clips, film, tmp))
        async with async_playwright() as p:
            b, pgs = await pages(p, data, a.tabs, a.cpu)
            enc = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "image2pipe", "-framerate", str(a.fps), "-c:v", "mjpeg", "-i", "-", "-vf",
                                    "scale=out_range=tv:out_color_matrix=bt709,format=yuv420p,setparams=color_primaries=bt709:color_trc=bt709:colorspace=bt709", "-c:v", "libx264", "-preset", "medium",
                                    "-crf", "17", "-maxrate", "24M", "-bufsize", "40M", "-g", str(a.fps * 2), "-movflags", "+faststart", str(silent)], stdin=subprocess.PIPE)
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
    """Look at the finished file: all frames there, and the sound at the right level."""
    r = json.loads(subprocess.run(["ffprobe", "-v", "error", "-count_packets", "-show_entries", "stream=codec_type,nb_read_packets", "-of", "json", str(out)], capture_output=True, text=True, check=True).stdout)["streams"]
    frames, bad = int(next(s for s in r if s["codec_type"] == "video")["nb_read_packets"]), []
    if frames != round(want * fps):
        bad.append(f"{frames} frames, expected {round(want * fps)}")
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
    p.add_argument("film", nargs="?")
    p.add_argument("--out")
    p.add_argument("--plan", action="store_true")
    p.add_argument("--sheet")
    p.add_argument("--still", type=float)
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
    except (Wrong, OSError) as e:
        sys.exit(f"WRONG: {e}")
    if a.plan or film.problems:
        for s in film.scenes:
            about = {"gone": lambda: s["start"] + " " + ", ".join(s["words"]), "words": lambda: ", ".join(q["text"] for q in s["words"]) + ", " + s["total"], "number": lambda: f"{s['number']} {s['text']} ({s['fine']})", "work": lambda: s["stamp"], "end": lambda: s["name"],
                     "race": lambda: f"{s['title']}, {s['speed']}", "grid": lambda: s["type"]}.get(s["do"], lambda: s.get("stamp", ""))()
            print(f"{s['i'] + 1:3}  {s['t0']:5.1f} - {s['t1']:5.1f}  {s['do']:6} {about}")
        print(f"     {film.seconds:.1f} seconds, {len(film.clips)} clips\n\nThe numbers in this film. Check each one against its source:")
        for where, n in film.numbers:
            print(f"  {n['text']:>14}  {n.get('label', '')}\n{'':18}{n['source']}")
        if film.said:
            print("What the film claims, rounded down:")
        for where, text, r in film.said:
            print(f"  {text}  (exactly {r:,.3f})")
        if film.words_with_numbers():
            print("Also said in words, so check these yourself:")
        for q in film.words_with_numbers():
            print(f"  {q}")
    for w in film.warnings:
        print("look at:", w)
    if film.problems:
        sys.exit("\n".join(["", *("WRONG: " + x for x in film.problems)]))
    if a.sheet:
        ts = [s["t0"] + s["d"] * q for s in film.scenes for q in (.1, .35, .68, .96)]
        if a.start is not None or a.end is not None:             # one part of the film, closer
            x, y = a.start or 0, min(film.seconds, a.end or film.seconds)
            ts = [x + (y - x) * (k + .5) / 24 for k in range(24)]
        w = {"square": 270, "wide": 400, "tall": 190}[a.size]
        with tempfile.TemporaryDirectory() as tmp:
            for i, x in enumerate(asyncio.run(stills(film, ts, a.cpu))):
                subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", "-", "-vf", f"scale={w}:-2,drawtext=text='{ts[i]:.2f}':x=6:y=5:fontsize=18:fontcolor=lime:box=1:boxcolor=black@.6", "-q:v", "3", f"{tmp}/{i:03d}.jpg"], input=x, check=True)
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", f"{tmp}/%03d.jpg", "-vf", f"tile=8x{-(-len(ts) // 8)}:padding=5:color=0x444444", "-frames:v", "1", "-q:v", "3", a.sheet], check=True)
        print("look at:", a.sheet)
    if a.still is not None:
        f = Path(a.out or "still.png")
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", "-", str(f)], input=asyncio.run(stills(film, [a.still], a.cpu))[0], check=True)
        print("look at:", f)
        return
    if a.out:
        first, want = a.start or 0, min(film.seconds, a.end or film.seconds) - (a.start or 0)
        with tempfile.TemporaryDirectory(prefix="film-") as tmp:
            pic, wav = Path(tmp, "p.mp4"), Path(tmp, "s.wav")
            if not a.silent:
                sound.mix(film, wav)
            asyncio.run(render(film, a, pic))
            if a.silent:
                shutil.copy(pic, a.out)
            else:
                subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(pic), "-ss", str(first), "-t", str(want), "-i", str(wav), "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-c:a", "aac", "-b:a", "224k", "-movflags", "+faststart", str(a.out)], check=True)
        ok = inspect(a.out, want, a.fps, want == film.seconds, a.silent)
        print(f"{'film' if ok else 'NOT GOOD YET'}: {a.out}  ({want:.1f} s, {'x'.join(map(str, film.size))}, {a.fps} fps{', silent' if a.silent else ''})")
        sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()

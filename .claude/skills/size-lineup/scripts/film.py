#!/usr/bin/env python3
"""Turn a list of things with their real size into a film: a person on a salt flat, and everything at true scale, each thing bigger than the last.

    film.py scene.json --plan                              # the words with their seconds, and what is wrong; draws nothing
    film.py scene.json --stills 0,jumbo,seventy+.4 --out look.jpg   # single moments on one picture; a moment is a second or a spoken word
    film.py scene.json --sheet look.jpg                    # one picture every 2 seconds
    film.py --model albatross --out look.jpg               # one model from eight sides, and its size as built (--models my.js for your own)
    film.py scene.json --out film.mp4                      # the film with voice and sound. Stopped half-way? Run it again, it goes on
    film.py --ready                                        # is everything here that it needs?

Times in a scene file are seconds, or words of the voice: "coffee", "coffee+0.3", "5:lets" (in the 5th line), "5:" (its start), "5:end", "end".
"""
import argparse
import asyncio
import base64
import copy
import hashlib
import io
import json
import math
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.dont_write_bytecode = True
import sound  # noqa: E402

SIZE = re.compile(r"^(\d+(?:\.\d+)?) (mm|cm|m|km) (wide|high|long)$")
METRES = {"mm": .001, "cm": .01, "m": 1, "km": 1000}
AXES = ["wide", "high", "long"]


def size_of(text):
    """"3.5 m wide" -> (3.5, "wide")"""
    m = SIZE.match(str(text))
    if not m:
        raise Wrong(f'the size "{text}" has to look like "3.5 m wide", "71 m long" or "30 cm high"')
    return float(m.group(1)) * METRES[m.group(2)], m.group(3)


class Wrong(Exception):
    """Something in the scene file the user has to change."""


def plain(word):
    return re.sub(r"[^a-z0-9']", "", word.lower())


class Film:
    """The scene file with every moment turned into seconds."""

    def __init__(self, path, speak=True):
        self.path = Path(path)
        if not self.path.exists():
            self.path = HERE.parent / "examples" / f"{path}.json"
        if not self.path.exists():
            raise Wrong(f"there is no scene file {path}. Ready-made ones: {', '.join(sorted(p.stem for p in (HERE.parent / 'examples').glob('*.json')))}")
        self.raw = json.loads(self.path.read_text(encoding="utf-8"))
        self.warnings, says = [], [s if isinstance(s, dict) else {"say": s} for s in self.raw.get("say", [])]
        if not says:
            raise Wrong('"say" is empty: write the spoken lines first, the picture hangs on their words')
        voice = self.raw.get("voice", {})
        self.spoken = sound.speak([s["say"] for s in says], voice, self.path.parent) if speak else [(None, .30 * len(s["say"].split()) + .25) for s in says]
        self.lines, self.words, t = [], [], voice.get("start", .12)
        for i, (s, (wav, long)) in enumerate(zip(says, self.spoken)):
            t += s.get("before", 0)
            self.lines.append({"text": s["say"], "at": round(t, 3), "end": round(t + long, 3), "wav": wav})
            for w, a, b in sound.words(s["say"], wav, long):
                self.words.append({"word": w, "line": i + 1, "at": round(t + a, 3), "end": round(t + b, 3)})
            t += long + s.get("after", voice.get("pause", .3))
        self.seconds = round(float(self.raw.get("seconds") or t + voice.get("tail", .8)), 3)
        self.data = self.numbers()

    # ---- when
    def when(self, v, where=""):
        if isinstance(v, (int, float)) or re.fullmatch(r"\s*\d*\.?\d+\s*", str(v)):
            return float(v)
        m = re.fullmatch(r"\s*(?:(\d+):)?\s*([A-Za-z0-9']*)\s*([+-]\s*[\d.]+)?\s*", str(v))
        if not m:
            raise Wrong(f'{where}: "{v}" is not a moment. Use seconds, or a spoken word like "coffee+0.3" or "5:lets"')
        line, word, off = m.group(1), plain(m.group(2) or ""), float((m.group(3) or "0").replace(" ", ""))
        if line and not 0 < int(line) <= len(self.lines):
            raise Wrong(f'{where}: "{v}" asks for line {line}, the voice has {len(self.lines)}')
        if line and word in ("", "end"):
            return self.lines[int(line) - 1]["end" if word else "at"] + off
        if word == "end":
            return self.seconds + off
        if word == "" and not line:
            return off
        hits = [w for w in self.words if plain(w["word"]) == word and (not line or w["line"] == int(line))]
        if not hits:
            raise Wrong(f'{where}: the voice never says "{word}"' + (f" in line {line}" if line else ""))
        if len({w["line"] for w in hits}) > 1:
            raise Wrong(f'{where}: "{word}" is said in lines {", ".join(str(n) for n in sorted({w["line"] for w in hits}))}; write "{hits[0]["line"]}:{word}"')
        return hits[0]["at"] + off

    def rows(self, v, where):
        if not (isinstance(v, list) and v and isinstance(v[0], list) and len(v[0]) in (2, 3)):
            return v
        out = [[round(self.when(q[0], where), 3), *q[1:]] for q in v]
        for (a, *_), (b, *_), (say, *_) in zip(out, out[1:], v[1:]):
            if b <= a:
                raise Wrong(f'{where}: the row at "{say}" ({b:.2f} s) comes before the row above it ({a:.2f} s)')
        return out

    # ---- what
    def numbers(self):
        raw = copy.deepcopy(self.raw)
        things, last = raw.get("things", []), 0
        if not things:
            raise Wrong('"things" is empty: that is the list, smallest first')
        names = [x.get("name") for x in things]
        if None in names or len(set(names)) < len(names):
            raise Wrong("things: each one needs a name of its own")
        for x in things:
            where = f'things "{x["name"]}"'
            if "is" not in x or "size" not in x:
                raise Wrong(f'{where}: "is" (the model) and "size" (what the label says) have to be there')
            x["metres"], x["axis"] = size_of(x["size"])
            x.setdefault("says", x["name"].capitalize())
            if x["metres"] < last and not x.get("again"):
                raise Wrong(f'{where}: {x["size"]} is smaller than the one before it. Smallest first')
            last = max(last, x["metres"])
            path = [q if len(q) > 2 else [*q, [0, 0, 0]] for q in x.get("path", [[0, [0, 0, 0], [0, 0, 0]]])]
            x["path"] = [[t, [*at, *turn]] for t, at, turn in self.rows(path, f"{where} path")]
            if isinstance(x.get("beat"), list):
                x["beat"] = self.rows(x["beat"], f"{where} beat")
            for k in ("from", "until"):
                if k in x:
                    x[k] = round(self.when(x[k], where), 3)
            x["labels"] = x.get("labels", [])
            for q in x["labels"]:
                q["at"], q["until"] = (round(self.when(q[k], f"{where} label"), 3) for k in ("at", "until"))
        cam = []
        for i, c in enumerate(raw.get("camera", [])):
            far = math.dist(c["from"], c["to"])
            tens = math.log10(max(far, .08) / .08)     # soft behind a bee, sharp from the feet to the hills once the picture is wide
            open_ = far * (.030 - .0284 * min(1, tens / 2.2)) * .1 ** min(1, max(0, tens - 2.2))
            cam.append({"at": round(self.when(c["at"], f"camera[{i}]"), 3), "cut": bool(c.get("cut")) or i == 0, "roll": c.get("roll", 0), "v": [*c["from"], *c["to"], c.get("fov", 42), c.get("lens", round(open_, 5))]})
        if not cam:
            raise Wrong('"camera" is empty')
        if any(b["at"] <= a["at"] for a, b in zip(cam, cam[1:])):
            raise Wrong("camera: the rows are not in order of time")
        out = {"place": raw.get("place", {}), "things": things, "camera": cam, "captions": self.captions(), "seconds": self.seconds}
        if raw.get("models"):
            f = (self.path.parent / raw["models"]).resolve()
            if not f.exists():
                raise Wrong(f'"models": there is no file {f}')
            out["models"] = f.as_uri()
            self.model_code = f.read_bytes()
        man = raw.get("person", {})
        if man:
            for q in man.get("look", []):
                if not isinstance(q[1], list) and q[1] not in names:
                    raise Wrong(f'person look: there is no thing called "{q[1]}"')
            man["look"] = [[round(self.when(q[0], "person look"), 3), q[1]] for q in man.get("look", [])]
        out["person"] = man
        for k in ("shakes", "notes"):
            out[k] = raw.get(k, [])
            for q in out[k]:
                for m in ("at", "until"):
                    if m in q:
                        q[m] = round(self.when(q[m], k), 3)
        if "light" in raw:
            out["light"] = raw["light"]
        if "captionAt" in raw:
            out["captionAt"] = self.rows(raw["captionAt"], "captionAt")
        self.judge(out)
        return out

    def captions(self):
        """One or two words at a time, never across a comma or a full stop."""
        out, last = [], None
        for w in self.words:
            text = re.sub(r"[.,!?;:]+$", "", w["word"])
            if last and not last["shut"] and last["n"] < 2 and w["line"] == last["line"] and len(last["text"]) + len(text) < 13:
                last.update(text=f'{last["text"]} {text}', end=w["end"], n=last["n"] + 1, shut=text != w["word"])
            else:
                last = {"text": text, "at": w["at"], "end": w["end"], "n": 1, "line": w["line"], "shut": text != w["word"]}
                out.append(last)
        return [[c["at"] if i else 0, round(min(c["end"] + .35, n["at"] if n else 1e9), 3), c["text"]] for i, (c, n) in enumerate(zip(out, [*out[1:], None]))]

    def judge(self, out):
        """What a viewer would mind, said before anything is drawn."""
        n = len(self.words)
        if not 40 <= n <= 85:
            self.warnings.append(f"{n} spoken words: 50 to 75 carry 22 to 30 seconds best")
        if len(self.lines[0]["text"].split()) > 12:
            self.warnings.append("the first line is longer than 12 words: say the surprising thing at once")
        if re.search(r"\b(follow|subscribe|like and|comment)\b", " ".join(x["text"] for x in self.lines), re.I):
            self.warnings.append("the voice asks for something: this format just ends the thought")
        changes = {0., *(c["at"] for c in out["camera"]), *(r[0] for x in out["things"] for r in x["path"]), *(q["at"] for x in out["things"] for q in x["labels"]), *(q["at"] for q in out["notes"])}
        changes = sorted(c for c in changes if 0 <= c < self.seconds)
        for a, b in zip(changes, [*changes[1:], self.seconds]):
            if b - a > 2.8:
                self.warnings.append(f"nothing new between {a:.1f} and {b:.1f} s: move the camera or a thing")
        for c in out["camera"][1:]:
            if c["cut"]:
                self.warnings.append(f"a cut at {c['at']:.1f} s: the eye loses the scale. Let the camera go there in one move")
        for a, b in zip(out["things"], out["things"][1:]):
            if a["metres"] * 1.15 > b["metres"] and not b.get("again"):
                self.warnings.append(f'"{b["name"]}" is hardly bigger than "{a["name"]}": nobody will see it')
        for x in out["things"]:
            if not x["labels"] and not x.get("again"):
                self.warnings.append(f'"{x["name"]}" never says its size: give it "labels"')
        if not self.raw.get("facts"):
            self.warnings.append('no "facts": write down where each claim comes from before you publish it')

    def for_page(self, w, h, samples):
        return {**self.data, "w": w, "h": h, "samples": samples}


# ---- drawing

async def page(p, data, cpu):
    from browser import chrome
    b, card, slow = await chrome(p, cpu)
    pg = await b.new_page(viewport={"width": 600, "height": 600})
    pg.set_default_timeout(900000)
    said = []
    pg.on("pageerror", lambda e: said.append(str(e)))
    pg.on("console", lambda m: said.append(m.text) if m.type == "error" else None)
    await pg.goto((HERE.parent / "assets" / "page.html").as_uri())
    try:
        await pg.wait_for_function("window.loaded === true", timeout=30000)
        got = await pg.evaluate("f => start(f)", data)
    except Exception as e:
        sys.exit(f"The film could not start: {said[0][:1500] if said else str(e)[:1500]}")
    wrong = too_big_or_small(data["things"], got["sizes"])
    if wrong:
        await b.close()
        sys.exit(f"WRONG: {wrong}")
    print(f"drawing on {card}" + (" (slow: try --size 540x960 --samples 6)" if slow else ""), flush=True)
    return b, pg, said


def too_big_or_small(things, sizes):
    """The promise of this film: every model, as built, is as big as its label says. None, or the first that is more than 1 % off."""
    for x in things:
        if not x["metres"]:
            print(f'{x["name"]} as built: ' + ", ".join(f"{v:.4g} m {k}" for k, v in zip(AXES, sizes[x["name"]])))
            continue
        real = sizes[x["name"]][AXES.index(x["axis"])]
        if abs(real / x["metres"] - 1) > .01:
            return f'"{x["name"]}" is built {real:.4g} m {x["axis"]}, but its label says {x["size"]}'
    return None


def undrawn(said):
    """What the page complained about, short. None when everything was drawn. A part whose drawing code is broken is simply missing from the picture."""
    if not said:
        return None
    lines = [x.strip() for x in "\n".join(said).splitlines() if "ERROR:" in x]
    return "Something could not be drawn, so it is missing from the picture: " + " | ".join(list(dict.fromkeys(lines))[:6] or [said[0][:600]])


async def stills(film, times, a, columns=8):
    from PIL import Image
    from playwright.async_api import async_playwright
    async with async_playwright() as p:
        b, pg, said = await page(p, film.for_page(a.w, a.h, a.samples), a.cpu)
        shots = [Image.open(io.BytesIO(base64.b64decode(await pg.evaluate("t => frame(t)", t)))) for t in times]
        await b.close()
    if len(shots) == 1:
        shots[0].save(a.out, quality=93)
    else:
        w = min(a.w, a.wide // min(columns, len(shots)))
        h, n = round(w * a.h / a.w), min(columns, len(shots))
        sheet = Image.new("RGB", (w * n, h * -(-len(shots) // n)))
        for i, s in enumerate(shots):
            sheet.paste(s.resize((w, h), Image.LANCZOS), (i % n * w, i // n * h))
        sheet.save(a.out, quality=90)
    print(a.out, " ".join(f"{t:.1f}" for t in times))
    if undrawn(said):
        sys.exit(undrawn(said))


async def render(film, a, parts, limit):
    """Pieces of 3 seconds, each its own file, so a stopped film goes on where it was."""
    from playwright.async_api import async_playwright
    n, long = round(film.seconds * a.fps), 3 * a.fps
    todo = [i for i in range(0, n, long) if not (parts / f"{i:06d}.mp4").exists()]
    if not todo:
        return True
    t0, done = time.time(), 0
    async with async_playwright() as p:
        b, pg, said = await page(p, film.for_page(a.w, a.h, a.samples), a.cpu)
        (parts / "near.json").write_text(json.dumps(await pg.evaluate("nearness(.05)")))
        for i in todo:
            count, tmp = min(long, n - i), parts / "part.mp4"
            enc = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "image2pipe", "-framerate", str(a.fps), "-c:v", "mjpeg", "-i", "-", "-vf", "scale=out_range=tv:out_color_matrix=bt709,format=yuv420p,setparams=color_primaries=bt709:color_trc=bt709:colorspace=bt709",
                                    "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-maxrate", "16M", "-bufsize", "24M", "-g", str(a.fps), "-bf", "2", str(tmp)], stdin=subprocess.PIPE)
            for k in range(i, i + count):
                enc.stdin.write(base64.b64decode(await pg.evaluate("t => frame(t)", k / a.fps)))
            enc.stdin.close()
            if enc.wait():
                sys.exit("ffmpeg could not write the film")
            if undrawn(said):
                sys.exit(undrawn(said))
            tmp.rename(parts / f"{i:06d}.mp4")
            done += count
            each, left = (time.time() - t0) / done, n - i - count
            print(f"{(i + count) / a.fps:.0f} of {film.seconds:.0f} s, {each:.2f} s a picture, about {each * left / 60:.1f} min left", flush=True)
            if limit and left and time.time() - t0 + each * long > limit * 60:
                await b.close()
                return False
        await b.close()
    return True


async def nearness(film, a):
    """How near each thing is at every moment, for the sound alone."""
    from playwright.async_api import async_playwright
    async with async_playwright() as p:
        b, pg, _ = await page(p, film.for_page(90, 160, 1), a.cpu)
        out = await pg.evaluate("nearness(.05)")
        await b.close()
    return out


def join(film, a, parts):
    film.near = json.loads((parts / "near.json").read_text())
    (parts / "list.txt").write_text("".join(f"file '{p.name}'\n" for p in sorted(parts.glob("0*.mp4"))))
    sound.mix(film, parts / "sound.wav")
    gain = -14 - sound.loudness(parts / "sound.wav")
    # the limiter runs at four times the rate: a sharp pop has peaks between the samples, and those crackle
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-i", str(parts / "list.txt"), "-i", str(parts / "sound.wav"), "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-af", f"volume={gain:.2f}dB,aresample=192000,alimiter=limit=0.75:level=disabled,aresample=48000",
                    "-c:a", "aac", "-b:a", "192k", "-t", f"{film.seconds:.3f}", "-movflags", "+faststart", str(a.out)], check=True)
    print(f"{a.out}  {film.seconds:.1f} s, {sound.loudness(a.out):.1f} LUFS")


def turntable(a):
    """One model alone, from eight sides, so you can see whether it is good before it is in a film."""
    code = Path(a.models).resolve() if a.models else None
    sides = [(35, 8, 1.5), (90, 4, 1.35), (150, 12, 1.5), (0, 3, 1.2), (30, -14, 1.2), (20, 55, 1.5), (25, 6, .55), (62, 2, .42)]
    f = object.__new__(Film)
    f.seconds, f.warnings = len(sides), []
    f.data = {"place": {}, "person": {"at": [0, 0], "turn": 180} if a.model != "person" else {"at": [0, 0], "turn": 0}, "captions": [], "seconds": len(sides), "notes": [], "shakes": [], "things": [], "camera": [], **({"models": code.as_uri()} if code else {})}
    big, high = a.big, a.big * (.12 if a.stands else 1.1)
    if a.model != "person":
        f.data["things"] = [{"name": a.model, "is": a.model, "says": a.model, "size": "", "path": [[0, [big * 1.3 + 1, high, 0, 0, 0, 0]]], "labels": [], "axis": "long", "metres": 0}]
    for i, (round_, up, far) in enumerate(sides):
        r, u, d, c = math.radians(round_), math.radians(up), far * big, [big * 1.3 + 1, high, 0] if a.model != "person" else [0, .98, 0]
        c = [c[0], c[1] + (.5 * big if a.stands else 0), c[2] + (.30 * big if far < 1 and not a.stands else 0)] if a.model != "person" else [0, .98 if far > 1 else 1.45, 0]
        f.data["camera"].append({"at": i, "cut": True, "roll": 0, "v": [c[0] + d * math.sin(r) * math.cos(u), max(.03, c[1] + d * math.sin(u)), c[2] + d * math.cos(r) * math.cos(u), *c, 42, d * .004]})
    return f


def ready():
    have = {**sound.ready(), "ffmpeg": bool(shutil.which("ffmpeg"))}
    for k in ("playwright", "numpy", "scipy", "PIL"):
        try:
            __import__(k)
            have[k] = True
        except ImportError:
            have[k] = False
    print(json.dumps({"ready": all(v for k, v in have.items() if k != "exact word times"), **have}, indent=1))


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("scene", nargs="?")
    p.add_argument("--plan", action="store_true")
    p.add_argument("--stills")
    p.add_argument("--sheet")
    p.add_argument("--ready", action="store_true")
    p.add_argument("--model", help="look at one model from eight sides")
    p.add_argument("--models", help="a file with models of your own, for --model")
    p.add_argument("--big", type=float, default=10, help="with --model: about how big it is in metres")
    p.add_argument("--stands", action="store_true", help="with --model: it stands upright with its foot at height 0, like a tower")
    p.add_argument("--out", default="film.mp4")
    p.add_argument("--sound", metavar="WAV", help="only the sound")
    p.add_argument("--size", default="1080x1920")
    p.add_argument("--fps", type=int, default=30)
    p.add_argument("--samples", type=int, default=24, help="light samples in each picture: 8 is a sketch, 24 is clean")
    p.add_argument("--wide", type=int, default=1000, help="width of a sheet")
    p.add_argument("--minutes", type=float, default=0, help="stop drawing after about this long; run it again to go on")
    p.add_argument("--no-voice", action="store_true", help="guess the times, for a first look without a voice")
    p.add_argument("--cpu", action="store_true")
    a = p.parse_args()
    if a.ready:
        return ready()
    if not a.scene and not a.model:
        p.error("which scene file?")
    a.w, a.h = map(int, a.size.split("x"))
    if a.model:
        a.out = a.out if a.out != "film.mp4" else "model.jpg"
        return asyncio.run(stills(turntable(a), [i + .3 for i in range(8)], a, 4))
    try:
        film = Film(a.scene, speak=not a.no_voice)
        moments = [film.when(x, "--stills") for x in a.stills.split(",")] if a.stills else []
    except Wrong as e:
        sys.exit(f"WRONG: {e}")
    if a.plan:
        for x in film.lines:
            print(f"{x['at']:5.2f} to {x['end']:5.2f}  {x['text']}")
        print(f"{film.seconds:.1f} seconds, {len(film.words)} words. Captions: " + " | ".join(c[2] for c in film.data["captions"]))
        print("\n".join(f"look at: {w}" for w in film.warnings) or "Ready.")
        return None
    if a.sound:
        film.near = asyncio.run(nearness(film, a))
        sound.mix(film, a.sound)
        return print(a.sound)
    if a.sheet or moments:
        a.out = a.sheet or (a.out if a.out != "film.mp4" else "stills.jpg")
        return asyncio.run(stills(film, moments or [min(.02 + 2 * i, film.seconds - .05) for i in range(int(film.seconds / 2) + 1)], a))
    code = b"".join(f.read_bytes() for f in sorted((HERE.parent / "assets").rglob("*.js"))) + getattr(film, "model_code", b"")
    key = hashlib.sha1(json.dumps([film.data, a.size, a.fps, a.samples]).encode() + code).hexdigest()[:12]
    parts = Path(a.out).resolve().parent / f".{Path(a.out).stem}-{key}"
    parts.mkdir(parents=True, exist_ok=True)
    if not asyncio.run(render(film, a, parts, a.minutes)):
        return print("not finished: run the same command again to go on")
    join(film, a, parts)
    shutil.rmtree(parts)
    return None


if __name__ == "__main__":
    main()

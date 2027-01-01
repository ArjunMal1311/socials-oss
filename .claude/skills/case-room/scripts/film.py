#!/usr/bin/env python3
"""Turn a true case into a film: rooms without a roof, people without faces, one lamp that shows where to look.

    film.py scene.json --plan                              # the words with their seconds, and what is wrong; draws nothing
    film.py scene.json --stills 0,magnets,5:boxes+.4 --out look.jpg   # single moments on one picture; a moment is a second or a spoken word
    film.py scene.json --sheet look.jpg                    # one picture every 2 seconds
    film.py --model sandwich --big .25 --models my.js --out look.jpg  # one model from eight sides (a person: --model person)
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
        places = raw.get("places") or {}
        if not places:
            raise Wrong('"places" is empty: a film needs at least one place with rooms or ground')
        for name, p in places.items():
            here = f'place "{name}"'
            things, people = p.get("things", []), p.get("people", [])
            names = [x.get("name") for x in [*things, *people]]
            if None in names or len(set(names)) < len(names):
                raise Wrong(f"{here}: each thing and each person needs a name of its own")
            for x in [*p.get("rooms", []), *things, *people, *p.get("lamps", []), *p.get("glows", [])]:
                for k in ("from", "until"):
                    if k in x:
                        x[k] = round(self.when(x[k], here), 3)
            for x in things:
                where = f'{here}, thing "{x["name"]}"'
                if "is" not in x:
                    raise Wrong(f'{where}: "is" (the model) is missing')
                if "path" in x:
                    path = [q if len(q) > 2 else [*q, [0, 0, 0]] for q in x["path"]]
                    x["path"] = [[t, [*at, *turn]] for t, at, turn in self.rows(path, where)]
                x["set"] = {k: self.rows(v, f"{where} set {k}") for k, v in x.get("set", {}).items()}
                if x.get("held"):
                    if x["held"].get("by") not in [m["name"] for m in people]:
                        raise Wrong(f'{where}: held by "{x["held"].get("by")}", but nobody has that name')
                    x["held"]["to"] = self.rows(x["held"].get("to"), where)
            for m in people:
                where = f'{here}, person "{m["name"]}"'
                if not m.get("path"):
                    raise Wrong(f'{where}: "path" says where they stand: [[0, [x, z]]]')
                for k in ("path", "turn", "crouch", "kneel", "lean", "twist", "bend", "load"):
                    if k in m:
                        m[k] = self.rows(m[k], f"{where} {k}")
                if "look" in m:
                    m["look"] = [[round(self.when(q[0], where), 3), self.known(q[1], names, where)] for q in m["look"]]
                m["hands"] = {h: [[round(self.when(q[0], where), 3), self.known(q[1], names, where), *q[2:]] for q in rows] for h, rows in m.get("hands", {}).items()}
            for x in [*p.get("lamps", []), *p.get("glows", [])]:
                if "power" not in x or not ("on" in x or "at" in x):
                    raise Wrong(f'{here}: a lamp needs "power" and a place: "at" or "on"')
                for k in ("power", "at", "to", "on"):
                    if k in x:
                        x[k] = self.known(self.rows(x[k], f"{here} lamp {k}"), names, f"{here} lamp")
            for k in ("sky", "air"):
                if k in p:
                    p[k] = self.rows(p[k], f"{here} {k}")
        cam, last = [], next(iter(places))
        for i, c in enumerate(raw.get("camera", [])):
            far, new = math.dist(c["from"], c["to"]), c.get("in", last)
            if new not in places:
                raise Wrong(f'camera[{i}]: there is no place "{new}", only {", ".join(places)}')
            if i and new != last and not c.get("cut"):
                raise Wrong(f'camera[{i}]: from "{last}" to "{new}" needs "cut": true')
            last, focus = new, round(c.get("focus") or far, 4)
            cam.append({"at": round(self.when(c["at"], f"camera[{i}]"), 3), "in": new, "cut": bool(c.get("cut")) or i == 0, "v": [*c["from"], *c["to"], c.get("fov", 38), focus, c.get("lens", round(focus * .0065, 5))]})
        if not cam:
            raise Wrong('"camera" is empty')
        for a, b, c in zip(cam, cam[1:], raw["camera"][1:]):
            if b["at"] <= a["at"]:
                raise Wrong(f'camera: the rows are not in order of time: "{c["at"]}" is {b["at"]:.2f} s, the row above it {a["at"]:.2f} s')
        out = {"places": places, "camera": cam, "captions": self.captions(), "seconds": self.seconds, "light": raw.get("light", 1),
               "look": {"warm": "#ffb366", "cool": "#7fa6e0", "sky": "#8fb0e6", **raw.get("look", {})}}
        if raw.get("models"):
            f = (self.path.parent / raw["models"]).resolve()
            if not f.exists():
                raise Wrong(f'"models": there is no file {f}')
            out["models"] = f.as_uri()
            self.model_code = f.read_bytes()
        for k in ("shakes", "notes", "sounds"):
            out[k] = raw.get(k, [])
            for q in out[k]:
                for m in ("at", "until"):
                    if m in q:
                        q[m] = round(self.when(q[m], k), 3)
                if k == "sounds" and q.get("is") not in sound.NOISES:
                    raise Wrong(f'sounds: there is no noise "{q.get("is")}", only {", ".join(sound.NOISES)}')
        out["captionAt"] = self.rows(raw.get("captionAt", .76), "captionAt")
        self.judge(out)
        return out

    @staticmethod
    def known(q, names, where):
        """A target: a spot of a thing ("door.lever"), a person, a point [x, y, z], or {"own": [...]} seen from the person."""
        if isinstance(q, str) and q.split(".")[0] not in names:
            raise Wrong(f'{where}: there is nothing called "{q.split(".")[0]}" here')
        return q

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
        return [[c["at"] if i else 0, round(min(c["end"] + (.35 if n and n["line"] == c["line"] or not n else .02), n["at"] if n else 1e9), 3), c["text"]] for i, (c, n) in enumerate(zip(out, [*out[1:], None]))]

    def judge(self, out):
        """What a viewer would mind, said before anything is drawn."""
        n = len(self.words)
        if not 40 <= n <= 85:
            self.warnings.append(f"{n} spoken words: 50 to 70 carry 22 to 30 seconds best")
        if len(self.lines[0]["text"].split()) > 12:
            self.warnings.append("the first line is longer than 12 words: say the surprising thing at once")
        if re.search(r"\b(follow|subscribe|like and|comment)\b", " ".join(x["text"] for x in self.lines), re.I):
            self.warnings.append("the voice asks for something: this format just ends the thought")
        changes = {0., *(c["at"] for c in out["camera"]), *(q["at"] for q in out["notes"])}
        for p in out["places"].values():
            for x in [*p.get("things", []), *p.get("people", [])]:
                changes |= {r[0] for r in x.get("path", [])} | {r[0] for v in x.get("set", {}).values() if isinstance(v, list) for r in v} | {r[0] for v in x.get("hands", {}).values() for r in v}
        changes = sorted(c for c in changes if 0 <= c < self.seconds)
        for a, b in zip(changes, [*changes[1:], self.seconds]):
            if b - a > 2.8:
                self.warnings.append(f"nothing new between {a:.1f} and {b:.1f} s: move the camera, a person or a thing")
        for q in out["notes"]:
            if len(q["text"].split()) > 4:
                self.warnings.append(f'the note "{q["text"]}" is long: 1 to 4 words')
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
    for t, who, hand, far in got["misses"]:
        print(f"look at: at {t:.1f} s the {hand} hand of {who} is {far:.0f} cm short of what it should hold: step closer, lean or crouch")
    print(f"drawing on {card}" + (" (slow: try --size 540x960 --samples 6)" if slow else ""), flush=True)
    return b, pg, said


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


def join(film, a, parts):
    (parts / "list.txt").write_text("".join(f"file '{p.name}'\n" for p in sorted(parts.glob("0*.mp4"))))
    sound.mix(film, parts / "sound.wav")
    gain = -14 - sound.loudness(parts / "sound.wav")
    # the limiter runs at four times the rate: a sharp pop has peaks between the samples, and those crackle
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-i", str(parts / "list.txt"), "-i", str(parts / "sound.wav"), "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-af", f"volume={gain:.2f}dB,aresample=192000,alimiter=limit=0.75:level=disabled,aresample=48000",
                    "-c:a", "aac", "-b:a", "192k", "-t", f"{film.seconds:.3f}", "-movflags", "+faststart", str(a.out)], check=True)
    print(f"{a.out}  {film.seconds:.1f} s, {sound.loudness(a.out):.1f} LUFS")


def turntable(a):
    """One model alone in a dark room, from eight sides, so you can see whether it is good before it is in a film."""
    code, big, man = Path(a.models).resolve() if a.models else None, a.big, a.model == "person"
    f = object.__new__(Film)
    f.seconds, f.warnings = 8, []
    mid = [0, .95 if man else big * a.middle, 0]
    room = {"rooms": [{"size": [9, 9], "walls": "", "floor": "concrete"}], "sky": .7, "air": .4, "lamps": [{"at": [mid[0] - big * 1.6, mid[1] + big * 2.2, big * 1.8], "to": mid, "power": 34 * big * big, "angle": 34, "size": .08 * big},
            {"at": [big * 2, mid[1] + big, -big * 1.8], "to": mid, "power": 16 * big * big, "angle": 34, "color": "#8fb4ff", "size": .08 * big}],
            "things": [] if man else [{"name": "it", "is": a.model, "at": [0, 0, 0], "set": json.loads(a.set)}], "people": [{"name": "it", "path": [[0, [0, 0]]], "turn": 0, "hands": {}}] if man else []}
    f.data = {"places": {"look": room}, "captions": [], "captionAt": .8, "seconds": 8, "notes": [], "shakes": [], "sounds": [], "camera": [], "light": 1, "look": {"warm": "#ffb366", "cool": "#7fa6e0", "sky": "#8fb0e6"}, **({"models": code.as_uri()} if code else {})}
    for i, (round_, up, far) in enumerate([(25, 12, 2.0), (-60, 8, 2.0), (180, 14, 2.0), (90, 4, 2.0), (20, 60, 2.0), (35, 10, .9), (-30, 5, .7), (70, 25, .7)]):
        r, u, d = math.radians(round_), math.radians(up), far * big
        c = [0, 1.5, 0] if man and far < 1 else mid
        f.data["camera"].append({"at": i, "in": "look", "cut": True, "v": [c[0] + d * math.sin(r) * math.cos(u), max(.01, c[1] + d * math.sin(u)), c[2] + d * math.cos(r) * math.cos(u), *c, 40, d, d * .004]})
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
    p.add_argument("--big", type=float, default=1.8, help="with --model: about how big it is in metres")
    p.add_argument("--middle", type=float, default=.4, help="with --model: how high its middle is, as a part of --big")
    p.add_argument("--set", default="{}", help='with --model: its values, like \'{"open": 40}\'')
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

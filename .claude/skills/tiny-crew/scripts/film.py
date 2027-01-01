#!/usr/bin/env python3
"""Turn a scene file into a film of a tiny crew at work inside the body.

    film.py scene.json --plan                              # the words with their seconds, and what is wrong; draws nothing
    film.py scene.json --stills 0,coffee,lets+.4 --out look.jpg     # single moments on one picture; a moment is a second or a spoken word
    film.py scene.json --sheet look.jpg                    # one picture every 2 seconds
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

# what each act needs, and which of its fields are rows of [when, value]
ACTS = {
    "dock": {"need": {"at", "kind", "seats"}, "rows": set()},
    "undock": {"need": {"at", "seats"}, "rows": set()},
    "bump": {"need": {"at", "until", "kind", "seat"}, "rows": set()},
    "pile": {"need": {"kind", "place", "rows"}, "rows": {"rows"}},
    "mood": {"need": {"rows"}, "rows": {"rows"}},
    "label": {"need": {"at", "text", "to"}, "rows": set()},
    "shake": {"need": {"at"}, "rows": set()},
}
SHAPES = {"jelly", "bean", "pill", "spiky"}
DOES = {"stand", "yawn", "doze", "sleep", "drop", "jolt", "buzz", "push", "carry", "lookup", "worry", "cheer", "point"}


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
        plugs, crew, acts, world = raw.get("plugs", {}), raw.get("crew", []), raw.get("acts", []), raw.get("world", {})
        for k, x in plugs.items():
            if x.get("shape", "jelly") not in SHAPES:
                raise Wrong(f'plugs.{k}: there is no shape "{x["shape"]}". There are {", ".join(sorted(SHAPES))}')
        names = [c.get("name") for c in crew]
        if len(set(names)) < len(names) or None in names:
            raise Wrong("crew: everybody needs a name of their own")
        if len(crew) > 10:
            raise Wrong("crew: 10 at most, a phone can't show more")
        for c in crew:
            where = f'crew "{c["name"]}"'
            path = c.get("path") or [[0, c.get("at", [0, 1])]]
            c["path"] = self.rows(path, f"{where} path")
            if isinstance(c.get("face"), list):
                c["face"] = [[round(self.when(q[0], where), 3), *q[1:]] for q in c["face"]]
            c["acts"] = [[round(self.when(q[0], where), 3), *q[1:]] for q in c.get("acts", [])]
            if c["acts"] and c["acts"][0][0] > 0:
                c["acts"].insert(0, [-9, "stand"])
            for a, b in zip(c["acts"], c["acts"][1:]):
                if b[0] <= a[0]:
                    raise Wrong(f'{where}: "{b[1]}" ({b[0]:.2f} s) comes before "{a[1]}" ({a[0]:.2f} s)')
            for q in c["acts"]:
                if q[1] not in DOES:
                    raise Wrong(f'{where}: nobody can "{q[1]}". They can {", ".join(sorted(DOES))}; walking and running come from "path"')
            if isinstance(c.get("lamp"), list):
                c["lamp"] = self.rows(c["lamp"], f"{where} lamp")
        for i, a in enumerate(acts):
            kind = a.get("do")
            where = f"acts[{i}] ({kind})"
            if kind not in ACTS:
                raise Wrong(f'{where}: there is no such act. There are {", ".join(sorted(ACTS))}')
            if ACTS[kind]["need"] - set(a):
                raise Wrong(f'{where}: "{sorted(ACTS[kind]["need"] - set(a))[0]}" is missing')
            if "kind" in a and a["kind"] not in plugs:
                raise Wrong(f'{where}: "plugs" has no "{a["kind"]}"')
            if a.get("by") is not None and kind in ("dock", "bump") and a["by"] not in names:
                raise Wrong(f'{where}: nobody in the crew is called "{a["by"]}"')
            for k in ("at", "until"):
                if k in a:
                    a[k] = round(self.when(a[k], where), 3)
            for k in ACTS[kind]["rows"]:
                a[k] = self.rows(a[k], where)
            if kind == "pile":
                a["at"] = a["rows"][0][0]
                if a["rows"][-1][1] > 420:
                    raise Wrong(f"{where}: 420 in a pile at most")
                if "rush" in a:
                    a["rush"]["at"] = round(self.when(a["rush"]["at"], where), 3)
            a.setdefault("at", 0)
            if kind == "label" and len(a["text"]) > 14:
                self.warnings.append(f'the label "{a["text"]}" is long for a phone: 14 letters at most')
        cam = []
        for i, c in enumerate(raw.get("camera", [{"at": 0, "from": [0, 1.4, 6], "to": [0, 1.2, 0]}])):
            far, sharp = math.dist(c["from"], c["to"]), c.get("focus")
            if isinstance(sharp, str) and sharp not in [w.get("name") for w in raw.get("crew", [])]:
                raise Wrong(f'camera[{i}]: "focus" is a distance or the name of a worker, there is no "{sharp}"')
            cam.append({"at": round(self.when(c["at"], f"camera[{i}]"), 3), "cut": bool(c.get("cut")) or i == 0, "v": [*c["from"], *c["to"], c.get("fov", 38), sharp if sharp and not isinstance(sharp, str) else far, c.get("lens", min(.024 if isinstance(sharp, str) else .05, .011 * far))], **({"on": sharp} if isinstance(sharp, str) else {})})
        if [c["at"] for c in cam] != sorted(c["at"] for c in cam):
            raise Wrong("camera: the rows are not in order of time")
        out = {"world": world, "plugs": plugs, "crew": crew, "acts": acts, "camera": cam, "captions": self.captions(), "seconds": self.seconds}
        for k in ("light", "haze", "fog", "brightness"):
            if k in raw:
                out[k] = raw[k]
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
        if not 45 <= n <= 85:
            self.warnings.append(f"{n} spoken words: 55 to 70 carry 22 to 28 seconds best")
        if len(self.lines[0]["text"].split()) > 12:
            self.warnings.append("the first line is longer than 12 words: say the surprising thing at once")
        if re.search(r"\b(follow|subscribe|like and|comment)\b", " ".join(x["text"] for x in self.lines), re.I):
            self.warnings.append("the voice asks for something: this format just ends the thought")
        changes = {0., *(c["at"] for c in out["camera"]), *(r[0] for c in out["crew"] for r in c["path"]), *(q[0] for c in out["crew"] for q in c["acts"])}
        for a in out["acts"]:
            changes |= {a["at"], *(r[0] for r in a.get("rows", []))}
        changes = sorted(c for c in changes if 0 <= c < self.seconds)
        for a, b in zip(changes, [*changes[1:], self.seconds]):
            if b - a > 2.6:
                self.warnings.append(f"nothing new between {a:.1f} and {b:.1f} s: move the camera or give somebody something to do")
        cuts = [c["at"] for c in out["camera"] if c["cut"]]
        for a, b in zip(cuts, [*cuts[1:], self.seconds]):
            if b - a < .7:
                self.warnings.append(f"the shot at {a:.1f} s is over after {b - a:.1f} s: nobody can read it")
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
        await pg.evaluate("f => start(f)", data)
    except Exception as e:
        sys.exit(f"The film could not start: {said[0][:1500] if said else str(e)[:1500]}")
    print(f"drawing on {card}" + (" (slow: try --size 540x960 --samples 6)" if slow else ""), flush=True)
    return b, pg, said


def undrawn(said):
    """What the page complained about, short. None when everything was drawn. A part whose drawing code is broken is simply missing from the picture."""
    if not said:
        return None
    lines = [x.strip() for x in "\n".join(said).splitlines() if "ERROR:" in x]
    return "Something could not be drawn, so it is missing from the picture: " + " | ".join(lines[:3] or [said[0][:600]])


async def stills(film, times, a, columns=6):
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
    if not a.scene:
        p.error("which scene file?")
    a.w, a.h = map(int, a.size.split("x"))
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
    code = b"".join(f.read_bytes() for f in sorted((HERE.parent / "assets").glob("*.js")))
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

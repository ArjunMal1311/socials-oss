#!/usr/bin/env python3
"""Turn a tale file into a film of moving paper cut-outs.

    film.py tale.json --plan                              # the words with their seconds, and what is wrong; draws nothing
    film.py tale.json --stills 0,chair,laughing+.4 --out look.jpg     # single moments on one picture; a moment is a second or a spoken word
    film.py tale.json --sheet look.jpg                    # one picture every 2 seconds
    film.py tale.json --who                               # everybody in the tale, big, side by side: look at the faces first
    film.py tale.json --out film.mp4                      # the film with voice and sound. Stopped half-way? Run it again, it goes on
    film.py --ready                                       # is everything here that it needs?

Times in a tale file are seconds, or words of the voice: "chair", "chair+0.3", "4:laughing" (in the 4th line), "4:" (its start), "4:end", "end".
"""
import argparse
import asyncio
import base64
import copy
import hashlib
import io
import itertools
import json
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

# what the kit has. The tests hold these lists against the drawing code
HEADS = {"block", "egg", "tall", "slab", "cameo"}
NOSES = {"wedge", "bulb", "beam", "hook", "spike"}
TASHES = {"brush", "walrus", "pencil", "handle"}
HATS = {"tall", "cap", "bowler", "scarf"}
COLLARS = {"fur", "shirt", "lapel"}
HANDS = {"open", "fist", "point"}
PARTS = {"sky", "cloud", "ground", "house", "pole", "wire", "tree", "fence", "wall", "floor", "rug", "window", "bars", "chair", "stool", "table", "kettle", "bowl", "lamp", "frame", "page", "desk", "papers", "jack", "post", "prints"}
FX = {"snow", "smoke", "heat", "lines", "notes"}
DOES = {"laugh", "walk", "bow", "nod", "shiver", "puff", "talk", "type", "wag", "pat", "wave"}
POSE = {"x", "y", "size", "face", "rot", "squash", "lean", "head", "chin", "hat", "hatOn", "lids", "look", "brow", "tash", "mouth", "armA", "armB", "handA", "handB", "frontB", "legA", "legB", "swing", "up", "flat", "alpha", "shear", "wink", "proud", "lap"}
CROW = {"x", "y", "size", "face", "rot", "head", "bob", "lids", "look", "open", "flap"}
THING = {"x", "y", "rot", "size", "alpha", "bend", "wrist", "hand", "has", "hatRot", "swing", "grow", "h", "w", "a"}


WEAK = {"a", "an", "the", "his", "her", "its", "their", "my", "your", "for", "of", "in", "on", "at", "to", "by", "with", "and", "but", "or", "is", "was", "it", "that", "very"}


class Wrong(Exception):
    """Something in the tale file the user has to change."""


def plain(word):
    return re.sub(r"[^a-z0-9']", "", word.lower())


class Film:
    """The tale file with every moment turned into seconds."""

    def __init__(self, path, speak=True):
        self.path = Path(path)
        if not self.path.exists():
            self.path = HERE.parent / "examples" / f"{path}.json"
        if not self.path.exists():
            raise Wrong(f"there is no tale file {path}. Ready-made ones: {', '.join(sorted(p.stem for p in (HERE.parent / 'examples').glob('*.json')))}")
        self.raw = json.loads(self.path.read_text(encoding="utf-8"))
        self.warnings, says = [], [s if isinstance(s, dict) else {"say": s} for s in self.raw.get("say", [])]
        if not says:
            raise Wrong('"say" is empty: write the spoken lines first, the picture hangs on their words')
        voice = self.raw.get("voice", {})
        self.spoken = sound.speak([s["say"] for s in says], voice, self.path.parent) if speak else [(None, .34 * len(s["say"].split()) + .25) for s in says]
        self.lines, self.words, t = [], [], voice.get("start", .25)
        for i, (s, (wav, long)) in enumerate(zip(says, self.spoken)):
            t += s.get("before", 0)
            self.lines.append({"text": s["say"], "at": round(t, 3), "end": round(t + long, 3), "wav": wav})
            for w, a, b in sound.words(s["say"], wav, long):
                self.words.append({"word": w, "line": i + 1, "at": round(t + a, 3), "end": round(t + b, 3)})
            t += long + s.get("after", voice.get("pause", .35))
        self.seconds = round(float(self.raw.get("seconds") or t + voice.get("tail", 1.4)), 3)
        self.data = self.numbers()

    # ---- when
    def when(self, v, where=""):
        if isinstance(v, (int, float)) or re.fullmatch(r"\s*\d*\.?\d+\s*", str(v)):
            return float(v)
        m = re.fullmatch(r"\s*(?:(\d+):)?\s*([A-Za-z0-9']*)\s*([+-]\s*[\d.]+)?\s*", str(v))
        if not m:
            raise Wrong(f'{where}: "{v}" is not a moment. Use seconds, or a spoken word like "chair+0.3" or "4:laughing"')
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
        """[[when, value, how long the move takes], ...] in seconds and in order"""
        if not (isinstance(v, list) and v and isinstance(v[0], list)):
            return v
        out = [[round(self.when(q[0], where), 3), *q[1:]] for q in v]
        for a, b, say in zip(out, out[1:], v[1:]):
            if b[0] < a[0]:
                raise Wrong(f'{where}: the row at "{say[0]}" ({b[0]:.2f} s) comes before the row above it ({a[0]:.2f} s)')
        return out

    # ---- what
    def numbers(self):
        raw = copy.deepcopy(self.raw)
        people, scenes = raw.get("people", {}), raw.get("scenes", [])
        if not scenes:
            raise Wrong('"scenes" is empty')
        for name, p in people.items():
            for key, have in (("head", HEADS), ("nose", NOSES), ("tash", TASHES), ("hat", HATS), ("collar", COLLARS)):
                if p.get(key) and p[key] not in have:
                    raise Wrong(f'people.{name}: there is no {key} "{p[key]}". There are {", ".join(sorted(have))}')
        for i, s in enumerate(scenes):
            where = f"scenes[{i}]"
            s["at"] = round(self.when(s.get("at", 0), where), 3) if i else 0
            s["camera"] = self.rows(s.get("camera", [[0, [0, -500, 1]]]), f"{where} camera")
            if "shake" in s:
                s["shake"] = self.rows(s["shake"], f"{where} shake")
            if not s.get("stage"):
                raise Wrong(f'{where}: "stage" is empty')
            for j, o in enumerate(s["stage"]):
                at = f"{where}.stage[{j}]"
                kind = next((k for k in ("part", "who", "arm", "fx") if k in o), None)
                if not kind:
                    raise Wrong(f'{at}: needs "part", "who", "arm" or "fx"')
                have = {"part": PARTS, "fx": FX}.get(kind, set(people))
                if o[kind] not in have:
                    raise Wrong(f'{at}: there is no {kind} "{o[kind]}". There are {", ".join(sorted(have))}')
                crow = kind == "who" and people[o["who"]].get("is") == "crow"
                may = THING if kind != "who" else CROW if crow else POSE
                for k in {**o.get("keys", {}), **o.get("pose", {})}:
                    if k not in may:
                        raise Wrong(f'{at} ({o[kind]}): nothing is called "{k}". There are {", ".join(sorted(may))}')
                for k, v in o.get("keys", {}).items():
                    o["keys"][k] = self.rows(v, f"{at} ({o[kind]}) {k}")
                for k in ("from", "until"):
                    if k in o:
                        o[k] = round(self.when(o[k], at), 3)
                for q in o.get("acts", []):
                    if q[1] not in DOES or crow:
                        raise Wrong(f'{at} ({o[kind]}): cannot "{q[1]}". People can {", ".join(sorted(DOES))}; a crow only has "keys"')
                    q[0] = round(self.when(q[0], at), 3)
        if [s["at"] for s in scenes] != sorted(s["at"] for s in scenes):
            raise Wrong("scenes: they are not in order of time")
        out = {"people": people, "scenes": scenes, "captions": self.captions(), "seconds": self.seconds, "sounds": [[round(self.when(q[0], "sounds"), 3), *q[1:]] for q in raw.get("sounds", [])]}
        for q in out["sounds"]:
            if q[1] not in sound.NOISES:
                raise Wrong(f'sounds: there is no "{q[1]}". There are {", ".join(sorted(sound.NOISES))}')
        if "captionAt" in raw:
            out["captionAt"] = raw["captionAt"]
        self.judge(out)
        return out

    def captions(self):
        """Two to four words on a strip, split evenly, never across a comma or a full stop."""
        phrases, last = [], None
        for w in self.words:
            if last is None or w["line"] != last[0]["line"] or last[-1]["word"][-1] in ".,!?;:":
                last = []
                phrases.append(last)
            last.append(w)
        out = []
        for p in phrases:
            size = [len(w["word"]) for w in p]
            n = max(1, -(-(sum(size) + len(size) - 1) // 22))
            cuts = min((c for c in itertools.combinations(range(1, len(p)), min(n, len(p)) - 1)), key=lambda c: max(sum(size[a:b]) + b - a for a, b in zip((0, *c), (*c, len(p)))) + 5 * sum(plain(p[i - 1]["word"]) in WEAK for i in c))
            out += [p[a:b] for a, b in zip((0, *cuts), (*cuts, len(p)))]
        text = [re.sub(r"[,;:]+$", "", " ".join(w["word"] for w in p)) for p in out]
        return [[p[0]["at"] if i else 0, round(min(p[-1]["end"] + .5, q[0]["at"] if q else 1e9), 3), t] for i, (p, q, t) in enumerate(zip(out, [*out[1:], None], text))]

    def judge(self, out):
        """What a viewer would mind, said before anything is drawn."""
        n = len(self.words)
        if not 40 <= n <= 85:
            self.warnings.append(f"{n} spoken words: 50 to 70 carry 22 to 30 seconds best")
        if len(self.lines[0]["text"].split()) > 12:
            self.warnings.append("the first line is longer than 12 words: say the odd thing at once")
        if re.search(r"\b(follow|subscribe|like and|comment)\b", " ".join(x["text"] for x in self.lines), re.I):
            self.warnings.append("the voice asks for something: a tale just ends")
        changes = {0.}
        for s in out["scenes"]:
            changes |= {s["at"], *(r[0] for r in s["camera"])}
            for o in s["stage"]:
                changes |= {q[0] for q in o.get("acts", [])} | {r[0] for v in o.get("keys", {}).values() if isinstance(v, list) and v and isinstance(v[0], list) for r in v}
        changes = sorted(c for c in changes if 0 <= c < self.seconds)
        for a, b in zip(changes, [*changes[1:], self.seconds]):
            if b - a > 2:
                self.warnings.append(f"nothing new between {a:.1f} and {b:.1f} s: give somebody something to do")
        for s, e in zip(out["scenes"], [*(x["at"] for x in out["scenes"][1:]), self.seconds]):
            if e - s["at"] < 1.2:
                self.warnings.append(f"the scene at {s['at']:.1f} s is over after {e - s['at']:.1f} s: nobody can read it")

    def for_page(self, w, h):
        return {**self.data, "w": w, "h": h}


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
    print(f"drawing on {card}" + (" (slow: try --size 540x960)" if slow else ""), flush=True)
    return b, pg, said


async def stills(film, times, a, columns=6):
    from PIL import Image
    from playwright.async_api import async_playwright
    async with async_playwright() as p:
        b, pg, said = await page(p, film.for_page(a.w, a.h), a.cpu)
        shots = [Image.open(io.BytesIO(base64.b64decode(await pg.evaluate("t => frame(t)", t)))) for t in times]
        await b.close()
    if len(shots) == 1:
        shots[0].save(a.out, quality=93)
    else:
        columns = min(a.columns or columns, len(shots))
        w = min(a.w, a.wide // columns)
        h = round(w * a.h / a.w)
        sheet = Image.new("RGB", (w * columns, h * -(-len(shots) // columns)))
        for i, s in enumerate(shots):
            sheet.paste(s.resize((w, h), Image.LANCZOS), (i % columns * w, i // columns * h))
        sheet.save(a.out, quality=90)
    print(a.out, " ".join(f"{t:.1f}" for t in times))
    if said:
        sys.exit("Something could not be drawn: " + said[0][:900])


async def render(film, a, parts, limit):
    """Pieces of 3 seconds, each its own file, so a stopped film goes on where it was."""
    from playwright.async_api import async_playwright
    n, long = round(film.seconds * a.fps), 3 * a.fps
    todo = [i for i in range(0, n, long) if not (parts / f"{i:06d}.mp4").exists()]
    if not todo:
        return True
    t0, done = time.time(), 0
    async with async_playwright() as p:
        b, pg, said = await page(p, film.for_page(a.w, a.h), a.cpu)
        for i in todo:
            count, tmp = min(long, n - i), parts / "part.mp4"
            enc = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "image2pipe", "-framerate", str(a.fps), "-c:v", "mjpeg", "-i", "-", "-vf", "scale=out_range=tv:out_color_matrix=bt709,format=yuv420p,setparams=color_primaries=bt709:color_trc=bt709:colorspace=bt709",
                                    "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-maxrate", "18M", "-bufsize", "26M", "-g", str(a.fps), "-bf", "2", str(tmp)], stdin=subprocess.PIPE)
            for k in range(i, i + count):
                enc.stdin.write(base64.b64decode(await pg.evaluate("t => frame(t)", k / a.fps)))
            enc.stdin.close()
            if enc.wait():
                sys.exit("ffmpeg could not write the film")
            if said:
                sys.exit("Something could not be drawn: " + said[0][:900])
            tmp.rename(parts / f"{i:06d}.mp4")
            done += count
            each, left = (time.time() - t0) / done, n - i - count
            print(f"{(i + count) / a.fps:.0f} of {film.seconds:.0f} s, about {each * left / 60:.1f} min left", flush=True)
            if limit and left and time.time() - t0 + each * long > limit * 60:
                await b.close()
                return False
        await b.close()
    return True


def join(film, a, parts):
    (parts / "list.txt").write_text("".join(f"file '{p.name}'\n" for p in sorted(parts.glob("0*.mp4"))))
    sound.mix(film, parts / "sound.wav")
    gain = -14 - sound.loudness(parts / "sound.wav")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-i", str(parts / "list.txt"), "-i", str(parts / "sound.wav"), "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-af", f"volume={gain:.2f}dB,aresample=192000,alimiter=limit=0.8:level=disabled,aresample=48000",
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


def cast(film):
    """The same tale with one scene: everybody in a row, close, for a look at the faces."""
    people = [k for k, p in film.raw["people"].items() if p.get("is") != "crow"]
    stage = [{"part": "sky"}, {"part": "ground", "y": 260}, *({"who": k, "x": 420 * i, "y": 0, "face": 1, "stare": True, "pose": {"lids": 2}} for i, k in enumerate(people))]
    film.data.update(scenes=[{"at": 0, "stage": stage, "camera": [[0, [210 * (len(people) - 1), -560, .94 * 1080 / (430 * len(people) + 60)]]]}], captions=[])
    return 430 * len(people) + 60


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("tale", nargs="?")
    p.add_argument("--plan", action="store_true")
    p.add_argument("--who", action="store_true")
    p.add_argument("--stills")
    p.add_argument("--sheet")
    p.add_argument("--ready", action="store_true")
    p.add_argument("--out", default="film.mp4")
    p.add_argument("--sound", metavar="WAV", help="only the sound")
    p.add_argument("--voice", metavar="FILE", help="your own recording of all the lines in one file, with a short pause after each line")
    p.add_argument("--size", default="1080x1920")
    p.add_argument("--fps", type=int, default=30)
    p.add_argument("--wide", type=int, default=1200, help="width of a sheet")
    p.add_argument("--columns", type=int, default=0)
    p.add_argument("--minutes", type=float, default=0, help="stop drawing after about this long; run it again to go on")
    p.add_argument("--no-voice", action="store_true", help="guess the times, for a first look without a voice")
    p.add_argument("--cpu", action="store_true")
    a = p.parse_args()
    if a.ready:
        return ready()
    if not a.tale:
        p.error("which tale file?")
    a.w, a.h = map(int, a.size.split("x"))
    sound.RECORDING = a.voice
    try:
        film = Film(a.tale, speak=not a.no_voice)
        moments = [film.when(x, "--stills") for x in a.stills.split(",")] if a.stills else []
    except Wrong as e:
        sys.exit(f"WRONG: {e}")
    if a.plan:
        for x in film.lines:
            print(f"{x['at']:5.2f} to {x['end']:5.2f}  {x['text']}")
        print(f"{film.seconds:.1f} seconds, {len(film.words)} words. Strips: " + " | ".join(c[2] for c in film.data["captions"]))
        print("\n".join(f"look at: {w}" for w in film.warnings) or "Ready.")
        return None
    if a.sound:
        sound.mix(film, a.sound)
        return print(a.sound)
    if a.who:
        a.w, a.h, a.out = cast(film), 1300, a.out if a.out != "film.mp4" else "who.jpg"
        return asyncio.run(stills(film, [.5], a))
    if a.sheet or moments:
        a.out = a.sheet or (a.out if a.out != "film.mp4" else "stills.jpg")
        return asyncio.run(stills(film, moments or [min(.02 + 2 * i, film.seconds - .05) for i in range(int(film.seconds / 2) + 1)], a))
    code = b"".join(f.read_bytes() for f in sorted((HERE.parent / "assets").glob("*.js")))
    key = hashlib.sha1(json.dumps([film.data, a.size, a.fps]).encode() + code).hexdigest()[:12]
    parts = Path(a.out).resolve().parent / f".{Path(a.out).stem}-{key}"
    parts.mkdir(parents=True, exist_ok=True)
    if not asyncio.run(render(film, a, parts, a.minutes)):
        return print("not finished: run the same command again to go on")
    join(film, a, parts)
    shutil.rmtree(parts)
    return None


if __name__ == "__main__":
    main()

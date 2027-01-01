#!/usr/bin/env python3
"""blocky-story: a scene file in, a vertical 3D story with toy people out. Everything is made on this computer.

  film.py scene.json --plan                      the words with their seconds, the shots, and what a viewer would mind
  film.py scene.json --stills 0,school,end-.5    pictures of moments (seconds or spoken words)
  film.py scene.json --sheet sheet.jpg           one picture of every shot
  film.py scene.json --out film.mp4              the film with voice, captions and sound; run it again to go on where it stopped
"""
import argparse
import asyncio
import base64
import hashlib
import io
import json
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import sound                                                                                                     # noqa: E402

ASSETS = HERE.parent / "assets"
PLACES = {"hall", "ranks", "rule", "street", "school", "room", "gate"}
FX = {"steel", "sparks", "grass", "light", "slash", "ring", "shake", "flash"}
BLADES = {"long", "great", "curved", "leaf", "rake", "star", "butter"}
HAIR = {"spikes", "flame", "pony", "bob", "short", "curly", "buns", "ring", "none"}
TOPS = {"hoodie", "sweater", "jacket", "tee"}


class Wrong(Exception):
    pass


def moves():
    return set(re.findall(r"^  (\w+): (?:u|\(u, o\)) =>", (ASSETS / "moves.js").read_text(encoding="utf-8"), re.M))


def plain(w):
    return re.sub(r"[^a-z0-9]", "", w.lower())


def is_rows(v):
    return isinstance(v, list) and v and isinstance(v[0], list)


class Film:
    def __init__(self, path, speak=True, voice=None):
        self.path = Path(path)
        if not self.path.exists():
            self.path = HERE.parent / "examples" / f"{path}.json"
        if not self.path.exists():
            raise Wrong(f"there is no scene file {path}. Ready-made ones: {', '.join(sorted(p.stem for p in (HERE.parent / 'examples').glob('*.json')))}")
        self.raw = json.loads(self.path.read_text(encoding="utf-8"))
        self.says = self.raw.get("say") or []
        if not self.says:
            raise Wrong('"say" is empty: write the spoken lines first, the picture hangs on their words')
        v = dict(self.raw.get("voice", {}))
        if voice:
            v["file"] = str(Path(voice).resolve())
        self.voice = v
        self.track, self.words, long = sound.told(self.says, v, self.path.parent) if speak else (None, *sound.guessed(self.says, v))
        self.seconds = round(float(self.raw.get("seconds") or long + v.get("tail", .7)), 3)
        self.warnings = []
        self.data = self.numbers()

    def when(self, v, where="", base=0.):
        """Seconds (inside a shot: since it began), or a spoken word: "school", "school+0.3", "7:broke", "7:" (line 7 starts), "7:end", "end"."""
        if isinstance(v, (int, float)):
            return base + v
        m = re.fullmatch(r"\s*(?:(\d+):)?\s*([A-Za-z0-9']*)\s*([+-]\s*[\d.]+)?\s*", str(v))
        if not m or not str(v).strip():
            raise Wrong(f'{where}: "{v}" is not a moment. Use seconds, or a spoken word like "school+0.3" or "7:broke"')
        line, word, off = m.group(1), plain(m.group(2) or ""), float((m.group(3) or "0").replace(" ", ""))
        if word.isdigit() and not line:
            return base + float(str(v))
        if line and not 0 < int(line) <= len(self.says):
            raise Wrong(f'{where}: "{v}" asks for line {line}, there are {len(self.says)}')
        mine = [w for w in self.words if line and w["line"] == int(line)]
        if line and word in ("", "end"):
            return (mine[-1]["end"] if word else mine[0]["at"]) + off
        if word == "end":
            return self.seconds + off
        if not word:
            return base + off
        hits = [w for w in (mine or self.words) if plain(w["word"]) == word]
        if not hits:
            raise Wrong(f'{where}: the voice never says "{word}"' + (f" in line {line}" if line else ""))
        if len({w["line"] for w in hits}) > 1:
            raise Wrong(f'{where}: "{word}" is said in lines {", ".join(str(n) for n in sorted({w["line"] for w in hits}))}; write "{hits[0]["line"]}:{word}"')
        return hits[0]["at"] + off

    def rows(self, v, where, base):
        if not is_rows(v):
            return v
        out = [[round(self.when(q[0], where, base), 3), *q[1:]] for q in v]
        for a, b in zip(out, out[1:]):
            if b[0] < a[0]:
                raise Wrong(f"{where}: the rows are not in order of time ({b[0]:.2f} s after {a[0]:.2f} s)")
        return out

    def numbers(self):
        raw = json.loads(json.dumps(self.raw))
        people, swords, can = raw.get("people", {}), raw.get("swords", {}), moves()
        for k, c in people.items():
            if c.get("style", "spikes") not in HAIR:
                raise Wrong(f'people.{k}: no hair "{c["style"]}". There is {", ".join(sorted(HAIR))}')
            if c.get("top", "hoodie") not in TOPS:
                raise Wrong(f'people.{k}: nobody sews "{c["top"]}". There is {", ".join(sorted(TOPS))}')
        for k, c in swords.items():
            if c.get("blade", "long") not in BLADES:
                raise Wrong(f'swords.{k}: no blade "{c["blade"]}". There is {", ".join(sorted(BLADES))}')
        shots = raw.get("shots") or []
        if not shots:
            raise Wrong('"shots" is empty')
        for i, s in enumerate(shots):
            where = f"shot {i + 1}"
            if s.get("place") not in PLACES:
                raise Wrong(f'{where}: there is no place "{s.get("place")}". There is {", ".join(sorted(PLACES))}')
            s["at"] = 0. if i == 0 else round(self.when(s["at"], where), 3)
        for i, s in enumerate(shots):
            where, a = f"shot {i + 1}", s["at"]
            s["end"] = shots[i + 1]["at"] if i + 1 < len(shots) else self.seconds
            if s["end"] <= a:
                raise Wrong(f"{where} starts at {a:.2f} s, but the next one at {s['end']:.2f} s")
            cam = []
            for q in s.get("cam") or []:
                t, eye, to, fov, roll = [*q, *[40, 0][len(q) - 3:]]
                cam.append([round(self.when(t, f"{where} cam", a), 3), [*eye, *to, fov, roll]])
            if not cam:
                raise Wrong(f'{where}: "cam" is missing: [[0, [x, y, z], [x, y, z], fov, roll], ...]')
            s["cam"] = cam
            for c in s.setdefault("cast", []):
                if c.get("who") not in people:
                    raise Wrong(f'{where}: nobody is called "{c.get("who")}"')
                do = c.get("do", "stand")
                c["do"] = [[a, do]] if isinstance(do, str) else [[round(self.when(q[0], f"{where} {c['who']}", a), 3), *q[1:]] for q in do]
                for q in c["do"]:
                    if q[1] not in can:
                        raise Wrong(f'{where}: nobody can "{q[1]}". They can {", ".join(sorted(can))}')
                c["at"], c["face"] = self.rows(c.get("at", [0, 0]), where, a), self.rows(c.get("face", 0), where, a)
                for n in (c.get("hold") or {}).values():
                    if n not in swords:
                        raise Wrong(f'{where}: there is no sword "{n}"')
            for d in s.get("lay") or []:
                if d.get("sword") not in swords:
                    raise Wrong(f'{where}: there is no sword "{d.get("sword")}"')
                if "rise" in d:
                    d["rise"] = self.rows(d["rise"], where, a)
            for f in s.setdefault("fx", []):
                if f.get("do") not in FX:
                    raise Wrong(f'{where}: there is no effect "{f.get("do")}". There is {", ".join(sorted(FX))}')
                f["at"] = round(self.when(f.get("at", 0), where, a), 3)
            for k, v in (s.get("set") or {}).items():
                s["set"][k] = self.rows(v, f"{where} set.{k}", a)
            for k in ("beast", "pet"):
                for n, v in list((s.get(k) or {}).items()):
                    s[k][n] = round(self.when(v, where, a), 3) if n in ("burst", "hop") else self.rows(v, where, a) if n != "look" else v
            if "lamp" in s:
                s["lamp"]["by"] = self.rows(s["lamp"].get("by", 10), where, a)
            for q in s.get("more") or []:
                q["by"] = self.rows(q.get("by", 10), where, a)
            if isinstance(s.get("broken"), (int, float, str)) and not isinstance(s.get("broken"), bool):
                s["broken"] = round(self.when(s["broken"], where, a), 3)
        out = {k: raw[k] for k in ("beast", "pet", "glow", "captionAt") if k in raw} | {"people": people, "swords": swords, "shots": shots, "captions": self.captions(), "seconds": self.seconds}
        self.judge(out)
        return out

    def captions(self):
        """One word at a time, two when both are tiny. Words in "red" are red."""
        red, out = {plain(w) for w in self.raw.get("red", [])}, []
        for i, w in enumerate(self.words):
            text, shut = re.sub(r"[.,!?;:]+$", "", w["word"]), bool(re.search(r"[.,!?;:]$", w["word"]))
            last = out[-1] if out else None
            if last and not last["shut"] and last["n"] == 1 and w["line"] == last["line"] and (len(last["text"]) + len(text) <= 5 or w["at"] - last["at"] < .16) and len(last["text"]) + len(text) < 10:
                last.update(text=f'{last["text"]} {text}', end=w["end"], n=2, shut=shut, red=last["red"] or plain(text) in red)
            else:
                out.append({"text": text, "at": w["at"], "end": w["end"], "n": 1, "line": w["line"], "shut": shut, "red": plain(text) in red})
        return [[0 if i == 0 else round(c["at"] - .04, 3), round(min(c["end"] + .30, n["at"] - .04 if n else 1e9), 3), c["text"], *(["#ff3b2f"] if c["red"] else [])] for i, (c, n) in enumerate(zip(out, [*out[1:], None]))]

    def judge(self, out):
        say, shots = self.warnings.append, out["shots"]
        if len(self.says[0].split()) > 12:
            say("the first line is longer than 12 words: say the strange thing at once")
        for i, s in enumerate(shots):
            d = s["end"] - s["at"]
            if d > 3.2 and len(s["cam"]) < 3:
                say(f"shot {i + 1} lasts {d:.1f} s: cut it, or give the camera a third row")
            if d < .55:
                say(f"shot {i + 1} is over after {d:.1f} s: nobody can read it")
        if len(shots) > 3 and len({s["place"] for s in shots}) < 3:
            say("fewer than 3 places: a story like this travels")
        if self.seconds > 60:
            say(f"{self.seconds:.0f} seconds: 20 to 50 hold better")


# ---- drawing

async def page(p, data, cpu):
    from browser import chrome
    b, card, slow = await chrome(p, cpu)
    pg = await b.new_page(viewport={"width": 600, "height": 600})
    pg.set_default_timeout(900000)
    said = []
    pg.on("pageerror", lambda e: said.append(str(e)))
    pg.on("console", lambda m: said.append(m.text) if m.type == "error" else None)
    await pg.goto((ASSETS / "page.html").as_uri())
    try:
        await pg.wait_for_function("window.loaded === true", timeout=30000)
        await pg.evaluate("f => start(f)", data)
    except Exception as e:
        sys.exit(f"The film could not start: {said[0][:1500] if said else str(e)[:1500]}")
    print(f"drawing on {card}" + (" (slow: try --size 540x960 --samples 6)" if slow else ""), flush=True)
    return b, pg, said


def undrawn(said):
    if not said:
        return None
    lines = [x.strip() for x in "\n".join(said).splitlines() if "ERROR:" in x]
    return "Something could not be drawn: " + " | ".join(lines[:3] or [said[0][:600]])


async def stills(data, times, a):
    from PIL import Image
    from playwright.async_api import async_playwright
    async with async_playwright() as p:
        b, pg, said = await page(p, data, a.cpu)
        shots = []
        for t in times:
            try:
                shots.append(Image.open(io.BytesIO(base64.b64decode(await pg.evaluate("t => frame(t)", t)))))
            except Exception as e:
                sys.exit(f"at {t:.2f} s: {str(e)[:900]}")
        await b.close()
    n = min(a.columns, len(shots))
    w = a.w if len(shots) == 1 else min(a.w, a.wide // n)
    h = round(w * a.h / a.w)
    sheet = Image.new("RGB", (w * n, h * -(-len(shots) // n)))
    for i, s in enumerate(shots):
        sheet.paste(s.resize((w, h), Image.LANCZOS), (i % n * w, i // n * h))
    sheet.save(a.out, quality=92)
    print(a.out, " ".join(f"{t:.1f}" for t in times))
    if undrawn(said):
        sys.exit(undrawn(said))


async def render(film, data, a, parts, limit):
    """Pieces of 3 seconds, each its own file, so a stopped film goes on where it was."""
    from playwright.async_api import async_playwright
    n, long = round(film.seconds * a.fps), 3 * a.fps
    todo = [i for i in range(0, n, long) if not (parts / f"{i:06d}.mp4").exists()]
    if not todo:
        return True
    t0, done = time.time(), 0
    async with async_playwright() as p:
        b, pg, said = await page(p, data, a.cpu)
        for i in todo:
            count, tmp = min(long, n - i), parts / "part.mp4"
            enc = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "image2pipe", "-framerate", str(a.fps), "-c:v", "mjpeg", "-i", "-", "-vf", "scale=out_range=tv:out_color_matrix=bt709,format=yuv420p,setparams=color_primaries=bt709:color_trc=bt709:colorspace=bt709:range=tv",
                                    "-c:v", "libx264", "-preset", "medium", "-crf", "17", "-maxrate", "18M", "-bufsize", "28M", "-g", str(a.fps), "-bf", "2", str(tmp)], stdin=subprocess.PIPE)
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
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-i", str(parts / "list.txt"), "-i", str(parts / "sound.wav"), "-map", "0:v", "-map", "1:a", "-c:v", "copy",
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
    print(json.dumps({"ready": all(v for k, v in have.items() if k not in ("exact word times", "voice")), **have}, indent=1))


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("scene", nargs="?")
    p.add_argument("--plan", action="store_true")
    p.add_argument("--stills")
    p.add_argument("--sheet")
    p.add_argument("--ready", action="store_true")
    p.add_argument("--out", default="film.mp4")
    p.add_argument("--voice", metavar="FILE", help="any recording of the whole story, instead of the voice on this computer")
    p.add_argument("--sound", metavar="WAV", help="only the sound")
    p.add_argument("--size", default="1080x1920")
    p.add_argument("--fps", type=int, default=30)
    p.add_argument("--samples", type=int, default=16, help="light samples in each picture: 6 is a sketch, 16 is clean")
    p.add_argument("--columns", type=int, default=6)
    p.add_argument("--wide", type=int, default=1800, help="width of a sheet")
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
        film = Film(a.scene, speak=not a.no_voice, voice=a.voice)
        moments = [min(max(0, film.when(x if not re.fullmatch(r"[\d.]+", x) else float(x), "--stills")), film.seconds - .02) for x in a.stills.split(",")] if a.stills else []
    except Wrong as e:
        sys.exit(f"WRONG: {e}")
    data = {**film.data, "w": a.w, "h": a.h, "samples": a.samples}
    if a.plan:
        for i, s in enumerate(film.data["shots"], 1):
            heard = " ".join(w["word"] for w in film.words if s["at"] - .05 <= w["at"] < s["end"] - .05)
            print(f"{i:2d}  {s['at']:5.2f} to {s['end']:5.2f}  {s['place']:7s} {heard}")
        print(f"{film.seconds:.1f} seconds, {len(film.words)} words, {60 * len(film.words) / film.words[-1]['end']:.0f} a minute, {len(film.data['shots'])} shots")
        print("\n".join(f"look at: {w}" for w in film.warnings) or "Ready.")
        return None
    if a.sound:
        sound.mix(film, a.sound)
        return print(a.sound)
    if a.sheet or moments:
        a.out = a.sheet or (a.out if a.out != "film.mp4" else "stills.jpg")
        return asyncio.run(stills(data, moments or [s["at"] + .55 * (s["end"] - s["at"]) for s in film.data["shots"]], a))
    code = b"".join(f.read_bytes() for f in sorted(ASSETS.glob("*.js")))
    key = hashlib.sha1(json.dumps([film.data, a.size, a.fps, a.samples]).encode() + code).hexdigest()[:12]
    parts = Path(a.out).resolve().parent / f".{Path(a.out).stem}-{key}"
    parts.mkdir(parents=True, exist_ok=True)
    if not asyncio.run(render(film, data, a, parts, a.minutes)):
        return print("not finished: run the same command again to go on")
    join(film, a, parts)
    shutil.rmtree(parts)
    return None


if __name__ == "__main__":
    main()

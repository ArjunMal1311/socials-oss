#!/usr/bin/env python3
"""Films a flight through a place that is drawn by code. No footage, nothing downloaded.

  fly.py dive                              a shot from shots/, or the path of your own .json
  fly.py my-shot.json --check              is the path free of rock, how fast is it?
  fly.py my-shot.json --sheet look.jpg     twelve moments of the shot in one picture
  fly.py my-shot.json --out film.mp4 --size 1920x1080 --start 2 --seconds 6
  fly.py --list                            every place and every shot

Needs ffmpeg, Playwright and a graphics card. `uv run --no-project --with playwright --with numpy --with scipy python fly.py ...` brings the rest.
"""
import argparse
import asyncio
import base64
import itertools
import json
import os
import re
import subprocess
import sys
import tempfile
import time
from contextlib import asynccontextmanager
from pathlib import Path

HERE = Path(__file__).resolve().parent
PLACES, SHOTS = HERE.parent / "places", HERE.parent / "shots"
HOLDERS = ("drone", "hand", "boat", "rail")


# ---- places and shots

def read_place(name):
    """A name from places/ or the path of a .glsl file -> {name, code, by, middle, sun, top}"""
    path = Path(name) if str(name).endswith(".glsl") else PLACES / f"{name}.glsl"
    if not path.is_file():
        sys.exit(f"There is no place called {name}. There are: {', '.join(sorted(p.stem for p in PLACES.glob('*.glsl')))}. A place of your own is a .glsl file.")
    code = path.read_text(encoding="utf-8")
    head = dict(re.findall(r"^// (\w+): *(.+?) *$", code, re.MULTILINE))
    try:
        middle = [[float(v) for v in wave.split()] for wave in head.get("middle", "").split(",") if wave.strip()]
        sun, top = [float(v) for v in head["sun"].split()], float(head["top"])
        if len(sun) != 3 or any(len(w) != 3 for w in middle):
            raise ValueError
    except (KeyError, ValueError):
        sys.exit(f"{path.name}: the first lines need  // sun: x y z  and  // top: metres,  and  // middle:  is a list of waves, each with three numbers")
    words = set(re.findall(r"\w+", code))
    missing = [w for w in ("map", "ground", "sky", "daylight", "SUNLIGHT", "SKYLIGHT", "GLOW", "HAZE", "HAZE_SUN", "BEAMS") if w not in words]
    missing += [w for w in ("DEEP", "SHALLOW", "FOAM") if "#define WATER" in code and w not in words]
    if missing:
        sys.exit(f"{path.name}: this place still needs {', '.join(missing)}. places/canyon.glsl shows how.")
    return {"name": path.stem, "code": code, "by": head.get("by", ""), "middle": middle, "sun": sun, "top": top}


def read_shot(name):
    """A name from shots/ or the path of a .json file -> the shot, checked"""
    path = Path(name) if str(name).endswith(".json") else SHOTS / f"{name}.json"
    if not path.is_file():
        sys.exit(f"There is no shot called {name}. There are: {', '.join(sorted(p.stem for p in SHOTS.glob('*.json')))}. A shot of your own is a .json file.")
    try:
        shot = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as e:
        sys.exit(f"{path.name}, line {e.lineno}: {e.msg}")
    for key, width in (("path", 4), ("look", 3), ("bank", 2)):
        rows = shot.get(key)
        if rows is None and key != "path":
            continue
        if not isinstance(rows, list) or len(rows) < 2 or any(not isinstance(r, list) or len(r) != width for r in rows):
            sys.exit(f"{path.name}: \"{key}\" needs at least two rows of {width} numbers")
        if any(b[0] <= a[0] for a, b in itertools.pairwise(rows)):
            sys.exit(f"{path.name}: the seconds in \"{key}\" must go up from row to row")
    if shot.get("holder", "drone") not in HOLDERS:
        sys.exit(f"{path.name}: \"holder\" is one of {', '.join(HOLDERS)}")
    if shot.get("above", "ground") != "ground":
        sys.exit(f"{path.name}: \"above\" can only be \"ground\". Leave it out to count heights from zero")
    shot["name"], shot["seconds"] = path.stem, shot["path"][-1][0] - max(0, shot["path"][0][0])
    return shot


def size_of(text):
    m = re.fullmatch(r"(\d{2,4})x(\d{2,4})", text)
    if not m:
        raise argparse.ArgumentTypeError("a size looks like 1080x1920")
    return [int(v) // 2 * 2 for v in m.groups()]


# ---- browser

def ways(cpu=False):
    """How to start the browser, fastest first. The last way draws on the processor: works everywhere, but takes minutes for one picture."""
    if cpu:
        pass
    elif sys.platform == "darwin":
        yield ["--use-angle=metal"], {}
    elif sys.platform == "win32":
        yield ["--use-angle=d3d11"], {}
    else:
        nvidia = "/usr/share/glvnd/egl_vendor.d/10_nvidia.json"
        if Path(nvidia).exists():
            yield ["--use-angle=gl-egl"], {"__EGL_VENDOR_LIBRARY_FILENAMES": nvidia, "__NV_PRIME_RENDER_OFFLOAD": "1", "__GLX_VENDOR_LIBRARY_NAME": "nvidia"}
        yield ["--use-angle=gl-egl"], {}
    yield ["--use-angle=swiftshader", "--enable-unsafe-swiftshader"], {}


@asynccontextmanager
async def flying(shot, place, size, pages=2, cpu=False):
    """Opens the page that draws. Gives a list of functions, one for each tab: call(name, argument)."""
    try:
        from playwright.async_api import Error, async_playwright
    except ImportError:
        sys.exit("Playwright is missing. Run: python3 -m pip install playwright")
    setup = {"kit": (HERE / "kit.glsl").read_text(encoding="utf-8"), "film": (HERE / "film.glsl").read_text(encoding="utf-8"), "place": place, "shot": shot, "size": size}
    async with async_playwright() as p:
        async def tab(b):
            page = await b.new_page()
            page.set_default_timeout(900_000)
            await page.goto((HERE / "page.html").as_uri())
            card = await page.evaluate("(x) => start(x)", setup)
            return (lambda name, arg=None: page.evaluate(f"(x) => {name}(x)", arg)), card

        problem = ""
        for flags, env in ways(cpu):
            flags, b = ["--force-color-profile=srgb", "--ignore-gpu-blocklist", "--enable-gpu", *flags], None
            try:
                try:
                    b = await p.chromium.launch(channel="chrome", args=flags, env={**os.environ, **env})
                except Error:
                    b = await p.chromium.launch(args=flags, env={**os.environ, **env})
                call, card = await tab(b)
            except Error as e:
                problem = str(e)
                if b:
                    await b.close()
                broken = re.search(r"Error: ([\w.-]+): (ERROR: \S+ .+)", problem, re.DOTALL)
                if broken:
                    where = re.sub(r"ERROR: \d+:(\d+):", r"line \1:", broken[2].split("\n    at ")[0]).strip("\0 \n")
                    sys.exit(f"{broken[1]} has a mistake:\n{where}")
                continue
            slow = bool(re.search("swiftshader|llvmpipe|software", card, re.IGNORECASE))
            if slow and "--use-angle=swiftshader" not in flags:
                await b.close()
                continue
            print("no graphics card found, so this is slow. Try --size 540x960 --samples 4" if slow else f"drawing on {card}", flush=True)
            try:
                yield [call] + [(await tab(b))[0] for _ in range(0 if slow else pages - 1)]
            except Error as e:
                if "stopped drawing" not in str(e):
                    raise
                sys.exit("The graphics card stopped drawing. Close other heavy programs, or try a smaller --size and fewer --samples.")
            finally:
                await b.close()
            return
        sys.exit("No browser could draw this. Install Google Chrome, or run: python3 -m playwright install chromium\n" + problem[:600])


# ---- the jobs

def film_writer(out, crf, sound):
    """ffmpeg, waiting for pictures one after the other."""
    extra = ["-i", str(sound), "-map", "0:v", "-map", "1:a", "-c:a", "aac", "-b:a", "192k"] if sound else []
    return subprocess.Popen(
        ["ffmpeg", "-v", "error", "-y", "-f", "image2pipe", "-framerate", "30", "-c:v", "mjpeg", "-i", "-", *extra,
         "-vf", "scale=out_range=tv:out_color_matrix=bt709,format=yuv420p,setparams=color_primaries=bt709:color_trc=bt709:colorspace=bt709",
         "-c:v", "libx264", "-preset", "medium", "-crf", str(crf), "-maxrate", "30M", "-bufsize", "45M",
         "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709", "-movflags", "+faststart", str(out)], stdin=subprocess.PIPE)


def side_by_side(folder, picture, n, columns):
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", f"{folder}/%d.jpg", "-vf", f"scale={1800 // columns}:-2,tile={columns}x{-(-n // columns)}:padding=6",
                    "-frames:v", "1", "-q:v", "3", picture], check=True)


def make_sound(shot, place, rows, start, seconds, folder):
    """Motors, wind and water that follow the flight. Without numpy and scipy the film stays silent."""
    try:
        sys.path.insert(0, str(HERE))
        from sound import write
    except ImportError:
        print("no sound: it needs numpy and scipy", file=sys.stderr)
        return None
    return write(rows, shot.get("holder", "drone"), start, seconds, Path(folder) / "sound.wav", "#define WATER" in place["code"])


async def film(a, shot, place):
    first = max(0, shot["path"][0][0]) + a.start
    seconds = min(a.seconds or shot["seconds"], shot["seconds"] - a.start)
    n, out = int(seconds * 30), Path(a.out or f"{shot['name']}.mp4")
    if n < 1:
        sys.exit(f"The shot is {shot['seconds']:.1f} seconds long, there is nothing after {a.start}")
    with tempfile.TemporaryDirectory(prefix="fly-") as tmp:
        async with flying(shot, place, a.size, cpu=a.cpu) as calls:
            eye = await calls[0]("light")
            for call in calls:
                await call("setLight", eye)
            sound = None if a.silent else await asyncio.to_thread(make_sound, shot, place, await calls[0]("motion"), first, n / 30, tmp)
            encoder, done, written, t0 = film_writer(out, a.crf, sound), {}, 0, time.time()

            async def work(k):
                for i in range(k, n, len(calls)):
                    while i > written + 30:             # don't run far ahead of ffmpeg
                        await asyncio.sleep(.02)
                    done[i] = await calls[k]("frame", {"t": first + i / 30, "samples": a.samples})

            async def write():
                nonlocal written
                while written < n:
                    if written not in done:
                        await asyncio.sleep(.005)
                        continue
                    await asyncio.to_thread(encoder.stdin.write, base64.b64decode(done.pop(written)))
                    written += 1
                    if written % max(1, n // 5) == 0 and written < n:
                        print(f"{written} of {n} frames, {(time.time() - t0) / written * (n - written):.0f} s left", flush=True)
            await asyncio.gather(write(), *[work(k) for k in range(len(calls))])
            encoder.stdin.close()
        if encoder.wait():
            sys.exit("ffmpeg could not write the film")
    print(f"{out}  ({n / 30:.1f} s, {time.time() - t0:.0f} s to draw)")


async def sheet(a, shot, place):
    first, moments = max(0, shot["path"][0][0]), a.at or [shot["seconds"] * (i + .5) / 12 for i in range(12)]
    w, h = a.size
    with tempfile.TemporaryDirectory(prefix="fly-") as tmp:
        async with flying(shot, place, [w // 2 // 2 * 2, h // 2 // 2 * 2], 1, a.cpu) as (call,):
            await call("setLight", await call("light"))
            for i, t in enumerate(moments):
                Path(tmp, f"{i}.jpg").write_bytes(base64.b64decode(await call("frame", {"t": first + t, "samples": a.samples})))
        await asyncio.to_thread(side_by_side, tmp, a.sheet, len(moments), min(len(moments), 6 if h > w else 3))
    print(f"{a.sheet}  at {', '.join(f'{t:.1f}' for t in moments)} s")


def report(shot, rows):
    """What is wrong with a flight, in words. rows: seconds, speed, height, metres to the nearest thing, effort, lean"""
    fast, near, flat = max(rows, key=lambda r: r[1]), min(rows, key=lambda r: r[3]), 1.6 if shot.get("holder", "drone") == "drone" else .4
    lines = [f"{shot['seconds']:.1f} s long, up to {fast[1]:.0f} m/s ({fast[1] * 3.6:.0f} km/h) at {fast[0]:.1f} s, leans up to {max(abs(r[5]) for r in rows) * 57.3:.0f} degrees",
             f"closest to something solid: {near[3]:.1f} m at {near[0]:.1f} s"]
    fix, hit = [], [r for r in rows if r[3] < flat]
    while hit:
        end = next((i for i in range(1, len(hit)) if hit[i][0] - hit[i - 1][0] > .3), len(hit))
        part, hit = hit[:end], hit[end:]
        worst = min(part, key=lambda r: r[3])
        fix.append(f"from {part[0][0]:.1f} to {part[-1][0]:.1f} s it is {'inside the rock' if worst[3] < .1 else f'only {worst[3]:.1f} m from the rock'}: go higher, or closer to the middle")
    if fast[1] > 105:
        fix.append(f"{fast[1]:.0f} m/s at {fast[0]:.1f} s looks like a game: give that part more seconds")
    return lines, fix


async def check(a, shot, place):
    async with flying(shot, place, [64, 112], 1, a.cpu) as (call,):
        lines, fix = report(shot, await call("motion"))
    print("\n".join(lines))
    print("Not ready yet:\n" + "\n".join(f"  - {f}" for f in fix) if fix else "Ready.")
    return bool(fix)


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("shot", nargs="?", help="a name from shots/ or your own .json")
    p.add_argument("--out", help="the film to write")
    p.add_argument("--size", type=size_of, default=[1080, 1920], help="1080x1920, 1920x1080, 1080x1080 ...")
    p.add_argument("--start", type=float, default=0, help="begin at this second of the shot")
    p.add_argument("--seconds", type=float, default=0, help="how much of the shot")
    p.add_argument("--samples", type=int, default=10, help="pictures added up for one frame: more is smoother")
    p.add_argument("--crf", type=int, default=21, help="quality: lower is better and bigger")
    p.add_argument("--silent", action="store_true", help="no motors, wind and water")
    p.add_argument("--sheet", help="one picture with twelve moments")
    p.add_argument("--at", type=lambda s: [float(v) for v in s.split(",")], help="the moments for --sheet, in seconds")
    p.add_argument("--check", action="store_true", help="does the path stay clear of the rock?")
    p.add_argument("--cpu", action="store_true", help="draw without a graphics card")
    p.add_argument("--list", action="store_true", help="every place and every shot")
    a = p.parse_args()
    if a.list:
        for f in sorted(PLACES.glob("*.glsl")):
            place = read_place(f.stem)
            print(f"place  {f.stem:<14} {re.sub('^// [^ ]+ - ', '', place['code'].splitlines()[0])}  (by {place['by']})")
        for f in sorted(SHOTS.glob("*.json")):
            shot = read_shot(f.stem)
            print(f"shot   {f.stem:<14} {shot.get('about', '')}  ({shot.get('holder', 'drone')}, {shot['seconds']:.0f} s)")
        return
    if not a.shot:
        p.error("which shot? fly.py --list shows them")
    shot = read_shot(a.shot)
    beside = Path(a.shot).parent / str(shot.get("place", ""))
    place = read_place(str(beside) if str(beside).endswith(".glsl") and beside.is_file() else shot.get("place", "canyon"))
    if a.check:
        sys.exit(asyncio.run(check(a, shot, place)))
    asyncio.run(sheet(a, shot, place) if a.sheet else film(a, shot, place))


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""Redraw a clip in another look, frame by frame, on your own computer.

    python3 restyle.py clip.mp4 oil                    one look
    python3 restyle.py clip.mp4 all --names            every look, one after the other, with its name on top
    python3 restyle.py clip.mp4 all --wall             every look side by side
    python3 restyle.py clip.mp4 --sheet looks.jpg      one picture with every look, to choose from
    python3 restyle.py cat my-look.glsl                your own look on the shared cat
    python3 restyle.py --check my-look.glsl            is it ready for the repo?
    python3 restyle.py --list                          the looks and who made them

Needs Python 3.9+, ffmpeg, Playwright (python3 -m pip install playwright) and Google Chrome or its own Chromium.
"""
import argparse
import asyncio
import base64
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from contextlib import asynccontextmanager
from pathlib import Path

HERE = Path(__file__).resolve().parent
LOOKS = HERE.parent / "looks"
EXAMPLES = HERE.parent / "examples"          # finished looks to learn from; not on the wall
CAT = HERE.parent / "cat" / "cat.mp4"
NUMBERS = ("number", "redraw", "poses", "relief", "glow", "grain")


# ---- looks

def read_look(name):
    """A name from looks/ or examples/, or the path of a .glsl file -> (name, {code, by, number, redraw, poses, relief, glow, grain})."""
    path = Path(name) if name.endswith(".glsl") else LOOKS / f"{name}.glsl"
    if not path.is_file() and not name.endswith(".glsl"):
        path = EXAMPLES / f"{name}.glsl"
    if not path.is_file():
        sys.exit(f"There is no look called {name}. There are: {', '.join(all_looks())}. A look of your own is a .glsl file.")
    code = path.read_text(encoding="utf-8")
    head = dict(re.findall(r"^// (\w+): *(.+?) *$", code, re.MULTILINE))
    look = {"code": code, "by": head.get("by", "")}
    for key in NUMBERS:
        try:
            look[key] = float(head.get(key, 0))
        except ValueError:
            sys.exit(f"{path.name}: the line '// {key}: {head[key]}' needs a number")
    if "vec3 look(" not in code:
        sys.exit(f"{path.name}: a look needs the function  vec3 look(vec2 p)")
    return path.stem, look


def all_looks():
    found = [read_look(p.stem) for p in LOOKS.glob("*.glsl")]
    return [name for name, look in sorted(found, key=lambda x: (x[1]["number"] or 1e9, x[0]))]


# ---- clip

def probe(clip):
    r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-of", "default=nw=1",
                        "-show_entries", "stream=width,height,avg_frame_rate,color_space,color_transfer:format=duration", str(clip)],
                       capture_output=True, text=True, check=False)
    info = dict(line.split("=", 1) for line in r.stdout.splitlines() if "=" in line)
    if "width" not in info:
        sys.exit(f"{clip} is not a video that ffmpeg can read")
    a, b = (info["avg_frame_rate"].split("/") + ["1"])[:2]
    fps = float(a) / float(b or 1) if float(b or 1) else 30
    while fps > 31:
        fps /= 2
    return {"fps": round(fps, 3) or 30, "seconds": float(info.get("duration") or 0), "small": min(int(info["width"]), int(info["height"])) < 720,
            "space": info.get("color_space", "unknown"), "transfer": info.get("color_transfer", "unknown")}


def colours(info):
    """The filter that turns the clip's colours into the ones a picture file has. HDR phone clips need their light brought down."""
    if info["transfer"] in ("arib-std-b67", "smpte2084"):
        if " zscale " in subprocess.run(["ffmpeg", "-hide_banner", "-filters"], capture_output=True, text=True, check=False).stdout:
            return (f"zscale=min=bt2020nc:tin={info['transfer']}:pin=bt2020:rin=tv:t=linear:npl=203,format=gbrpf32le,zscale=p=bt709,"
                    "tonemap=mobius:param=0.8:desat=0,zscale=t=bt709:m=bt709:r=tv,format=yuv420p,sidedata=mode=delete,"), "bt709"
        print("note: this is an HDR clip and your ffmpeg has no zscale filter, so colours will look washed out", file=sys.stderr)
    known = {"bt709": "bt709", "smpte170m": "smpte170m", "bt470bg": "bt470", "bt2020nc": "bt2020"}
    return "", known.get(info["space"], "smpte170m" if info["small"] else "bt709")


def unpack(clip, folder, start=0.0, seconds=0.0, size=1080, one=False):
    info = probe(clip)
    before, matrix = colours(info)
    scale = (f"scale=w='if(lt(iw,ih),{size},-2)':h='if(lt(iw,ih),-2,{size})':flags=lanczos:"
             f"in_color_matrix={matrix}:out_color_matrix=smpte170m:out_range=pc")
    cmd = ["ffmpeg", "-v", "error", "-y", "-ss", str(start), "-i", str(clip)]
    cmd += ["-frames:v", "1"] if one else ["-t", str(seconds)] if seconds else []
    cmd += ["-vf", f"{before}{'' if one else 'fps=' + str(info['fps']) + ','}{scale},format=yuvj444p", "-q:v", "2", f"{folder}/%06d.jpg"]
    if subprocess.run(cmd, check=False).returncode:
        sys.exit(f"ffmpeg could not read {clip}")
    frames = sorted(Path(folder).glob("*.jpg"))
    if not frames:
        sys.exit(f"nothing to draw: is {clip} shorter than {start} seconds?")
    return frames, info


# ---- browser

def ways(cpu=False):
    """How to start the browser, fastest first. The last way draws on the processor and works everywhere."""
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
async def drawing(looks, stills, pages=3, cpu=False):
    """Opens the page that draws, in as many tabs as help. Gives a list of functions: call(name, argument)."""
    try:
        from playwright.async_api import Error, async_playwright
    except ImportError:
        sys.exit("Playwright is missing. Run: python3 -m pip install playwright")
    setup = {"kit": (HERE / "kit.glsl").read_text(encoding="utf-8"), "looks": looks, "stills": [Path(s).as_uri() for s in stills]}
    async with async_playwright() as p:
        async def browser(flags, env):
            flags = ["--allow-file-access-from-files", "--force-color-profile=srgb", "--ignore-gpu-blocklist", "--enable-gpu", *flags]
            try:
                return await p.chromium.launch(channel="chrome", args=flags, env={**os.environ, **env})
            except Error:
                return await p.chromium.launch(args=flags, env={**os.environ, **env})

        async def tab(b):
            page = await b.new_page()
            page.set_default_timeout(300_000)
            await page.goto((HERE / "page.html").as_uri())
            card = await page.evaluate("(x) => start(x)", setup)
            return (lambda name, arg: page.evaluate(f"(x) => {name}(x)", arg)), card

        problem = ""
        for flags, env in ways(cpu):
            b = None
            try:
                b = await browser(flags, env)
                call, card = await tab(b)
            except Error as e:
                problem = str(e)
                if b:
                    await b.close()
                broken = re.search(r"Error: ([\w-]+): (ERROR: \S+ .+)", problem, re.DOTALL)
                if broken and broken[1] in looks:
                    where = re.sub(r"ERROR: \d+:(\d+):", r"line \1:", broken[2].split("\n    at ")[0]).strip()
                    sys.exit(f"The look {broken[1]} has a mistake:\n{where}")
                continue
            slow = bool(re.search("swiftshader|llvmpipe|software", card, re.IGNORECASE))
            if slow and flags[0] != "--use-angle=swiftshader":
                await b.close()
                continue
            print(f"drawing on {'the processor, which is slow (no graphics card used)' if slow else card}", flush=True)
            browsers, calls = [b], [call]
            for _ in range(min(pages, max(1, (os.cpu_count() or 4) // 6)) - 1 if slow else pages - 1):
                if slow:      # tabs share one drawing process, so on the processor each needs a browser of its own
                    browsers.append(await browser(flags, env))
                calls.append((await tab(browsers[-1]))[0])
            try:
                yield calls
            finally:
                for b in browsers:
                    await b.close()
            return
        sys.exit("No browser could draw this. Install Google Chrome, or run: python3 -m playwright install chromium\n" + problem[:600])


# ---- the jobs

def film_writer(out, fps, crf, sound):
    """ffmpeg, waiting for pictures one after the other."""
    return subprocess.Popen(
        ["ffmpeg", "-v", "error", "-y", "-f", "image2pipe", "-framerate", str(fps), "-c:v", "mjpeg", "-i", "-", *sound,
         "-vf", "scale=out_range=tv:out_color_matrix=bt709,format=yuv420p", "-c:v", "libx264", "-preset", "medium", "-crf", str(crf),
         "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709", "-movflags", "+faststart", str(out)], stdin=subprocess.PIPE)


def side_by_side(folder, picture):
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", f"{folder}/c%d.jpg", "-vf", "scale=480:-2,tile=4x1:padding=6",
                    "-frames:v", "1", "-q:v", "3", picture], check=True)

async def film(a, looks):
    names = list(looks)
    with tempfile.TemporaryDirectory(prefix="restyle-") as tmp:
        frames, info = unpack(a.clip, tmp, a.start, a.seconds, a.size)
        n, fps = len(frames), info["fps"]
        each = a.every * fps if a.every else n / len(names)
        jobs = []
        for i in range(n):
            name = names[int(i / each) % len(names)]
            hold = 1 if a.wall else max(1, round(fps / looks[name]["poses"])) if looks[name]["poses"] else 1
            jobs.append({"url": frames[i - i % hold].as_uri(), "t": i / fps, "looks": names if a.wall else [name], "names": a.names, "wall": a.wall})
        out = Path(a.out or f"{Path(a.clip).stem}-{'wall' if a.wall else names[0] if len(names) == 1 else 'looks'}.mp4")
        sound = ["-ss", str(a.start), "-t", str(n / fps), "-i", str(a.clip), "-map", "0:v", "-map", "1:a:0?", "-c:a", "aac", "-b:a", "192k"]
        stills = [frames[min(n - 1, int(n * k))] for k in (0, .1, .25, .45, .6, .8, .95)]
        async with drawing(looks, stills, cpu=a.cpu) as calls:
            encoder = film_writer(out, fps, a.crf, sound)
            done, written, t0 = {}, 0, time.time()

            async def work(k):
                for i in range(k, n, len(calls)):
                    while i > written + 40:             # don't run far ahead of ffmpeg
                        await asyncio.sleep(.02)
                    done[i] = await calls[k]("frame", jobs[i])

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
    print(f"{out}  ({n / fps:.1f} s, {time.time() - t0:.0f} s to draw)")


async def sheet(a, looks):
    with tempfile.TemporaryDirectory(prefix="restyle-") as tmp:
        at = a.at if a.at is not None else probe(a.clip)["seconds"] / 3
        frames, _ = unpack(a.clip, tmp, at, size=a.size, one=True)
        async with drawing(looks, frames, 1, a.cpu) as (call,):
            Path(a.sheet).write_bytes(base64.b64decode(await call("sheet", {"url": frames[0].as_uri(), "t": 1.0, "looks": list(looks)})))
    print(a.sheet)


async def check(a):
    """Draws the look on the shared cat and says what still needs work. The limits come from the first ten looks."""
    name, look = read_look(a.check)
    looks = {n: read_look(n)[1] for n in all_looks()}
    twin = {k: v for k, v in looks.items() if k != name}
    looks[name] = look
    with tempfile.TemporaryDirectory(prefix="restyle-") as tmp:
        frames, _ = unpack(CAT, tmp)
        async with drawing(looks, [frames[int(len(frames) * k)] for k in (0, .1, .25, .45, .6, .8, .95)], 1, a.cpu) as (call,):
            i = 78        # the cat looks at us and nothing moves
            m = await call("measure", {"url": frames[i].as_uri(), "t": i / 30, "next": i / 30 + 1 / (look["redraw"] or 30), "look": name, "others": list(twin)})
            for k, moment in enumerate((8, 78, 176, 236)):
                jpg = await call("frame", {"url": frames[moment].as_uri(), "t": moment / 30, "looks": [name], "names": False, "wall": False})
                Path(tmp, f"c{k}.jpg").write_bytes(base64.b64decode(jpg))
        picture = f"{name}-check.jpg"
        await asyncio.to_thread(side_by_side, tmp, picture)
    fix = []
    if not look["by"]:
        fix.append("add a line '// by: your name' at the top")
    if not look["number"]:
        fix.append(f"add a line '// number: {int(max(v['number'] for v in twin.values())) + 1}' (the next free one)")
    elif any(v["number"] == look["number"] for v in twin.values()):
        fix.append(f"number {look['number']:.0f} is taken, the next free one is {int(max(v['number'] for v in twin.values())) + 1}")
    if not re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", name):
        fix.append("name the file in small letters, with dashes between words")
    if not .04 < m["light"] < .93:
        fix.append("almost everything is " + ("black" if m["light"] < .5 else "white"))
    if m["contrast"] < .07:
        fix.append("light and dark are too close together, the picture is hard to read")
    if m["clear"] < .30:
        fix.append("the cat is hard to recognise: keep its outline, its eyes and the glass")
    if m["flicker"] > .06:
        fix.append("it flickers while nothing moves: use a lower '// redraw:' or less F")
    if m["nearest"][0] < .035:
        fix.append(f"it looks almost the same as {m['nearest'][1]}")
    print(f"light {m['light']:.2f}   contrast {m['contrast']:.2f}   outline kept {m['clear']:.2f}   flicker {m['flicker']:.3f}   "
          f"nearest look: {m['nearest'][1]} ({m['nearest'][0]:.3f})   {m['ms']:.0f} ms a frame")
    print(f"look at it yourself: {picture}")
    if fix:
        print("Not ready yet:\n  - " + "\n  - ".join(fix))
        sys.exit(1)
    print("Ready.")


def main():
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0], epilog=__doc__.split("\n", 2)[2], formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("clip", nargs="?", help='a video file, or "cat" for the shared clip')
    p.add_argument("look", nargs="*", help='names, .glsl files, or "all"')
    p.add_argument("--out", help="the film to write")
    p.add_argument("--start", type=float, default=0, metavar="S", help="begin at this second of the clip")
    p.add_argument("--seconds", type=float, default=0, metavar="S", help="stop after this many")
    p.add_argument("--every", type=float, default=0, metavar="S", help="with several looks: change every S seconds (default: they share the clip)")
    p.add_argument("--names", action="store_true", help="write the look's name on top")
    p.add_argument("--wall", action="store_true", help="all looks at the same time")
    p.add_argument("--sheet", metavar="JPG", help="one picture with every look")
    p.add_argument("--at", type=float, metavar="S", help="the second of the clip to use for --sheet")
    p.add_argument("--size", type=int, default=1080, help="short side in pixels (540 for a quick try)")
    p.add_argument("--crf", type=int, default=18, help="quality of the film, lower is better and bigger")
    p.add_argument("--cpu", action="store_true", help="don't use the graphics card")
    p.add_argument("--check", metavar="LOOK", help="try a look on the cat and say what still needs work")
    p.add_argument("--list", action="store_true", help="the looks and who made them")
    a = p.parse_args()
    if a.list:
        for n in all_looks():
            look = read_look(n)[1]
            print(f"{look['number']:3.0f}  {n:<14} {re.sub('^// [^ ]+ - ', '', look['code'].splitlines()[0])}  (by {look['by']})")
        return
    for tool in ("ffmpeg", "ffprobe"):
        if not shutil.which(tool):
            sys.exit(f"{tool} is missing. Install ffmpeg first.")
    if a.check:
        return asyncio.run(check(a))
    if not a.clip:
        p.print_help()
        sys.exit(2)
    a.clip = CAT if a.clip == "cat" else Path(a.clip)
    if not a.clip.is_file():
        sys.exit(f"{a.clip} is not there")
    wanted = all_looks() if a.sheet and not a.look or "all" in a.look else a.look
    if not wanted:
        sys.exit(f"Which look? There are: {', '.join(all_looks())}. See them all with --sheet looks.jpg")
    looks = dict(read_look(n) for n in wanted)
    asyncio.run(sheet(a, looks) if a.sheet else film(a, looks))


if __name__ == "__main__":
    main()

"""Look through a folder of photos and videos without changing it.

index.py scan <folder> <work>          read dates, sizes and one frame of everything -> <work>/index.json
index.py sheets <work> [options]       numbered contact sheets -> <work>/sheets/*.jpg
index.py look <work> v0012 p0345 ...   ten frames of each clip with their seconds -> <work>/look.jpg, and when and where it was taken
"""
import argparse
import hashlib
import json
import re
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageOps

try:
    import pillow_heif
    pillow_heif.register_heif_opener()
except ImportError:
    pillow_heif = None

VIDEO = {".mp4", ".mov", ".m4v", ".webm", ".mkv", ".avi", ".3gp"}
PHOTO = {".jpg", ".jpeg", ".png", ".heic", ".heif", ".webp"}
NOT_CAMERA = re.compile(r"screenshot|screen.?record|collage|img_style|animation", re.I)
RECEIVED = re.compile(r"-WA\d+|whatsapp", re.I)
FONT = str(Path(__file__).resolve().parents[1] / "fonts" / "Inter.ttf")


def run(cmd):
    return subprocess.run(cmd, stdin=subprocess.DEVNULL, capture_output=True, timeout=120)


def name_date(name):
    """The date in the file name, which survives copying between phones and disks."""
    for m in re.finditer(r"(20\d\d)[-_]?([01]\d)[-_]?([0-3]\d)(?:[-_T ]?([0-2]\d)[-_]?([0-5]\d)[-_]?([0-5]\d))?", name):
        try:
            return datetime(*(int(x or 0) for x in m.groups()))
        except ValueError:
            continue
    return None


def probe(path):
    out = run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
               "stream=width,height,duration,avg_frame_rate:stream_side_data=rotation:format=duration:format_tags=creation_time",
               "-of", "json", str(path)]).stdout
    d = json.loads(out or b"{}")
    s = (d.get("streams") or [{}])[0]
    w, h = s.get("width", 0), s.get("height", 0)
    rot = next((x["rotation"] for x in s.get("side_data_list", []) if "rotation" in x), 0)
    if int(rot) % 180:
        w, h = h, w
    dur = float(s.get("duration") or d.get("format", {}).get("duration") or 0)
    made = d.get("format", {}).get("tags", {}).get("creation_time")
    return w, h, dur, made


def frame(path, at, size=360):
    out = run(["ffmpeg", "-v", "error", "-ss", f"{at:.2f}", "-threads", "2", "-i", str(path), "-map", "0:v:0", "-frames:v", "1",
               "-vf", f"scale={size}:{size}:force_original_aspect_ratio=decrease", "-f", "image2pipe", "-c:v", "mjpeg", "-"]).stdout
    if not out:
        return None
    import io
    return Image.open(io.BytesIO(out)).convert("RGB")


def motion_offset(path):
    """Where the hidden clip starts in a motion photo (Pixel, Samsung), or None."""
    data = path.read_bytes()
    if b"MotionPhoto" not in data[:200_000] and b"MicroVideo" not in data[:200_000]:
        return None
    at = data.rfind(b"ftyp")
    return at - 4 if at > 100_000 else None


def measures(im):
    g = np.asarray(im.convert("L"), np.float32)
    lap = g[1:-1, 1:-1] * 4 - g[:-2, 1:-1] - g[2:, 1:-1] - g[1:-1, :-2] - g[1:-1, 2:]
    small = np.asarray(im.convert("L").resize((9, 8)), np.int16)
    bits = (small[:, 1:] > small[:, :-1]).flatten()
    return round(float(lap.var()), 1), round(float(g.mean()), 1), f"{int(''.join('1' if b else '0' for b in bits), 2):016x}"


def read_one(args):
    path, thumbs = args
    ext = path.suffix.lower()
    kind = "video" if ext in VIDEO else "photo" if ext in PHOTO else None
    if not kind or path.name.startswith("."):
        return None
    st = path.stat()
    thumb = thumbs / (hashlib.md5(str(path).encode()).hexdigest()[:16] + ".jpg")
    item = {"path": str(path), "kind": kind, "thumb": str(thumb), "bytes": st.st_size}
    when = name_date(path.name)
    try:
        if kind == "video":
            w, h, dur, made = probe(path)
            if not when and made:
                when = datetime.fromisoformat(made.replace("Z", "")[:19])
                when = when if when.year > 2000 else None  # some apps write 1970
            im = frame(path, dur * 0.45)
            item["seconds"] = round(dur, 2)
        else:
            im = Image.open(path)
            if not when:
                raw = im.getexif().get_ifd(0x8769).get(36867) or im.getexif().get(306)
                when = datetime.strptime(str(raw)[:19], "%Y:%m:%d %H:%M:%S") if raw else None
            w, h = im.size
            if im.getexif().get(274, 1) in (5, 6, 7, 8) and ext not in (".heic", ".heif"):
                w, h = h, w
            if ext in (".jpg", ".jpeg"):
                im.draft("RGB", (720, 720))
                at = motion_offset(path)
                if at:
                    item["motion_at"] = at
            im = ImageOps.exif_transpose(im).convert("RGB")
            im.thumbnail((360, 360))
        if im is None or not w:
            return None
    except Exception as e:  # a broken file must not stop five thousand others
        return {"path": str(path), "error": f"{type(e).__name__}: {e}"[:120]}
    im.save(thumb, quality=82)
    item["sharp"], item["light"], item["hash"] = measures(im)
    item.update(w=w, h=h, when=(when or datetime.fromtimestamp(st.st_mtime)).isoformat(), dated=bool(when),
                camera=not (NOT_CAMERA.search(path.name) or RECEIVED.search(path.name)),
                received=bool(RECEIVED.search(path.name)))
    if NOT_CAMERA.search(path.name) or (ext == ".png" and not item["camera"]):
        item["skip"] = "screenshot or edited"
    return item


def scan(a):
    work, folders = Path(a.work), [Path(f) for f in a.folder]
    lost = [str(f) for f in folders if not f.is_dir()]
    if lost:
        sys.exit(f"not a folder: {', '.join(lost)}" + (" (unpack the zip first)" if any(f.endswith(".zip") for f in lost) else ""))
    thumbs = work / "thumbs"
    thumbs.mkdir(parents=True, exist_ok=True)
    files = sorted({p.resolve() for f in folders for p in f.rglob("*") if p.is_file()})
    items, bad = [], []
    # a second scan only reads what is new
    old = {}
    if (work / "index.json").exists() and not a.fresh:
        old = {i["path"]: i for i in json.loads((work / "index.json").read_text())["items"]}
    for i in old.values():
        if i.get("skip") == "same moment":
            del i["skip"]
        i.pop("live", None)

    def read(path):
        i = old.get(str(path))
        if i and i["bytes"] == path.stat().st_size and i["when"] > "2000" and Path(i["thumb"]).exists():
            return i
        return read_one((path, thumbs))

    with ThreadPoolExecutor(a.workers) as pool:
        for n, r in enumerate(pool.map(read, files), 1):
            if r:
                (bad if "error" in r else items).append(r)
            if n % 500 == 0:
                print(f"{n}/{len(files)}", flush=True)
    items.sort(key=lambda i: i["when"])
    # a photo taken within a few minutes that looks the same is the same moment: keep the sharpest
    last = []
    for i in items:
        if i["kind"] != "photo" or i.get("skip"):
            continue
        t, h = datetime.fromisoformat(i["when"]), int(i["hash"], 16)
        last = [j for j in last if (t - datetime.fromisoformat(j["when"])).total_seconds() < 600]
        twin = next((j for j in last if bin(h ^ int(j["hash"], 16)).count("1") <= 12), None)
        if twin:
            worse = i if i["sharp"] <= twin["sharp"] else twin
            worse["skip"] = "same moment"
            if worse is twin:
                last.remove(twin)
                last.append(i)
        else:
            last.append(i)
    # iPhone live photos: IMG_1.HEIC next to IMG_1.MP4/MOV
    stems = {}
    for i in items:
        stems.setdefault(Path(i["path"]).stem.upper(), []).append(i)
    for group in stems.values():
        clip = next((i for i in group if i["kind"] == "video" and i["seconds"] < 4), None)
        if clip:
            for i in group:
                if i["kind"] == "photo":
                    i["live"] = clip["path"]
    # what already has a number keeps it, or a plan made before the new pictures came would show the wrong ones
    counts, following = {"video": 0, "photo": 0}, {"video": 0, "photo": 0}
    for i in old.values():
        following[i["kind"]] = max(following[i["kind"]], int(i["id"][1:]) + 1)
    for i in items:
        counts[i["kind"]] += 1
        if i["path"] in old:
            i["id"] = old[i["path"]]["id"]
        else:
            i["id"] = f"{i['kind'][0]}{following[i['kind']]:04d}"
            following[i["kind"]] += 1
    (work / "index.json").write_text(json.dumps({"folder": [str(f) for f in folders], "items": items, "unreadable": bad}, indent=1))
    months = {}
    for i in items:
        months.setdefault(i["when"][:7], [0, 0])[i["kind"] == "photo"] += 1
    print(f"{counts['video']} videos, {counts['photo']} photos, {len(bad)} unreadable, "
          f"{sum(1 for i in items if i.get('skip'))} left out, {sum('motion_at' in i for i in items)} motion photos")
    for m, (v, p) in sorted(months.items()):
        print(f"  {m}: {v} videos, {p} photos")


def load(work):
    return json.loads((Path(work) / "index.json").read_text())["items"]


def font(size):
    try:
        return ImageFont.truetype(FONT, size)
    except OSError:
        return ImageFont.load_default(size)


def sheets(a):
    items = [i for i in load(a.work) if i["kind"][0] in a.kind and (a.all or not i.get("skip"))]
    if a.month:
        items = [i for i in items if i["when"][5:7] in a.month.split(",")]
    if a.camera:
        items = [i for i in items if i["camera"]]
    if a.best:  # the sharpest few of every outing, so one long day does not fill the sheet
        outings, prev = [], None
        for i in items:
            t = datetime.fromisoformat(i["when"])
            if prev is None or (t - prev).total_seconds() > a.gap * 60:
                outings.append([])
            outings[-1].append(i)
            prev = t
        items = [i for o in outings for i in sorted(sorted(o, key=lambda x: -x["sharp"])[:a.best], key=lambda x: x["when"])]
    out = Path(a.work) / "sheets"
    out.mkdir(exist_ok=True)
    for old in out.glob(f"{a.name}_*.jpg"):
        old.unlink()
    cw, ch, per = a.cell, a.cell + 20, a.cols * a.rows
    f = font(13)
    for s in range(0, len(items), per):
        sheet = Image.new("RGB", (a.cols * cw, a.rows * ch), "#111")
        d = ImageDraw.Draw(sheet)
        for n, i in enumerate(items[s:s + per]):
            x, y = n % a.cols * cw, n // a.cols * ch
            im = Image.open(i["thumb"])
            im.thumbnail((cw - 4, cw - 2))
            sheet.paste(im, (x + (cw - im.width) // 2, y + 18 + (cw - im.height) // 2))
            tag = f" {i['seconds']:.0f}s" if i["kind"] == "video" else " m" if "motion_at" in i or "live" in i else ""
            d.text((x + 4, y + 1), f"{i['id']} {i['when'][5:10]}{tag}", fill="#ffd84a", font=f)
        sheet.save(out / f"{a.name}_{s // per + 1:02d}.jpg", quality=85)
    print(f"{len(items)} pictures on {-(-len(items) // per)} sheets in {out}")


def clip_of(item, work):
    """The moving version of an item: the video itself, or the clip inside a motion/live photo."""
    if item["kind"] == "video":
        return Path(item["path"])
    if item.get("live"):
        return Path(item["live"])
    if "motion_at" in item:
        out = Path(work) / "motion" / f"{item['id']}.mp4"
        if not out.exists():
            out.parent.mkdir(exist_ok=True)
            out.write_bytes(Path(item["path"]).read_bytes()[item["motion_at"]:])
        return out
    return None


def where(item):
    """Rough coordinates from the file, to two decimals: enough to name the town, read on this computer only."""
    try:
        if item["kind"] == "video":
            tags = json.loads(run(["ffprobe", "-v", "error", "-show_entries", "format_tags", "-of", "json", item["path"]]).stdout)["format"].get("tags", {})
            m = re.match(r"([+-][\d.]+)([+-][\d.]+)", tags.get("location") or tags.get("com.apple.quicktime.location.ISO6709") or "")
            return f"{float(m[1]):.2f}, {float(m[2]):.2f}" if m else ""
        gps = Image.open(item["path"]).getexif().get_ifd(0x8825)
        lat, lon = (sum(float(x) / 60 ** k for k, x in enumerate(gps[n])) * (-1 if gps[n - 1] in "SW" else 1) for n in (2, 4))
        return f"{lat:.2f}, {lon:.2f}" if lat or lon else ""
    except (KeyError, ValueError, TypeError, ZeroDivisionError, OSError):
        return ""


def look(a):
    items = {i["id"]: i for i in load(a.work)}
    unknown = [x for x in a.ids if x not in items]
    if unknown:
        sys.exit(f"not in index.json: {', '.join(unknown)}")
    f, rows = font(15), []
    for id_ in a.ids:
        i = items[id_]
        clip = clip_of(i, a.work)
        print(id_, i["when"][:16].replace("T", " "), "" if i["dated"] else "(date of the file, may be wrong)", where(i), Path(i["path"]).name)
        if clip:
            dur = i.get("seconds") or probe(clip)[2]
            times = [dur * (k + 0.5) / 10 for k in range(10)]
            with ThreadPoolExecutor(3) as pool:
                ims = list(pool.map(lambda t: frame(clip, t, 230), times))
        else:
            times, ims = [0], [Image.open(i["thumb"])]
        row = Image.new("RGB", (10 * 190, 250), "#111")
        d = ImageDraw.Draw(row)
        for k, (t, im) in enumerate(zip(times, ims)):
            if im:
                im.thumbnail((186, 226))
                row.paste(im, (k * 190 + 2, 22))
            d.text((k * 190 + 4, 2), f"{id_ + ' ' if k == 0 else ''}{t:.1f}s", fill="#ffd84a", font=f)
        rows.append(row)
    sheet = Image.new("RGB", (1900, 250 * len(rows)))
    for n, r in enumerate(rows):
        sheet.paste(r, (0, n * 250))
    sheet.save(Path(a.work) / a.out, quality=86)
    print(Path(a.work) / a.out)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="do", required=True)
    s = sub.add_parser("scan")
    s.add_argument("folder", nargs="+", help="one or more folders; only read, never changed")
    s.add_argument("work")
    s.add_argument("--workers", type=int, default=6)
    s.add_argument("--fresh", action="store_true", help="read everything again")
    s = sub.add_parser("sheets")
    s.add_argument("work")
    s.add_argument("--kind", default="v", help="v, p or vp")
    s.add_argument("--month", help="01,02")
    s.add_argument("--best", type=int, default=0, help="only the sharpest N of every outing")
    s.add_argument("--gap", type=int, default=90, help="minutes without a picture that end an outing")
    s.add_argument("--camera", action="store_true", help="leave out pictures received in chats")
    s.add_argument("--all", action="store_true")
    s.add_argument("--cols", type=int, default=12)
    s.add_argument("--rows", type=int, default=9)
    s.add_argument("--cell", type=int, default=155)
    s.add_argument("--name", default="sheet")
    s = sub.add_parser("look")
    s.add_argument("work")
    s.add_argument("ids", nargs="+")
    s.add_argument("--out", default="look.jpg", help="another file name, to make several at the same time")
    a = p.parse_args()
    sys.exit({"scan": scan, "sheets": sheets, "look": look}[a.do](a))

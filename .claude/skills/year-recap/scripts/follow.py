"""Follow a person who walks away from the camera, so that a real clip of them can be the first and the last picture.

follow.py grid  <work> <id> --at 18                          one frame with a grid, to read the box around their back from
follow.py track <work> <id> --at 18 --box .40,.37,.67,.58    where in the clip they can be followed, and a strip of pictures with the box on them

The box goes around the back of what they wear, without the head and the arms. It is the same everywhere in the clip, only bigger or smaller, so it is
found again in every frame. The plan then says: "hero": {"id": "v0043", "follow": {"at": 18, "box": [.40, .37, .67, .58], "from": 16.4}}
"""
import argparse
import hashlib
import json
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from index import clip_of, load  # noqa: E402

cv2.setNumThreads(1)  # the frames themselves run in parallel
RATE, WIDE = 15, 270  # frames a second and width that are looked at
SIZES = [.62, .68, .74, .80, .86, .93, 1, 1.08, 1.17, 1.27, 1.38, 1.5]
SURE = .47  # below this the box was found on something else
MELT = .6  # how long the end melts into the beginning when it comes from another part of the clip


def shape_of(item):
    return item["w"], item["h"]


def small(path, w, h):
    """The whole clip in small grey pictures. HDR stays as it is: the way back to normal colours is slow and changes nothing here."""
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-map", "0:v:0", "-an", "-vf", f"fps={RATE},scale={w}:{h}:flags=area,format=gray",
                          "-f", "rawvideo", "-"], stdin=subprocess.DEVNULL, capture_output=True).stdout
    return np.frombuffer(raw[:len(raw) // (w * h) * w * h], np.uint8).reshape(-1, h, w)


def find(frames, at, box):
    """The middle of the box in every frame, its size, and how sure that is: rows of second, x, y, size, sureness."""
    n, h, w = frames.shape
    x0, y0, x1, y1 = (round(v * s) for v, s in zip(box, (w, h, w, h)))
    if min(x1 - x0, y1 - y0) < 20:
        raise SystemExit("follow: the box is too small to find again; take a second where the person is bigger in the picture")
    model = np.array(frames[min(n - 1, round(at * RATE))][y0:y1, x0:x1])
    models = [(s, cv2.resize(model, None, fx=s, fy=s, interpolation=cv2.INTER_AREA if s < 1 else cv2.INTER_LINEAR)) for s in SIZES]
    models = [(s, m) for s, m in models if m.shape[0] < h and m.shape[1] < w]

    def one(k):
        best = (-1, 0, 0, 1)
        for s, m in models:
            _, v, _, p = cv2.minMaxLoc(cv2.matchTemplate(frames[k], m, cv2.TM_CCOEFF_NORMED))
            if v > best[0]:
                best = (v, (p[0] + m.shape[1] / 2) / w, (p[1] + m.shape[0] / 2) / h, s)
        return k / RATE, best[1], best[2], best[3], best[0]

    with ThreadPoolExecutor(6) as pool:
        return np.array(list(pool.map(one, range(n))))


def stretches(rows, gap=.4, least=1.5):
    """The parts of the clip in which the person is found, without jumps: [(from, to)]."""
    good, out = [r for r in rows if r[4] >= SURE], []
    for r in good:
        if out and r[0] - out[-1][-1][0] <= gap and abs(r[1] - out[-1][-1][1]) < .12 and abs(r[2] - out[-1][-1][2]) < .12:
            out[-1].append(r)
        else:
            out.append([r])
    return [(float(s[0][0]), float(s[-1][0])) for s in out if s[-1][0] - s[0][0] >= least]


def tracked(item, clip, follow, cache):
    """The rows of find(), kept in the cache."""
    w, h = shape_of(item)
    size = (WIDE, round(WIDE * h / w)) if h >= w else (round(WIDE * w / h), WIDE)
    key = hashlib.md5(json.dumps([str(clip), clip.stat().st_size, follow["at"], follow["box"], RATE, size]).encode()).hexdigest()[:16]
    kept = cache / f"follow-{key}.json"
    if not kept.exists():
        frames = small(clip, *size)
        if not len(frames):
            raise SystemExit(f"{clip} has no picture")
        kept.write_text(json.dumps(find(frames, follow["at"], follow["box"]).round(4).tolist()))
    return np.array(json.loads(kept.read_text()))


def path_of(rows, begin, stop, fps):
    """A calm way for the camera from begin to stop: x and y for every frame. It follows the walk, not every step."""
    inside = rows[(rows[:, 0] >= begin - .4) & (rows[:, 0] <= stop + .4) & (rows[:, 4] >= SURE)]
    t, wide = np.arange(round((stop - begin) * fps)) / fps + begin, round(.9 * fps)
    k = np.exp(-.5 * (np.arange(-wide, wide + 1) / (.33 * fps)) ** 2)
    out = []
    for c in (1, 2):
        v = inside[:, c]
        calm = np.array([np.median(v[max(0, i - 2):i + 3]) for i in range(len(v))])
        v = np.where(np.abs(v - calm) > .03, calm, v)
        out.append(np.convolve(np.pad(np.interp(t, inside[:, 0], v), wide, mode="edge"), k / k.sum(), "valid"))
    return out


def ways(rows, follow, first, last):
    """Which seconds of the clip are the opening and the ending: ((from, to), (from, to), does the end have to melt into the beginning)."""
    good = stretches(rows)
    said = ", ".join(f"{a:.1f} to {b:.1f} s" for a, b in good) or "nowhere"

    def fits(a, b):
        return any(s - .1 <= a and b <= e + .1 for s, e in good)

    begin = follow.get("from", 0)
    if not fits(begin, begin + first):
        raise SystemExit(f"follow: the opening needs {begin:.1f} to {begin + first:.1f} s of the clip, but the person can be followed {said}")
    if "end" not in follow:  # the seconds right before the opening: it loops without a cut
        if fits(begin - last, begin):
            return (begin, begin + first), (begin - last, begin), False
        raise SystemExit(f"follow: for the ending, {last:.1f} s before {begin:.1f} are needed; set follow.end to another start (they can be followed {said})")
    end = follow["end"]
    if not fits(end, end + last):
        raise SystemExit(f"follow: the ending needs {end:.1f} to {end + last:.1f} s of the clip, but the person can be followed {said}")
    if not fits(begin - MELT, begin):
        raise SystemExit(f"follow: the ending melts into the {MELT} s before the opening, so start the opening at least {MELT} s later")
    return (begin, begin + first), (end, end + last), True


def steady(item, clip, follow, size, at, fps, first, last, cache, vf=""):
    """Two clips of exactly the size of the video, the opening and the ending, with the back held under the year."""
    rows = tracked(item, clip, follow, cache)
    opening, ending, melt = ways(rows, follow, first, last)
    (W, H), (w, h) = size, shape_of(item)
    scale = max(W / w, H / h) * follow.get("zoom", 1.24)
    sw, sh = round(w * scale / 2) * 2, round(h * scale / 2) * 2
    x0, y0, x1, y1 = follow["box"]
    bx, by = follow.get("back", [(x0 + x1) / 2, y0 + .2 * (y1 - y0)])
    dx, dy = bx - (x0 + x1) / 2, by - (y0 + y1) / 2

    def pictures(begin, stop):
        xs, ys = path_of(rows, begin, stop, fps)
        p = subprocess.Popen(["ffmpeg", "-v", "quiet", "-threads", "4", "-ss", f"{begin:.3f}", "-i", str(clip), "-map", "0:v:0", "-an", "-vf",
                              f"{vf}fps={fps},scale={sw}:{sh}:flags=lanczos", "-f", "rawvideo", "-pix_fmt", "bgr24", "-"], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE)
        im = None
        for x, y in zip(xs, ys):
            raw = p.stdout.read(sw * sh * 3)
            im = np.frombuffer(raw, np.uint8).reshape(sh, sw, 3) if len(raw) == sw * sh * 3 else im
            if im is None:
                raise SystemExit(f"{clip} has no picture at {begin:.1f} s")
            tx = min(0, max(W - sw, at[0] * W - (x + dx) * sw))  # never past the edge of the picture
            ty = min(0, max(H - sh, at[1] * H - (y + dy) * sh))
            yield cv2.warpAffine(im, np.float32([[1, 0, tx], [0, 1, ty]]), (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
        p.stdout.close()
        p.terminate()
        p.wait()

    out = []
    for name, (begin, stop) in (("opening", opening), ("ending", ending)):
        key = hashlib.md5(json.dumps([str(clip), clip.stat().st_size, follow, size, at, fps, begin, stop, melt, name, 1]).encode()).hexdigest()[:16]
        done = cache / f"{key}.mp4"
        out.append(done)
        if done.exists():
            continue
        tmp = done.with_suffix(".part.mp4")
        enc = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{W}x{H}", "-r", str(fps), "-i", "-", "-c:v", "libx264",
                                "-preset", "veryfast", "-crf", "13", "-pix_fmt", "yuv420p", str(tmp)], stdin=subprocess.PIPE)
        before = pictures(opening[0] - MELT, opening[0]) if melt and name == "ending" else None
        for n, im in enumerate(pictures(begin, stop)):
            k = (n / fps - (stop - begin - MELT)) / MELT
            if before and k >= 0:
                k = min(1, k) ** 2 * (3 - 2 * min(1, k))
                im = cv2.addWeighted(im, 1 - k, next(before, im), k, 0)
            enc.stdin.write(im.tobytes())
        enc.stdin.close()
        if enc.wait():
            raise SystemExit("ffmpeg could not write the followed clip")
        tmp.rename(done)
        print(f"followed: the {name} is ready", flush=True)
    return out


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("do", choices=["grid", "track"])
    p.add_argument("work")
    p.add_argument("id")
    p.add_argument("--at", type=float, required=True, help="a second in which the back is easy to see")
    p.add_argument("--box", help="left,top,right,bottom as shares of the picture")
    a = p.parse_args()
    from recap import info, to_sdr
    work = Path(a.work).expanduser().resolve()
    item = next((i for i in load(work) if i["id"] == a.id), None)
    clip = item and clip_of(item, work)
    if not clip:
        raise SystemExit(f"{a.id} is not a clip in index.json")
    vf = to_sdr(info(clip)[1])
    w, h = shape_of(item)

    def picture(t, high):
        size = (round(w * high / h / 2) * 2, high)
        raw = subprocess.run(["ffmpeg", "-v", "error", "-ss", str(t), "-i", str(clip), "-map", "0:v:0", "-frames:v", "1", "-vf", f"{vf}scale={size[0]}:{size[1]}", "-f", "rawvideo",
                              "-pix_fmt", "bgr24", "-"], stdin=subprocess.DEVNULL, capture_output=True).stdout
        return np.frombuffer(raw, np.uint8).reshape(size[1], size[0], 3).copy() if len(raw) == size[0] * size[1] * 3 else np.zeros((size[1], size[0], 3), np.uint8)

    if a.do == "grid":
        im = picture(a.at, 1400)
        for n in range(1, 20):
            x, y, strong = round(im.shape[1] * n / 20), round(im.shape[0] * n / 20), n % 2 == 0
            cv2.line(im, (x, 0), (x, im.shape[0]), (0, 255, 255) if strong else (150, 150, 150), 1)
            cv2.line(im, (0, y), (im.shape[1], y), (0, 255, 255) if strong else (150, 150, 150), 1)
            if strong:
                cv2.putText(im, f".{n // 2}", (x + 3, 18), 0, .6, (0, 0, 255), 2)
                cv2.putText(im, f".{n // 2}", (3, y - 4), 0, .6, (0, 0, 255), 2)
        cv2.imwrite(str(work / "follow-grid.jpg"), im, [cv2.IMWRITE_JPEG_QUALITY, 90])
        print(work / "follow-grid.jpg")
        return
    if not a.box:
        raise SystemExit("track needs --box left,top,right,bottom: read it from follow.py grid")
    box = [float(v) for v in a.box.split(",")]
    (work / "cuts").mkdir(exist_ok=True)
    rows = tracked(item, clip, {"at": a.at, "box": box}, work / "cuts")
    good = stretches(rows)
    print("they can be followed " + (", ".join(f"{s:.1f} to {e:.1f} s ({e - s:.1f} s)" for s, e in good) or "nowhere: draw the box again, or take another second"))
    picks, cells = rows[np.linspace(0, len(rows) - 1, 20).astype(int)], []
    with ThreadPoolExecutor(4) as pool:
        for r, im in zip(picks, pool.map(lambda r: picture(r[0], 400), picks)):
            bw, bh = (box[2] - box[0]) * r[3] * im.shape[1] / 2, (box[3] - box[1]) * r[3] * 400 / 2
            x, y = r[1] * im.shape[1], r[2] * 400
            cv2.rectangle(im, (round(x - bw), round(y - bh)), (round(x + bw), round(y + bh)), (80, 255, 80) if r[4] >= SURE else (60, 60, 255), 2)
            cv2.putText(im, f"{r[0]:.1f}s", (5, 20), 0, .6, (74, 216, 255), 2, cv2.LINE_AA)
            cells.append(im)
    cv2.imwrite(str(work / "follow.jpg"), np.vstack([np.hstack(cells[:10]), np.hstack(cells[10:])]), [cv2.IMWRITE_JPEG_QUALITY, 88])
    print(work / "follow.jpg")


if __name__ == "__main__":
    main()

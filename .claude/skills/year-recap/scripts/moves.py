"""Find the seconds with the most movement in every video, so that the recap is full of clips that are alive.

moves.py <work> [--month 01,02] [--count 160] [--workers 8] [--all]   -> <work>/moves.json and <work>/sheets/moves_*.jpg

First by the size of the video's own packets, which needs no decoding, then by looking at small frames of the best ones.
"m" is how much changes after the movement of the camera is taken out, "j" is how much the camera shakes: a high j is a blur more often than fun.
"""
import argparse
import json
import subprocess
import sys
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from index import load  # noqa: E402

cv2.setNumThreads(1)
WINDOW = cv2.createHanningWindow((96, 96), cv2.CV_32F)


def busy_seconds(path, best=3, apart=3):
    """The seconds of a video that needed the most data for its size, a few apart: [(how much, second)]."""
    try:
        said = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "packet=pts_time,size,flags", "-of", "csv=p=0", str(path)],
                              stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=60).stdout
    except subprocess.TimeoutExpired:
        return []
    seconds, whole = defaultdict(list), []
    for line in said.splitlines():
        part = line.split(",")
        try:
            t, size = float(part[0]), int(part[1])
        except (ValueError, IndexError):
            continue
        whole.append(size) if "K" in part[2] else seconds[int(t)].append(size)
    if not whole:
        return []
    out = []
    for much, t in sorted(((float(np.mean(v) / np.median(whole)), t) for t, v in seconds.items() if len(v) > 12), reverse=True):
        if all(abs(t - u) > apart for _, u in out):
            out.append((much, t))
        if len(out) == best:
            break
    return out


def frames(path, start, vf, w, h, channels):
    raw = subprocess.run(["ffmpeg", "-v", "quiet", "-threads", "1", "-ss", str(start), "-t", "1", "-i", str(path), "-map", "0:v:0", "-vf", vf,
                          "-pix_fmt", "gray" if channels == 1 else "bgr24", "-f", "rawvideo", "-"], stdin=subprocess.DEVNULL, capture_output=True).stdout
    n = len(raw) // (w * h * channels)
    return np.frombuffer(raw[:n * w * h * channels], np.uint8).reshape(n, h, w, channels)


def movement(f):
    """How much moves in a second of small grey frames, how much of it is the camera shaking, and how light it is. None if it is black, white or too short."""
    if len(f) < 6 or not 28 < f.mean() < 225:
        return None
    f = f.reshape(len(f), 96, 96).astype(np.float32)
    left, shift = [], []
    for a, b in zip(f, f[1:]):
        (dx, dy), _ = cv2.phaseCorrelate(a, b, WINDOW)
        still = cv2.warpAffine(b, np.float32([[1, 0, -dx], [0, 1, -dy]]), (96, 96), borderMode=cv2.BORDER_REPLICATE)
        left.append(np.abs(still - a)[8:-8, 8:-8].mean())
        shift.append((dx, dy))
    return float(np.mean(left)) / (float(f.std()) + 8) * 100, float(np.abs(np.diff(shift, axis=0)).mean()), float(f.mean())


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("work")
    p.add_argument("--month")
    p.add_argument("--count", type=int, default=160, help="how many clips on the sheets")
    p.add_argument("--workers", type=int, default=8)
    p.add_argument("--all", action="store_true", help="also videos that came in through chats")
    a = p.parse_args()
    every = [i for i in load(a.work) if i["kind"] == "video" and not i.get("skip")]
    items = [i for i in every if a.all or not i.get("received")]
    if len(items) < 60 and len(every) > len(items):
        print(f"only {len(items)} videos from the camera, so the {len(every) - len(items)} from chats are used too")
        items = every
    if a.month:
        items = [i for i in items if i["when"][5:7] in a.month.split(",")]
    if not items:
        raise SystemExit("there is no video in index.json: this look needs clips that move")
    each = max(1, min(8, round(a.count / len(items))))  # a small folder gives more seconds of every video
    with ThreadPoolExecutor(a.workers) as pool:
        found = [(much, t, i) for i, r in zip(items, pool.map(lambda i: busy_seconds(i["path"], max(3, 2 * each), 3 if each < 3 else 1), items)) for much, t in r]
        found = sorted(found, key=lambda x: -x[0])[:a.count * 6]
        print(f"{len(items)} videos, looking closer at {len(found)} seconds", flush=True)
        seen = pool.map(lambda x: movement(frames(x[2]["path"], x[1], "fps=12,scale=96:96", 96, 96, 1)), found)
        rows = [dict(id=i["id"], at=t, m=round(r[0], 1), j=round(r[1], 2), light=round(r[2]), when=i["when"]) for (_, t, i), r in zip(found, seen) if r]
        rows.sort(key=lambda r: -r["m"] / (1 + .5 * r["j"]))
        Path(a.work, "moves.json").write_text(json.dumps(rows))
        best, used = [], defaultdict(int)
        for r in rows:  # the best seconds of every video
            if used[r["id"]] < each and len(best) < a.count:
                best.append(r)
                used[r["id"]] += 1
        best.sort(key=lambda r: (r["when"], r["id"], r["at"]))
        path = {i["id"]: i["path"] for i in items}
        fit = "fps=3,scale=150:200:force_original_aspect_ratio=decrease,pad=150:200:(ow-iw)/2:(oh-ih)/2"

        def cell(r):
            out = np.zeros((218, 458, 3), np.uint8)
            for k, im in enumerate(frames(path[r["id"]], r["at"], fit, 150, 200, 3)[:3]):
                out[16:216, k * 152:k * 152 + 150] = im
            cv2.putText(out, f"{r['id']} from {r['at']}  {r['when'][5:10]}  m{r['m']:.0f} j{r['j']:.1f}", (2, 12), 0, .42, (74, 216, 255), 1, cv2.LINE_AA)
            return out

        cells = list(pool.map(cell, best))
    folder = Path(a.work) / "sheets"
    folder.mkdir(exist_ok=True)
    for n in range(0, len(cells), 40):
        part = cells[n:n + 40]
        part += [np.zeros_like(part[0])] * (-len(part) % 5)
        cv2.imwrite(str(folder / f"moves_{n // 40 + 1:02d}.jpg"), np.vstack([np.hstack(part[k:k + 5]) for k in range(0, len(part), 5)]), [cv2.IMWRITE_JPEG_QUALITY, 85])
    print(f"{len(cells)} clips on {-(-len(cells) // 40)} sheets in {folder}")


if __name__ == "__main__":
    main()

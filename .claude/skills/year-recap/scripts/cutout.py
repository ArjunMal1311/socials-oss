"""Cut the person and what stands around them out of the photo, so that something that moves can be put behind them.

No model to download: you say roughly what stays and what goes, the edges are found from the colours.
In the plan, under "hero":  "keep": [polygon, ...]   surely in front (the person, the ground they stand on)
                            "drop": [polygon, ...]   surely behind (sky, water, road)
A polygon is a list of [x, y] points as a share of the photo. Stay a little inside the edge of the thing you mark.

cutout.py grid <work> [plan.json]   the photo with a grid, to read the points from   -> <work>/cutout-grid.jpg
cutout.py cut <work> [plan.json]    the cut, shown on green, whole and close         -> <work>/cutout.jpg
"""
import argparse
import hashlib
import json
import sys
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageOps

sys.path.insert(0, str(Path(__file__).resolve().parent))
from index import load  # noqa: E402  (registers HEIC too)


def photo(path):
    return cv2.cvtColor(np.asarray(ImageOps.exif_transpose(Image.open(path)).convert("RGB")), cv2.COLOR_RGB2BGR)


def mean_of(im, mask, size):
    """The average colour around every point, looking only at the points in the mask."""
    k = mask.astype(np.float32)
    total = cv2.blur(k, (size, size))
    return cv2.blur(im * k[..., None], (size, size)) / np.maximum(total, 1e-4)[..., None], total


def cutout(im, keep, drop, specks=.0004):
    """The photo with what is behind taken out: colours without the old background in their edges, and how solid every point is."""
    H, W = im.shape[:2]
    k = 1280 / max(H, W)
    small = cv2.resize(im, None, fx=k, fy=k, interpolation=cv2.INTER_AREA) if k < 1 else im
    h, w = small.shape[:2]
    known = np.zeros((h, w), np.uint8)
    for polygons, value in ((drop, 2), (keep, 1)):
        for p in polygons:
            cv2.fillPoly(known, [np.int32([(x * w, y * h) for x, y in p])], value)
    if not (known == 1).any() or not (known == 2).any():
        raise SystemExit('the cut needs at least one "keep" and one "drop" polygon')
    f = small.astype(np.float32)
    far = [np.min([((f - c) ** 2).sum(2) for c in kinds(f[known == v])], axis=0) for v in (1, 2)]
    m = np.where(far[0] < far[1], cv2.GC_PR_FGD, cv2.GC_PR_BGD).astype(np.uint8)
    m[known == 1], m[known == 2] = cv2.GC_FGD, cv2.GC_BGD
    cv2.setRNGSeed(1)
    cv2.grabCut(small, m, None, np.zeros((1, 65)), np.zeros((1, 65)), 4, cv2.GC_INIT_WITH_MASK)
    solid = np.isin(m, (cv2.GC_FGD, cv2.GC_PR_FGD)).astype(np.uint8)
    solid[(far[1] < 900) & (far[1] < far[0] * .3) & (known != 1)] = 0  # sky between the leaves, too small for the search above
    n, label, stats, _ = cv2.connectedComponentsWithStats(solid)
    for i in range(1, n):  # crumbs on the water
        if stats[i, 4] < specks * h * w and not (known[label == i] == 1).any():
            solid[label == i] = 0
    # The edge: every point there is a mix of what is in front and what is behind, and its colour says how much of each.
    full = cv2.resize(solid * 255, (W, H), interpolation=cv2.INTER_LINEAR) > 127
    r = max(3, round(max(H, W) * .0011))
    ring = np.ones((2 * r + 1, 2 * r + 1), np.uint8)
    inside, outside = cv2.erode(full.astype(np.uint8), ring), cv2.erode((~full).astype(np.uint8), ring)
    im = im.astype(np.float32)
    front, seen_f = mean_of(im, inside, 8 * r + 1)
    behind, seen_b = mean_of(im, outside, 14 * r + 1)
    line = front - behind
    a = ((im - behind) * line).sum(2) / np.maximum((line ** 2).sum(2), 60)
    a = np.where((seen_f > .002) & (seen_b > .002), np.clip(a * 1.12 - .06, 0, 1), full)
    a = np.where(inside > 0, 1, np.where(outside > 0, 0, a)).astype(np.float32)
    clean = behind + (im - behind) / np.maximum(a, .25)[..., None]
    clean = np.where((a < .995)[..., None], np.clip(clean, 0, 255), im)
    return clean.astype(np.uint8), (a * 255).astype(np.uint8)


def kinds(points, n=6):
    """The few colours a marked part is made of."""
    points = points[np.random.default_rng(1).choice(len(points), min(len(points), 20000), replace=False)]
    cv2.setRNGSeed(1)
    return cv2.kmeans(points, min(n, len(points)), None, (cv2.TERM_CRITERIA_EPS | cv2.TERM_CRITERIA_MAX_ITER, 20, 1), 2, cv2.KMEANS_PP_CENTERS)[2]


def cut_photo(path, hero, cache):
    """The cut of the plan's photo as one picture with see-through parts, kept so a second render is quick."""
    key = hashlib.md5(json.dumps([str(path), Path(path).stat().st_size, hero["keep"], hero["drop"], 3]).encode()).hexdigest()[:16]
    out = Path(cache) / f"{key}.png"
    if not out.exists():
        out.parent.mkdir(exist_ok=True)
        colour, a = cutout(photo(path), hero["keep"], hero["drop"])
        cv2.imwrite(str(out), np.dstack([colour, a]), [cv2.IMWRITE_PNG_COMPRESSION, 1])
    return cv2.imread(str(out), cv2.IMREAD_UNCHANGED)


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("do", choices=["grid", "cut"])
    p.add_argument("work")
    p.add_argument("plan", nargs="?")
    a = p.parse_args()
    work = Path(a.work).expanduser().resolve()
    hero = json.loads(Path(a.plan or work / "plan.json").read_text())["hero"]
    item = next((i for i in load(work) if i["id"] == hero["id"]), None)
    if item is None:
        raise SystemExit(f"hero: there is no {hero['id']} in index.json")
    if a.do == "grid":
        im = photo(item["path"])
        s = 1600 / max(im.shape[:2])
        im = cv2.resize(im, None, fx=s, fy=s, interpolation=cv2.INTER_AREA)
        h, w = im.shape[:2]
        for n in range(1, 20):
            strong = n % 2 == 0
            x, y = round(w * n / 20), round(h * n / 20)
            cv2.line(im, (x, 0), (x, h), (0, 255, 255) if strong else (150, 150, 150), 1)
            cv2.line(im, (0, y), (w, y), (0, 255, 255) if strong else (150, 150, 150), 1)
            if strong:
                cv2.putText(im, f".{n // 2}", (x + 3, 16), 0, .55, (0, 0, 255), 2)
                cv2.putText(im, f".{n // 2}", (3, y - 4), 0, .55, (0, 0, 255), 2)
        cv2.imwrite(str(work / "cutout-grid.jpg"), im, [cv2.IMWRITE_JPEG_QUALITY, 90])
        print(work / "cutout-grid.jpg")
        return
    got = cut_photo(item["path"], hero, work / "cuts")
    k = got[..., 3:].astype(np.float32) / 255
    on = (got[..., :3] * k + np.float32([90, 200, 60]) * (1 - k)).astype(np.uint8)
    h, w = on.shape[:2]
    bx, by = hero["back"][0][1:] if isinstance(hero["back"][0], list) else hero["back"]
    ch, cw = round(h * .38), round(min(w, h * .38 * .62))
    y, x = min(max(0, round(by * h - ch * .45)), h - ch), min(max(0, round(bx * w - cw / 2)), w - cw)
    parts = [cv2.resize(p, (round(p.shape[1] * 1500 / p.shape[0]), 1500), interpolation=cv2.INTER_AREA) for p in (on, on[y:y + ch, x:x + cw])]
    cv2.imwrite(str(work / "cutout.jpg"), np.hstack(parts), [cv2.IMWRITE_JPEG_QUALITY, 90])
    print(work / "cutout.jpg")


if __name__ == "__main__":
    main()

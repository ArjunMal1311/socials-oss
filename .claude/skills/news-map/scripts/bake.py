#!/usr/bin/env python3
"""Makes assets/map/coasts.json: where land ends, traced along the water's edge of the satellite picture itself.

    bake.py rough.json          # rough.json: {"land": [[lon*100, lat*100, ...], ...], "lakes": [...]}, any simple world outline

You only need this when you change assets/map/world.webp. The rough outline keeps lakes, snow and dark forests from being taken for sea.
Needs numpy, scipy, pillow and scikit-image.
"""
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw
from scipy.ndimage import distance_transform_edt, gaussian_filter
from skimage.measure import find_contours

MAP = Path(__file__).resolve().parent.parent / "assets" / "map"
HIGH, LOW, SMALL = 285.12, 116.17, 3                                # the picture runs from 75 south to 84 north; an island has at least 3 pixels
Image.MAX_IMAGE_PIXELS = None


def north(lat):
    return np.degrees(np.log(np.tan(np.pi / 4 + np.radians(np.clip(lat, -84.5, 84.5)) / 2)))


def simple(p, close):
    """Leave out points that lie on the line between their neighbours, never further off than `close` pixels."""
    keep, todo = np.zeros(len(p), bool), [(0, len(p) - 1)]
    keep[[0, -1]] = True
    while todo:
        a, b = todo.pop()
        if b - a < 2:
            continue
        d, q = p[b] - p[a], p[a + 1:b] - p[a]
        size = np.hypot(*d)
        off = np.abs(d[0] * q[:, 1] - d[1] * q[:, 0]) / size if size > 1e-9 else np.hypot(*q.T)
        i = int(off.argmax())
        if off[i] > close:
            keep[a + 1 + i] = True
            todo += [(a, a + 1 + i), (a + 1 + i, b)]
    return p[keep]


def main():
    rough = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    im = np.asarray(Image.open(MAP / "world.webp").convert("RGB"), np.float32)
    h, w, _ = im.shape
    k = w / 360
    sheet = Image.new("L", (w, h))
    pen = ImageDraw.Draw(sheet)
    for r in rough["land"]:
        q = np.array(r, float).reshape(-1, 2) / 100
        pen.polygon(list(zip((q[:, 0] + 180) * k, (HIGH - LOW - north(q[:, 1])) * k)), fill=1)
    known = np.asarray(sheet) > 0
    deep = distance_transform_edt(known)
    r, g, b = im[..., 0], im[..., 1], im[..., 2]
    field = np.clip((np.maximum(r, g) - b + 5) / 12, -1, 1)            # sea is blue, land is not
    field[im.min(2) > 150] = 1                                         # snow
    field[deep > 7] = 1
    field = gaussian_filter(field, .45)
    lines = [q[:, ::-1] - 1 for q in find_contours(np.pad(field, 1, constant_values=-1), 0.) if len(q) > 5]
    size = [.5 * np.sum(q[:-1, 0] * q[1:, 1] - q[1:, 0] * q[:-1, 1]) for q in lines]
    side, out = np.sign(max(size, key=abs)), []
    for line, area in zip(lines, size):
        if area * side < SMALL:                                      # too small, or the other way round: a hole, that is a lake
            continue
        p = simple(line, .10)
        lon, lat = (p[:, 0] + .5) / k - 180, np.degrees(2 * np.arctan(np.exp(np.radians(HIGH - LOW - (p[:, 1] + .5) / k))) - np.pi / 2)
        out.append(np.round(np.stack([lon, lat], 1)[:-1] * 100, 1).ravel())
    out.sort(key=len, reverse=True)
    text = json.dumps({"about": "Land: traced from the satellite picture. Lakes: Natural Earth, public domain. Rings of longitude, latitude x 100.", "land": [[int(v) if v == int(v) else float(v) for v in o] for o in out], "lakes": rough["lakes"]}, separators=(",", ":"))
    (MAP / "coasts.json").write_text(text, encoding="utf-8")
    print(len(out), "pieces of land,", sum(map(len, out)) // 2, "points,", len(text) // 1000, "kB")


if __name__ == "__main__":
    main()

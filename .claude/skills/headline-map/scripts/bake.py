#!/usr/bin/env python3
"""How assets/map was made. You don't need this to make a film.

    bake.py coasts.json world.jpg      # coasts, lakes and relief from the vox skill; NASA's world picture from the map-timeline skill

land.webp: colours of the ground and the sea. form.webp: red = distance to the coast, green = relief, blue = city lights.
Both show the whole world, 4096 x 2048, one step is the same angle everywhere.
"""
import base64
import io
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw
from scipy.ndimage import distance_transform_edt, gaussian_filter, map_coordinates, zoom

Image.MAX_IMAGE_PIXELS = None
OUT, W, H = Path(__file__).resolve().parent.parent / "assets", 4096, 2048


def cities():
    for zone, text in json.loads((OUT / "cities.json").read_text(encoding="utf-8")).items():
        for c in text.split(";") if "/" in zone else []:
            *name, lat, lon, size = c.split()
            yield " ".join(name), float(lat), float(lon), float(size), zone


def main():
    data = json.loads(Path(sys.argv[1]).read_text())
    big = Image.new("L", (W * 2, H * 2), 0)
    pen = ImageDraw.Draw(big)
    for kind, tone in (("land", 255), ("holes", 0), ("lakes", 0)):
        for r in data[kind]:
            pen.polygon([((x / 100 + 180) / 360 * W * 2, (90 - y / 100) / 180 * H * 2) for x, y in zip(r[::2], r[1::2])], fill=tone)
    inside = np.array(big) > 127
    wide = np.concatenate([inside[:, -400:], inside, inside[:, :400]], 1)
    far = (distance_transform_edt(wide) - distance_transform_edt(~wide))[:, 400:-400]
    far = far.reshape(H, 2, W, 2).mean((1, 3)) / 2                                   # in steps of the finished map; land is positive
    land = far > 0
    relief = np.array(Image.open(io.BytesIO(base64.b64decode(data["relief"].split(",")[-1]))).convert("L")).astype(np.float32)

    # NASA's picture is drawn the way sea charts are (Mercator): find where its equator lies, then take it apart
    pic = np.array(Image.open(sys.argv[2]).convert("RGB")).astype(np.float32)
    h, w = pic.shape[:2]
    lat = np.radians(90 - (np.arange(H) + .5) / H * 180)
    up = np.log(np.tan(np.pi / 4 + np.clip(lat, -1.55, 1.55) / 2)) * w / (2 * np.pi)
    small, green = land[::8, ::8], (pic[..., 0] + pic[..., 1] - 1.2 * pic[..., 2])
    best = max((np.corrcoef(small[40:200].ravel(), green[np.clip(mid - up[::8][40:200], 0, h - 1).astype(int)][:, (np.arange(W // 8) * 8 * w // W)].ravel())[0, 1], mid) for mid in range(h // 2 - 300, h // 2 + 600, 4))
    print(f"the equator is at row {best[1]} of {h}, match {best[0]:.2f}")
    rows, cols = np.clip(best[1] - up, 0, h - 1), (np.arange(W) + .5) / W * w - .5
    yy, xx = np.meshgrid(rows, cols, indexing="ij")
    soft = [gaussian_filter(pic[..., k], .7) for k in range(3)]
    tone = np.stack([map_coordinates(s, [yy, xx], order=1, mode="nearest") for s in soft], -1)
    # the colours of land must not run into the sea, or the raised coast gets a blue edge: take them from further inside
    ground, weight = tone * (far > 1.2)[..., None], (far > 1.2).astype(np.float32)
    spread = np.stack([gaussian_filter(ground[..., k], 5) for k in range(3)], -1) / np.maximum(gaussian_filter(weight, 5), 1e-4)[..., None]
    water, wet = tone * (far < -2)[..., None], (far < -2).astype(np.float32)
    deep = np.stack([gaussian_filter(water[..., k], 6) for k in range(3)], -1) / np.maximum(gaussian_filter(wet, 6), 1e-4)[..., None]
    k = np.clip((far - .4) / 1.6, 0, 1)[..., None]
    s = np.clip((-far - .6) / 2.5, 0, 1)[..., None]
    tone = np.where(far[..., None] > 0, spread * (1 - k) + tone * k, deep * (1 - s) + tone * s)
    Image.fromarray(np.clip(tone, 0, 255).astype(np.uint8)).save(OUT / "map" / "land.webp", quality=84, method=6)

    # lights: a glowing core for each city, a scatter of towns around it, and roads between neighbours
    rng, glow, all_ = np.random.default_rng(7), np.zeros((H, W), np.float32), list(cities())
    def spot(la, lo, r, v):
        x, y, c = (lo + 180) / 360 * W, (90 - la) / 180 * H, max(.2, np.cos(np.radians(la)))
        n = int(r * 4 / c) + 2
        a, b = np.arange(int(x) - n, int(x) + n + 1), np.arange(max(0, int(y) - n), min(H, int(y) + n + 1))
        glow[np.ix_(b, a % W)] += v * np.exp(-(((a + .5 - x) * c) ** 2 + (b[:, None] + .5 - y) ** 2) / (2 * r * r))
    dry = lambda la, lo: land[int(np.clip((90 - la) / 180 * H, 0, H - 1)), int((lo + 180) / 360 * W) % W]     # noqa: E731
    for _, la, lo, size, _ in all_:
        r = .75 + .42 * size ** .5
        spot(la, lo, r, .55 + .12 * size ** .5)
        for _ in range(int(14 + 34 * size ** .5)):
            a, d = rng.uniform(0, 6.283), rng.exponential(.55 + .42 * size ** .5)
            y, x = la + d * np.sin(a), lo + d * np.cos(a) / max(.2, np.cos(np.radians(la)))
            if abs(y) < 80 and dry(y, x):
                spot(y, x, rng.uniform(.45, .8), rng.uniform(.10, .5))
    for i, (_, la, lo, size, _) in enumerate(all_):
        gaps = sorted((np.hypot((lo - b[2]) * np.cos(np.radians(la)), la - b[1]), j) for j, b in enumerate(all_) if j != i)[:3]
        for gap, j in gaps:
            if gap < 7:
                for u in np.arange(0, 1, .11 / gap):
                    y, x = la + (all_[j][1] - la) * u + rng.normal(0, .05), lo + (all_[j][2] - lo) * u + rng.normal(0, .05)
                    if dry(y, x) and rng.random() < .6:
                        spot(y, x, .5, rng.uniform(.04, .22))
    form = np.stack([np.clip(128 + far * 6, 0, 255), relief, np.clip(glow, 0, 1) ** .5 * 255], -1).astype(np.uint8)
    Image.fromarray(form).save(OUT / "map" / "form.webp", lossless=True, method=6)
    print(len(all_), "cities;", ", ".join(f"{p.name} {p.stat().st_size // 1024} kB" for p in sorted((OUT / "map").glob("*.webp"))))


if __name__ == "__main__":
    main()

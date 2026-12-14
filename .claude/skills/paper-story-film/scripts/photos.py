"""Turn the photos named in plan.json into collage pieces: assets/photos/<scene>_<n>.png.

    python -I photos.py <workdir>

Each scene may list "photos": [{"src": "pd/typewriter.jpg", "mode": "cut" | "print", ...}] (src relative to the workdir).
  cut    the plain light background is keyed out from the edges (objects shot on white or grey), so only the object stays
  print  the whole photo stays as a rectangle (build.py gives it the torn white paper edge either way)
Every piece gets the same warm, faded "old magazine" grade so photos from different sources sit together.
Use public-domain or CC0 images only, and keep their credits (see SKILL.md).
"""
import json
import sys
from collections import deque
from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter


def key_out(rgb: np.ndarray, tol: float) -> np.ndarray:
    """Alpha: 0 where a flood fill from the border reaches pixels close to the border colour."""
    h, w, _ = rgb.shape
    f = rgb.astype(np.float32)
    border = np.concatenate([f[0], f[-1], f[:, 0], f[:, -1]])
    ref = np.median(border, axis=0)
    close = np.linalg.norm(f - ref, axis=2) < tol
    bg = np.zeros((h, w), bool)
    q = deque()
    for x in range(w):
        for y in (0, h - 1):
            if close[y, x] and not bg[y, x]:
                bg[y, x] = True; q.append((y, x))
    for y in range(h):
        for x in (0, w - 1):
            if close[y, x] and not bg[y, x]:
                bg[y, x] = True; q.append((y, x))
    while q:
        y, x = q.popleft()
        for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            ny, nx = y + dy, x + dx
            if 0 <= ny < h and 0 <= nx < w and close[ny, nx] and not bg[ny, nx]:
                bg[ny, nx] = True; q.append((ny, nx))
    a = Image.fromarray((~bg * 255).astype(np.uint8)).filter(ImageFilter.MinFilter(3)).filter(ImageFilter.GaussianBlur(1.2))
    return np.asarray(a)


def grade(rgb: np.ndarray, warm: float) -> np.ndarray:
    f = rgb.astype(np.float32) / 255.0
    lum = f @ np.array([0.299, 0.587, 0.114], np.float32)
    f = lum[..., None] + (f - lum[..., None]) * 0.82                        # a little less colour
    f = (f - 0.5) * 1.06 + 0.5                                               # a little more contrast
    f = f * (1 - warm) + (f * np.array([1.06, 0.98, 0.84], np.float32)) * warm   # warm paper tone
    f = f * 0.94 + 0.045                                                     # lifted blacks, faded print
    return (np.clip(f, 0, 1) * 255).astype(np.uint8)


def main():
    wd = Path(sys.argv[1])
    plan = json.loads((wd / "plan.json").read_text())
    out = wd / "assets" / "photos"
    out.mkdir(parents=True, exist_ok=True)
    n = 0
    for i, sc in enumerate(plan["scenes"]):
        for j, p in enumerate(sc.get("photos", [])):
            im = Image.open(wd / p["src"]).convert("RGB")
            im.thumbnail((1400, 1400))
            rgb = grade(np.asarray(im), float(p.get("warm", 0.7)))
            if p.get("mode", "print") == "cut":
                a = key_out(np.asarray(im), float(p.get("tol", 38)))
                ys, xs = np.where(a > 20)
                rgba = np.dstack([rgb, a])[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
            else:
                rgba = np.dstack([rgb, np.full(rgb.shape[:2], 255, np.uint8)])
            Image.fromarray(rgba, "RGBA").save(out / f"{i}_{j}.png")
            n += 1
    print(json.dumps({"photos": n}))


if __name__ == "__main__":
    main()

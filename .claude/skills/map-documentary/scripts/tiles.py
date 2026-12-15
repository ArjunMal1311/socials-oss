"""Fetch the real map for every scene of plan.json and stitch it into one image per scene.

    python -I tiles.py <workdir> [--max-tiles 220]

Writes assets/maps/<scene>.jpg and assets/maps/<scene>.json (zoom, the pixel position of the image's top-left corner in
world pixels, its size) and out/credits.txt. Scenes of kind "satellite", "number" and "title" use the satellite tiles;
"atlas" uses the street-map tiles. Tiles are cached in ~/.cache/map-documentary, so a second run costs no requests.

Providers (one key at most, from the environment; nothing is hard-wired):
  SAT_TILES    URL template with {z} {x} {y}. Default: Esri World Imagery.
  ATLAS_TILES  URL template with {z} {x} {y}. Default: OpenStreetMap standard tiles.
Both defaults are free to use with their credit line (written to out/credits.txt) and for a few hundred tiles a video.
Read the provider's terms before you publish; to use another provider, set the variable (for example a MapTiler or
Mapbox raster URL with your own key).
"""
import hashlib
import json
import math
import os
import sys
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

SAT = os.environ.get("SAT_TILES", "https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}")
ATLAS = os.environ.get("ATLAS_TILES", "https://tile.openstreetmap.org/{z}/{x}/{y}.png")
UA = "map-documentary-skill/1.0 (open-source video skill)"
CACHE = Path.home() / ".cache" / "map-documentary"
MAP_KINDS = ("satellite", "atlas", "number", "title")
MARGIN = {("satellite", "portrait"): (1100, 1700), ("atlas", "portrait"): (800, 1200),
          ("satellite", "landscape"): (1900, 1300), ("atlas", "landscape"): (1300, 800)}   # extra world pixels (x, y) around the camera path


def to_px(lat: float, lon: float, z: int) -> tuple[float, float]:
    """World pixel (256 px tiles) of a coordinate at zoom z."""
    n = 256 * 2 ** z
    lat = max(-85.0511, min(85.0511, lat))
    return (lon + 180.0) / 360.0 * n, (1 - math.asinh(math.tan(math.radians(lat))) / math.pi) / 2 * n


def metres_per_px(lat: float, z: int) -> float:
    return 156543.03392 * math.cos(math.radians(lat)) / 2 ** z


def points(sc: dict) -> list[tuple[float, float]]:
    """Every coordinate a scene needs on its map."""
    out = [(sc["lat"], sc["lon"])]
    for k in ("to", "ring"):
        if sc.get(k):
            out.append((sc[k]["lat"], sc[k]["lon"]))
    out += [(p["lat"], p["lon"]) for p in sc.get("pins", [])]
    out += [(p["lat"], p["lon"]) for p in sc.get("route", [])]
    out += [(p["lat"], p["lon"]) for p in sc.get("blocks", [])]
    out += [(p["lat"], p["lon"]) for mv in sc.get("movers", []) for p in mv["route"]]
    if sc.get("swarm"):
        out += [tuple(c) for c in sc["swarm"]["box"]]
    return out


def provider(sc: dict) -> tuple[str, str]:
    return ("atlas", ATLAS) if sc.get("kind") == "atlas" else ("sat", SAT)


def tile_box(sc: dict) -> tuple[int, int, int, int]:
    """(tx0, ty0, tx1, ty1) tile range, inclusive."""
    z = int(sc.get("zoom", 16))
    mx, my = MARGIN["atlas" if sc.get("kind") == "atlas" else "satellite", sc.get("_format", "portrait")]
    if sc.get("bearing"):                      # a turned map needs the same reach on every side
        mx = my = max(mx, my)
    xy = [to_px(la, lo, z) for la, lo in points(sc)]
    hi = 2 ** z - 1
    return (max(0, int((min(x for x, _ in xy) - mx) // 256)), max(0, int((min(y for _, y in xy) - my) // 256)),
            min(hi, int((max(x for x, _ in xy) + mx) // 256)), min(hi, int((max(y for _, y in xy) + my) // 256)))


def fetch(url: str, path: Path) -> bytes | None:
    if path.exists():
        return path.read_bytes()
    for attempt in range(3):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": UA}), timeout=30) as r:
                data = r.read()
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
            return data
        except Exception:
            time.sleep(0.6 * (attempt + 1))
    return None


def build_scene(i: int, sc: dict, wd: Path, max_tiles: int) -> str:
    from io import BytesIO

    from PIL import Image

    name, tpl = provider(sc)
    z = int(sc.get("zoom", 16))
    tx0, ty0, tx1, ty1 = tile_box(sc)
    count = (tx1 - tx0 + 1) * (ty1 - ty0 + 1)
    if count > max_tiles:
        sys.exit(f"scene {i}: {count} tiles at zoom {z} is more than --max-tiles {max_tiles}; "
                 f"lower the zoom (a camera move of this length needs about one level less) or shorten the move")
    key = hashlib.sha1(tpl.encode()).hexdigest()[:8]
    jobs = [(x, y) for y in range(ty0, ty1 + 1) for x in range(tx0, tx1 + 1)]

    def get(xy):
        x, y = xy
        return fetch(tpl.format(z=z, x=x, y=y), CACHE / name / key / str(z) / str(x) / f"{y}.img")

    with ThreadPoolExecutor(4) as ex:
        got = list(ex.map(get, jobs))
    missing = sum(1 for g in got if g is None)
    if missing > count // 3:
        sys.exit(f"scene {i}: {missing} of {count} tiles could not be fetched; check the connection or the provider URL")
    img = Image.new("RGB", ((tx1 - tx0 + 1) * 256, (ty1 - ty0 + 1) * 256), (14, 14, 14))
    for (x, y), data in zip(jobs, got):
        if data:
            try:
                img.paste(Image.open(BytesIO(data)).convert("RGB"), ((x - tx0) * 256, (y - ty0) * 256))
            except Exception:
                missing += 1
    (wd / "assets" / "maps").mkdir(parents=True, exist_ok=True)
    img.save(wd / "assets" / "maps" / f"{i}.jpg", quality=88)
    (wd / "assets" / "maps" / f"{i}.json").write_text(json.dumps({"z": z, "ox": tx0 * 256, "oy": ty0 * 256, "w": img.width, "h": img.height}))
    print(f"scene {i}: {count} tiles ({missing} missing) zoom {z} -> {img.width}x{img.height}")
    return name


def main():
    wd = Path(sys.argv[1])
    max_tiles = int(sys.argv[sys.argv.index("--max-tiles") + 1]) if "--max-tiles" in sys.argv else 220
    plan = json.loads((wd / "plan.json").read_text())
    used = set()
    for i, sc in enumerate(plan["scenes"]):
        kind = sc.get("kind", "satellite")
        if kind not in MAP_KINDS or sc.get("lat") is None:
            if kind in ("satellite", "atlas"):
                sys.exit(f'scene {i}: kind "{kind}" needs lat and lon (python -I scripts/geocode.py "<place>")')
            continue
        used.add(build_scene(i, {**sc, "_format": plan.get("format", "portrait")}, wd, max_tiles))
    (wd / "out").mkdir(exist_ok=True)
    lines = []
    if "sat" in used:
        lines.append("Imagery: Esri, Maxar, Earthstar Geographics and the GIS User Community (World Imagery), unless SAT_TILES says otherwise.")
    if "atlas" in used:
        lines.append("Map data © OpenStreetMap contributors (openstreetmap.org/copyright), unless ATLAS_TILES says otherwise.")
    (wd / "out" / "credits.txt").write_text("\n".join(lines) + "\n")
    print("credits:", *lines, sep="\n  ")


if __name__ == "__main__":
    main()

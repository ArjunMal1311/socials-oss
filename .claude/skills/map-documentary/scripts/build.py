"""Write index.html (HyperFrames) for the map documentary from assets/timing.json and assets/maps/.

    python3 build.py <workdir>

Scene kinds (plan.json "kind"):
  satellite  real satellite imagery on a tilted plane; the camera flies from (lat, lon) to "to" (or pushes in). Optional:
             pins [{lat, lon, label, at}], ring {lat, lon, radius_m, label, at}, route [{lat, lon}] drawn as a line.
  atlas      a printed street map on cream paper (flat, sepia); same pins, ring and route.
  number     one giant number counting up ("big": "23", "count": 23, "unit": "minutes") over dimmed satellite imagery
             when lat and lon are given, else over black.
  photo      a public-domain photo in the workdir ("photo": "pd/x.jpg", "credit": "Name, Library of Congress") with a slow push.
  title      "title" and "kicker" on black.
Any scene can also have: place and date (a stamp at the top), caption (a line of text near the bottom, "caption_at" =
the word it appears on), and big/count/unit (a number over the map). "at" values are indexes into assets/words.json.
Vox style (plan "style": "vox") adds chips [{text, at}]: lines of caption chips at the bottom left, "[boxed]" "*red box*"
and plain words; and blocks [{lat, lon, w_m, d_m, h_m, label, label_side, at, top, rot, rise, hit_at, fall_at}]: 3D columns that rise out
of the ground, turn red at the top on hit_at and sink on fall_at. Any map scene: movers [{route, at, until or dur, hide}] (a plane
flying a route, leaving a trail) and swarm {box: [[lat, lon], [lat, lon]], n, at, land_at, land_over, seed} (planes scattered over
an area that land one by one).
Plan "format": "landscape" renders 1920x1080 instead of 1080x1920.
"""
import html
import json
import math
import os
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from tiles import metres_per_px, to_px  # noqa: E402

FORMATS = {"portrait": (1080, 1920), "landscape": (1920, 1080)}
W, H = FORMATS["portrait"]
FOCUS_Y = int(H * 0.54)                      # the point the camera looks at sits a little below the middle
CREDIT = {"sat": "Imagery: Esri, Maxar, Earthstar Geographics", "atlas": "Map data © OpenStreetMap contributors"}


def chip_html(text: str) -> str:
    """'[8 minutes later]' -> a light box, '*U.S. airspace*' -> a box with red type, anything else -> plain words."""
    out = []
    for m in re.finditer(r"\[([^\]]+)\]|\*([^*]+)\*|([^\[*]+)", text):
        box, red, plain = m.groups()
        if box:
            out.append(f'<span class="ck">{html.escape(box.strip())}</span>')
        elif red:
            out.append(f'<span class="ck red">{html.escape(red.strip())}</span>')
        elif plain.strip():
            out.append(f'<span class="pl">{html.escape(plain.strip())}</span>')
    return "".join(out)


PLANE = ('<svg viewBox="0 0 24 24" width="44" height="44"><path d="M12 1.5c.9 0 1.4 1.2 1.4 2.6V9l7.6 4.4v2.1l-7.6-2.3v4.9l2.4 1.8'
         'v1.6L12 20.6l-3.8.9v-1.6l2.4-1.8v-4.9L3 15.5v-2.1L10.6 9V4.1c0-1.4.5-2.6 1.4-2.6z"/></svg>')


def mover_segments(pts: list, dur: float) -> list[dict]:
    """The legs of a route as [{x, y (start), x1, y1 (end), rot (icon heading, degrees), t (start offset), d (seconds)}],
    timed in proportion to their length, so the plane flies at one speed."""
    legs = [(a, b, math.hypot(b[0] - a[0], b[1] - a[1])) for a, b in zip(pts, pts[1:])]
    total = sum(n for _, _, n in legs) or 1
    out, t = [], 0.0
    for a, b, n in legs:
        d = dur * n / total
        out.append({"x": round(a[0], 1), "y": round(a[1], 1), "x1": round(b[0], 1), "y1": round(b[1], 1),
                    "rot": round(math.degrees(math.atan2(b[1] - a[1], b[0] - a[0])) + 90, 1), "t": round(t, 3), "d": round(d, 3)})
        t += d
    return out


def block_h(b: dict, mpp: float, zk: float) -> float:
    return b["h_m"] / mpp * zk


def block_html(i: int, j: int, b: dict, x: float, y: float, mpp: float, zk: float) -> str:
    """A box standing on the map: footprint w_m x d_m, height h_m (heights are scaled up by zk, because the camera's
    2D zoom does not stretch the third axis)."""
    w, d = b.get("w_m", 20) / mpp, b.get("d_m", 20) / mpp
    h = block_h(b, mpp, zk)
    top = " acc" if b.get("top") else ""
    return (f'<div class="blk" id="bk{i}_{j}" data-rot="{b.get("rot", 0)}" style="left:{x - w / 2:.0f}px;top:{y - d / 2:.0f}px;width:{w:.0f}px;height:{d:.0f}px">'
            f'<i class="f tp{top}" style="width:{w:.0f}px;height:{d:.0f}px;transform:translateZ({h:.0f}px)"></i>'
            f'<i class="f s" style="top:{d - h:.0f}px;width:{w:.0f}px;height:{h:.0f}px;transform-origin:50% 100%;transform:rotateX(-90deg)"></i>'
            f'<i class="f n" style="top:{-h:.0f}px;width:{w:.0f}px;height:{h:.0f}px;transform-origin:50% 100%;transform:rotateX(-90deg)"></i>'
            f'<i class="f w" style="left:{-h:.0f}px;width:{h:.0f}px;height:{d:.0f}px;transform-origin:100% 50%;transform:rotateY(90deg)"></i>'
            f'<i class="f e" style="left:{w:.0f}px;width:{h:.0f}px;height:{d:.0f}px;transform-origin:0 50%;transform:rotateY(-90deg)"></i>'
            '</div>')
MAP_KINDS = ("satellite", "atlas", "number", "title")
TILT = {"satellite": [44, 54], "number": [34, 40], "title": [34, 40], "atlas": [0, 0]}


def tilt_pair(sc: dict) -> list[float]:
    t = sc.get("tilt", TILT.get(sc["kind"], [0, 0]))
    return [t, t] if isinstance(t, (int, float)) else t


def camera(sc: dict, m: dict) -> tuple[dict, dict]:
    z = m["z"]
    a = to_px(sc["lat"], sc["lon"], z)
    b = to_px(sc["to"]["lat"], sc["to"]["lon"], z) if sc.get("to") else a
    s = sc.get("scale", [1.0, 1.0 if sc.get("to") else 1.18])
    s0, s1 = (s, s) if isinstance(s, (int, float)) else s

    def f(p, k):
        return {"x": round(W / 2 - k * (p[0] - m["ox"]), 1), "y": round(FOCUS_Y - k * (p[1] - m["oy"]), 1), "s": k}
    return f(a, s0), f(b, s1)


def plane_html(i: int, sc: dict, m: dict, words: list, t0: float, zk: float = 1) -> tuple[str, dict]:
    """The map plane with its pins, ring and route, plus the cue times for them."""
    z = m["z"]

    def px(o):
        x, y = to_px(o["lat"], o["lon"], z)
        return x - m["ox"], y - m["oy"]
    parts, cue = [], {"pins": [], "ring": None, "route": None, "blocks": []}
    if sc.get("route"):
        pts = [px(p) for p in sc["route"]]
        d = "M" + " L".join(f"{x:.0f} {y:.0f}" for x, y in pts)
        parts.append(f'<svg class="rt" width="{m["w"]}" height="{m["h"]}" viewBox="0 0 {m["w"]} {m["h"]}">'
                     f'<path id="rt{i}" pathLength="1" d="{d}"/></svg>')
        cue["route"] = words[sc["route_at"]]["s"] if "route_at" in sc else t0 + 0.4
    if sc.get("ring"):
        r = sc["ring"]
        cx, cy = px(r)
        rad = r.get("radius_m", 150) / metres_per_px(r["lat"], z)
        parts.append(f'<div class="ring" id="rg{i}" style="left:{cx - rad:.0f}px;top:{cy - rad:.0f}px;width:{2 * rad:.0f}px;height:{2 * rad:.0f}px"></div>')
        if r.get("label"):
            parts.append(f'<div class="rl" id="rl{i}" style="left:{cx:.0f}px;top:{cy - rad - 16:.0f}px">{html.escape(r["label"])}</div>')
        cue["ring"] = words[r["at"]]["s"] if "at" in r else t0 + 0.5
    for j, p in enumerate(sc.get("pins", [])):
        x, y = px(p)
        # an invisible anchor on the map; the dot and label are drawn flat on screen at its projected point (motion.js)
        parts.append(f'<div class="pin" id="pn{i}_{j}" style="left:{x:.0f}px;top:{y:.0f}px"></div>')
        cue["pins"].append(words[p["at"]]["s"] if "at" in p else t0 + 0.4 + 0.3 * j)
    def when(o, key, default=None):
        return words[o[key]]["s"] if key in o else default
    for j, b in enumerate(sc.get("blocks", [])):
        x, y = px(b)
        parts.append(block_html(i, j, b, x, y, metres_per_px(b["lat"], z), zk))
        cue["blocks"].append({"rise": when(b, "at", t0 + 0.5) if b.get("rise", True) else t0, "grow": b.get("rise", True),
                              "hit": when(b, "hit_at"), "fall": when(b, "fall_at")})
    cue["movers"], cue["swarm"] = [], None
    for j, mv in enumerate(sc.get("movers", [])):
        pts = [px(q) for q in mv["route"]]
        # one line per leg, collapsed onto its start; motion.js moves each end point with the plane, so the trail
        # always ends exactly under the icon
        legs = "".join(f'<line id="tr{i}_{j}_{k}" x1="{a[0]:.1f}" y1="{a[1]:.1f}" x2="{a[0]:.1f}" y2="{a[1]:.1f}"/>'
                       for k, (a, b) in enumerate(zip(pts, pts[1:])))
        parts.append(f'<svg class="rt tr" width="{m["w"]}" height="{m["h"]}" viewBox="0 0 {m["w"]} {m["h"]}">{legs}</svg>')
        parts.append(f'<div class="mvp" id="mv{i}_{j}"><div class="rot">{PLANE}</div></div>')
        t = when(mv, "at", t0 + 0.3)
        dur = max(0.3, when(mv, "until") - t) if "until" in mv else mv.get("dur", 2.5)
        cue["movers"].append({"t": t, "dur": dur, "hide": mv.get("hide", False), "segs": mover_segments(pts, dur)})
    if sc.get("swarm"):
        import random
        sw = sc["swarm"]
        rnd = random.Random(sw.get("seed", 7))
        (x0, y0), (x1, y1) = px({"lat": sw["box"][0][0], "lon": sw["box"][0][1]}), px({"lat": sw["box"][1][0], "lon": sw["box"][1][1]})
        pts = [[round(rnd.uniform(min(x0, x1), max(x0, x1)), 1), round(rnd.uniform(min(y0, y1), max(y0, y1)), 1), rnd.randint(0, 359)]
               for _ in range(sw.get("n", 60))]
        for k, q in enumerate(pts):
            parts.append(f'<div class="swp" id="sw{i}_{k}" style="left:{q[0]}px;top:{q[1]}px"><div class="rot" style="transform:rotate({q[2]}deg)">{PLANE}</div></div>')
        cue["swarm"] = {"t": when(sw, "at", t0 + 0.3), "land": when(sw, "land_at"), "over": sw.get("land_over", 2.2), "n": len(pts)}
    kind = "atlas" if sc["kind"] == "atlas" else "sat"
    img = f'<img class="plane {kind}" id="pl{i}" src="assets/maps/{i}.jpg" width="{m["w"]}" height="{m["h"]}">'
    over = f'<div class="over" style="width:{m["w"]}px;height:{m["h"]}px">' + "".join(parts) + "</div>"
    return f'<div class="cam" id="cm{i}">{img}{over}</div>', cue


def main():
    global W, H, FOCUS_Y
    wd = Path(sys.argv[1])
    t = json.loads((wd / "assets" / "timing.json").read_text())
    words, scenes, dur = t["words"], t["scenes"], t["duration"]
    AC = t.get("accent", "#E63B2E")
    fmt = t.get("format", "portrait")
    if fmt not in FORMATS:
        sys.exit(f'format "{fmt}": use portrait or landscape')
    W, H = FORMATS[fmt]
    FOCUS_Y = int(H * (0.54 if fmt == "portrait" else 0.56))
    vox = t.get("style") == "vox"
    big_max = {("portrait", False): 940, ("portrait", True): 860, ("landscape", False): 1700, ("landscape", True): 1100}[(fmt, vox)]
    divs, cues = [], []
    for i, sc in enumerate(scenes):
        sc.setdefault("kind", "satellite")
        kind = sc["kind"]
        t0, t1 = sc["t0"], sc["t1"]
        cue = {"i": i, "kind": kind, "t0": t0, "t1": t1, "at": sc["at_t"], "tilt": [0, 0], "pins": [], "ring": None, "route": None,
               "count": sc.get("count"), "from": sc.get("count_from", 0), "big": str(sc.get("big", "")),
               "cap": words[sc["caption_at"]]["s"] if "caption_at" in sc else t0 + 0.35}
        inner = ""
        mp = wd / "assets" / "maps" / f"{i}.json"
        has_map = kind in MAP_KINDS and sc.get("lat") is not None
        if kind in ("satellite", "atlas") and not has_map:
            sys.exit(f'scene {i}: kind "{kind}" needs lat and lon')
        if has_map:
            if not mp.exists():
                sys.exit(f"scene {i}: assets/maps/{i}.json is missing; run tiles.py first")
            m = json.loads(mp.read_text())
            cue["from_cam"], cue["to_cam"] = camera(sc, m)
            cue["tilt"] = tilt_pair(sc)
            bg = sc.get("bearing", 0)
            cue["bearing"] = [bg, bg] if isinstance(bg, (int, float)) else bg
            tilted = max(cue["tilt"]) > 20
            zk = (1.32 if tilted else 1) * (cue["from_cam"]["s"] + cue["to_cam"]["s"]) / 2
            plane, extra = plane_html(i, sc, m, words, t0, zk)
            cue.update(extra)
            cue["fly"] = bool(sc.get("to"))
            inner += f'<div class="mapwrap"><div class="tilt" id="tl{i}"><div class="holder" id="hd{i}">{plane}</div></div></div>'
            for j, b in enumerate(sc.get("blocks", [])):
                if b.get("label"):
                    bx, by = to_px(b["lat"], b["lon"], m["z"])
                    side = {"left": " l", "right": " r"}.get(b.get("label_side"), "")
                    inner += (f'<div class="bkl{side}" id="bl{i}_{j}" data-s="{i}" data-b="{j}" data-x="{bx - m["ox"]:.1f}" data-y="{by - m["oy"]:.1f}" '
                              f'data-h="{block_h(b, metres_per_px(b["lat"], m["z"]), zk):.1f}"><b>{html.escape(b["label"])}</b></div>')
            for j, pn in enumerate(sc.get("pins", [])):
                red = " red" if pn.get("red") else ""
                ax, ay = to_px(pn["lat"], pn["lon"], m["z"])
                inner += (f'<div class="pinx{red}" id="px{i}_{j}" data-s="{i}" data-x="{ax - m["ox"]:.1f}" data-y="{ay - m["oy"]:.1f}"><div class="pop"><i></i>'
                          f'<b>{html.escape(pn.get("label", ""))}</b></div></div>')
            inner += '<div class="haze"></div>' if cue["tilt"][1] > 20 else ""
            if kind in ("number", "title") or sc.get("dim"):
                inner += f'<div class="dim" style="opacity:{sc.get("dim", .55)}"></div>'
            if vox:
                inner += '<div class="ts t"></div><div class="ts b"></div>'
                src = "atlas" if kind == "atlas" else "sat"
                own = os.environ.get("ATLAS_TILES" if src == "atlas" else "SAT_TILES")
                note = t.get("credit_" + src, "" if own else CREDIT[src])
                if sc.get("blocks"):
                    note += " · 3D: simplified"
                if sc.get("movers"):
                    note += " · routes simplified"
                inner += f'<div class="cr">{html.escape(note)}</div>' if note else ""
        if kind == "photo":
            src = sc.get("photo", "")
            if not (wd / src).is_file():
                sys.exit(f'scene {i}: photo "{src}" not found in the workdir')
            inner += f'<img class="photo" id="ph{i}" src="{html.escape(src)}">'
            if sc.get("credit"):
                inner += f'<div class="credit">{html.escape(sc["credit"])}</div>'
        if kind == "title":
            inner += (f'<div class="kick" id="kk{i}">{html.escape(sc.get("kicker", ""))}</div>'
                      f'<div class="ttl" id="tt{i}">{html.escape(sc.get("title", ""))}</div>')
        if sc.get("place") or sc.get("date"):
            inner += (f'<div class="stampbox" id="pb{i}"><span class="place">{html.escape(sc.get("place", ""))}</span>'
                      f'<span class="date">{html.escape(sc.get("date", ""))}</span></div>')
        if sc.get("big"):
            unit = f'<div class="unit" id="un{i}">{html.escape(sc["unit"])}</div>' if sc.get("unit") else ""
            inner += (f'<div class="numbox" id="nb{i}"><div class="big" id="bg{i}" data-max="{big_max}">{html.escape(str(sc["big"]))}</div>'
                      f'{unit}</div>')
        chips = list(sc.get("chips", []))
        if vox and sc.get("caption"):
            chips.append({"text": sc["caption"], "at": sc.get("caption_at", sc["span"][0])})
        elif sc.get("caption"):
            inner += f'<div class="cap" id="cp{i}">{html.escape(sc["caption"])}</div>'
        if chips:
            chips.sort(key=lambda c: c.get("at", 0))
            inner += '<div class="chips">' + "".join(f'<div class="cl" id="cl{i}_{k}">{chip_html(c["text"])}</div>'
                                                     for k, c in enumerate(chips)) + "</div>"
            cue["chips"] = [words[c["at"]]["s"] if "at" in c else t0 + 0.3 for c in chips]
        cls = "scene light" if kind == "atlas" else "scene"
        divs.append(f'<div class="{cls}" id="s{i}">{inner}</div>')
        cues.append(cue)
    skill = Path(__file__).resolve().parent
    page = (skill / "page.html").read_text()
    root = fmt + (" vox" if vox else "")
    for k, v in {"__ROOT__": root, "__W__": W, "__H__": H, "__DUR__": dur, "__AC__": AC, "__FOCUS__": round(FOCUS_Y / H * 100, 1),
                 "__SCENES__": "".join(divs), "__CUES__": json.dumps(cues), "__MOTION__": (skill / "motion.js").read_text()}.items():
        page = page.replace(k, str(v))
    (wd / "index.html").write_text(page)
    print("wrote index.html", len(scenes), "scenes", dur, "s")


if __name__ == "__main__":
    main()

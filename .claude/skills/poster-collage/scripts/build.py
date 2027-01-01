"""Write index.html (HyperFrames) for the poster collage from assets/timing.json.

    python3 build.py <workdir>

Every phrase gets its own 1980s poster scene behind you (you are cut out and stay in front):
  sunset  purple-to-orange sky, a striped sun, a pink-lined horizon, palm silhouettes
  glow    black with a deep red glow behind you
  burst   orange and yellow sunburst rays
  city    sunset sky with a skyline silhouette
  teal    teal-to-pink sky, striped sun, palms
Each scene: a small spaced label, the key words big in condensed type with a 3D extrude, an optional italic line under it.
Captions at the bottom in condensed caps. finish.py adds film grain and a 16 fps cadence.
"""
import html
import json
import random
import re
import sys
from pathlib import Path

W, H = 1080, 1920


def tidy(w):
    return re.sub(r"[^\w?'!$%.,-]", "", w).rstrip(".,")


def palm(x, y, s, flip):
    """A palm silhouette: a curved trunk and eight fronds."""
    k = -1 if flip else 1
    top_x, top_y = x + k * 40 * s, y - 520 * s
    fr = "".join(
        f'<path transform="translate({top_x:.0f},{top_y:.0f}) rotate({a * k}) scale({s * k:.2f},{s:.2f})" '
        f'd="M0 0 C 90 -70 200 -60 300 10 C 200 -20 110 -10 0 0 Z"/>'
        for a in (-160, -125, -95, -60, -25, 10, 35, 70))
    trunk = (f'<path d="M{x} {y} C {x + k * 10 * s:.0f} {y - 200 * s:.0f}, {x + k * 30 * s:.0f} {y - 380 * s:.0f}, {top_x:.0f} {top_y:.0f}" '
             f'stroke-width="{22 * s:.0f}" fill="none" stroke="#12031f"/>')
    return trunk + fr


def sun(cx, cy, r, c1, c2, gid):
    stripes = "".join(f'<rect x="{cx - r}" y="{cy + 20 + k * k * 9 + k * 18}" width="{2 * r}" height="{6 + k * 3}" fill="black"/>' for k in range(8))
    return (f'<defs><linearGradient id="sg{gid}" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="{c1}"/><stop offset="1" stop-color="{c2}"/></linearGradient>'
            f'<mask id="sm{gid}"><rect width="{W}" height="{H}" fill="white"/>{stripes}</mask></defs>'
            f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="url(#sg{gid})" mask="url(#sm{gid})"/>')


def sky(stops, gid):
    s = "".join(f'<stop offset="{o}" stop-color="{c}"/>' for o, c in stops)
    return f'<defs><linearGradient id="sk{gid}" x1="0" y1="0" x2="0" y2="1">{s}</linearGradient></defs><rect width="{W}" height="{H}" fill="url(#sk{gid})"/>'


def horizon(y, line):
    lines = "".join(f'<line x1="0" x2="{W}" y1="{y + 14 + k * k * 7 + k * 10}" y2="{y + 14 + k * k * 7 + k * 10}" stroke="{line}" '
                    f'stroke-width="{2 + k * 0.6:.1f}" opacity=".75"/>' for k in range(12))
    return f'<rect y="{y}" width="{W}" height="{H - y}" fill="#12031f"/>{lines}'


def backdrop(kind, gid):
    if kind == "glow":
        return '<div class="bd" style="background: radial-gradient(ellipse 60% 42% at 50% 50%, #d0123f 0%, #7a0a26 38%, #120206 75%, #050102 100%)"></div>'
    if kind == "burst":
        return ('<div class="bd" style="background: radial-gradient(circle at 50% 46%, rgba(255,230,120,.95) 0%, rgba(255,190,60,.5) 22%, rgba(0,0,0,0) 48%),'
                ' repeating-conic-gradient(from 0deg at 50% 46%, #ff7a12 0deg 7deg, #ffb52e 7deg 14deg)"></div>')
    if kind == "city":
        rnd = random.Random(gid)
        x, b = 0, []
        while x < W:
            w, h = rnd.randint(50, 120), rnd.randint(120, 420)
            b.append(f'<rect x="{x}" y="{1250 - h}" width="{w}" height="{h + 700}" />')
            x += w + rnd.randint(-6, 4)
        svg = (sky([(0, "#1b0533"), (.35, "#7a1766"), (.55, "#ee3d6b"), (.66, "#ffa040")], gid) + sun(540, 1060, 300, "#ffe45c", "#ff6a2f", gid)
               + f'<g fill="#1a0526">{"".join(b)}</g>')
        return f'<div class="bd"><svg viewBox="0 0 {W} {H}" preserveAspectRatio="xMidYMid slice">{svg}</svg></div>'
    teal = kind == "teal"
    stops = [(0, "#071f2e"), (.32, "#0f5a6b"), (.5, "#2fb6b0"), (.62, "#ff7aa0")] if teal else [(0, "#170430"), (.32, "#5e1263"), (.5, "#dd3473"), (.64, "#ff9a3c")]
    svg = (sky(stops, gid) + sun(540, 1040, 330, "#ffd86b" if teal else "#ffe95e", "#ff4f8a" if teal else "#ff6f2a", gid)
           + horizon(1150, "#3fe0ff" if teal else "#ff3fa4")
           + f'<g fill="#12031f">{palm(60, 1300, 1.15, False)}{palm(1030, 1260, 0.95, True)}</g>')
    return f'<div class="bd"><svg viewBox="0 0 {W} {H}" preserveAspectRatio="xMidYMid slice">{svg}</svg></div>'


def main():
    wd = Path(sys.argv[1])
    t = json.loads((wd / "assets" / "timing.json").read_text())
    words, groups, dur = t["words"], t["groups"], t["duration"]
    CAP_Y = t.get("caption_y", 0.80)
    say = lambda r: " ".join(tidy(words[i]["w"]) for i in range(r[0], r[1] + 1)) if r else ""
    scenes, heads, caps, cues = [], [], [], []
    for gi, g in enumerate(groups):
        kind = g.get("bg", "sunset")
        scenes.append(f'<div id="bg{gi}" class="scene">{backdrop(kind, gi)}</div>')
        pink = kind in ("glow", "teal")
        heads.append(f'<div id="hd{gi}" class="head"><div class="lab">{html.escape(say(g.get("label")).upper())}</div>'
                     f'<div class="big{" pink" if pink else ""}">{html.escape(say(g.get("big")).upper())}</div>'
                     f'<div class="sub">{html.escape(say(g.get("sub")))}</div></div>')
        bs = words[g["big"][0]]["s"] if g.get("big") else g["t0"]
        cues.append({"k": "scene", "id": f"bg{gi}", "h": f"hd{gi}", "t": round(g["t0"], 3), "t1": round(g["t1"], 3),
                     "big": round(max(g["t0"], bs - 0.05), 3), "sub": round(words[g["sub"][0]]["s"], 3) if g.get("sub") else None, "first": gi == 0})
    cur, lines = [], []
    for i, w in enumerate(words):
        if cur and (len(cur) == 4 or w["s"] - words[cur[-1]]["e"] > 0.2 or re.search(r"[.!?,]$", words[cur[-1]]["w"])):
            lines.append(cur)
            cur = []
        cur.append(i)
    if cur:
        lines.append(cur)
    plates = []
    for ci, c in enumerate(lines):
        caps.append(f'<div id="cp{ci}" class="cap" style="top:{CAP_Y * 100:.1f}%">' +
                    "".join(f'<span id="c{i}" class="cw">{html.escape(tidy(words[i]["w"]).upper())}</span>' for i in c) + "</div>")
        plates.append({"k": "cp", "id": f"cp{ci}", "t": round(max(0.0, words[c[0]]["s"] - 0.02), 3), "t1": round(words[c[-1]]["e"] + 0.3, 3)})
        cues += [{"k": "cw", "id": f"c{i}", "t": round(words[i]["s"], 3)} for i in c]
    for a, b in zip(plates, plates[1:]):
        a["t1"] = min(a["t1"], b["t"])
    cues += plates

    page = f"""<!doctype html>
<html lang="en"><head><meta charset="UTF-8" />
<meta name="viewport" content="width={W}, height={H}" />
<title>poster collage</title>
<script src="https://cdn.jsdelivr.net/npm/gsap@3.14.2/dist/gsap.min.js"></script>
<style>
@font-face {{ font-family: "Anton"; src: url("fonts/Anton.ttf") format("truetype"); }}
@font-face {{ font-family: "ISerif"; src: url("fonts/InstrumentSerif-Italic.ttf") format("truetype"); font-style: italic; }}
body {{ margin: 0; background: #12031f; }}
#root {{ position: relative; width: 100%; height: 100%; overflow: hidden; background: #12031f; color: #FFE9C7; }}
.vid {{ position: absolute; inset: 0; width: 100%; height: 100%; object-fit: cover; }}
.layer, .scene, .bd {{ position: absolute; inset: 0; }}
.scene {{ opacity: 0; }}
.bd svg {{ width: 100%; height: 100%; display: block; }}
.head {{ position: absolute; left: 50px; right: 50px; top: 8.5%; text-align: center; opacity: 0; }}
.lab {{ font-family: Anton; font-size: 40px; letter-spacing: .08em; color: #FFE9C7; text-shadow: 0 2px 10px rgba(0,0,0,.5); min-height: 50px; opacity: 0; }}
.big {{ font-family: Anton; font-size: 190px; line-height: 1.02; letter-spacing: .01em; white-space: nowrap; margin-top: 8px; opacity: 0;
  background: linear-gradient(to bottom, #FFF27A 0%, #FFD23F 45%, #FF9A1F 100%); -webkit-background-clip: text; background-clip: text; color: transparent;
  filter: drop-shadow(3px 3px 0 #a3102b) drop-shadow(3px 3px 0 #a3102b) drop-shadow(3px 3px 0 #7a0a20) drop-shadow(0 10px 18px rgba(0,0,0,.45)); }}
.big.pink {{ background: linear-gradient(to bottom, #FFD1E6 0%, #FF6FAE 50%, #E8306E 100%); -webkit-background-clip: text; background-clip: text;
  filter: drop-shadow(3px 3px 0 #3a0a55) drop-shadow(3px 3px 0 #3a0a55) drop-shadow(3px 3px 0 #22053a) drop-shadow(0 10px 18px rgba(0,0,0,.45)); }}
.sub {{ font-family: ISerif; font-style: italic; font-size: 64px; color: #FFE9C7; text-shadow: 0 3px 12px rgba(0,0,0,.6); margin-top: 6px; opacity: 0; }}
.cap {{ position: absolute; left: 50%; transform: translate(-50%, -50%); white-space: nowrap; opacity: 0; font-family: Anton; font-size: 52px;
  letter-spacing: .03em; color: #FFE08A; text-shadow: 2px 2px 0 #3a0a10, 0 4px 14px rgba(0,0,0,.7); }}
.cw {{ display: none; margin: 0 .14em; }}
</style></head>
<body>
<div id="root" data-composition-id="main" data-start="0" data-width="{W}" data-height="{H}" data-duration="{dur}">
  <div id="scenes" class="layer">{"".join(scenes)}</div>
  <div id="heads" class="layer">{"".join(heads)}</div>
  <video id="person" class="vid" src="assets/person.webm" data-start="0" data-duration="{dur}" data-track-index="1" muted playsinline></video>
  <div class="layer">{"".join(caps)}</div>
</div>
<script>
const CUES = {json.dumps(cues)};
function fit() {{
  document.querySelectorAll(".big").forEach(el => {{
    const w = el.scrollWidth;
    if (w > 0.9 * {W}) el.style.fontSize = Math.floor(190 * 0.9 * {W} / w) + "px";
  }});
}}
function build() {{
  fit();
  const tl = gsap.timeline({{ paused: true }});
  for (const c of CUES) {{
    const el = c.id ? document.getElementById(c.id) : null;
    if (c.k === "scene") {{
      const h = document.getElementById(c.h);
      if (c.first) tl.set(el, {{ opacity: 1 }}, 0);
      else tl.fromTo(el, {{ opacity: 0, scale: 1.18, filter: "blur(12px)" }}, {{ opacity: 1, scale: 1, filter: "blur(0px)", duration: 0.22, ease: "power3.out", immediateRender: false }}, c.t);
      tl.fromTo(el, {{ scale: 1 }}, {{ scale: 1.06, duration: Math.max(0.1, c.t1 - c.t - 0.22), ease: "none", immediateRender: false }}, c.t + 0.22);
      tl.set(el, {{ opacity: 0 }}, c.t1);
      tl.set(h, {{ opacity: 1 }}, c.t);
      tl.fromTo(h.querySelector(".lab"), {{ opacity: 0, y: -12 }}, {{ opacity: 1, y: 0, duration: 0.15, immediateRender: false }}, c.t);
      tl.fromTo(h.querySelector(".big"), {{ opacity: 0, scale: 1.4, y: 30 }}, {{ opacity: 1, scale: 1, y: 0, duration: 0.2, ease: "back.out(1.8)", immediateRender: false }}, c.big);
      if (c.sub !== null) tl.fromTo(h.querySelector(".sub"), {{ opacity: 0, y: 14 }}, {{ opacity: 1, y: 0, duration: 0.15, immediateRender: false }}, c.sub);
      tl.set(h, {{ opacity: 0 }}, c.t1);
    }} else if (c.k === "cp") {{
      tl.set(el, {{ opacity: 1 }}, c.t);
      tl.set(el, {{ opacity: 0 }}, c.t1);
    }} else if (c.k === "cw") {{
      tl.set(el, {{ display: "inline-block" }}, c.t);
    }}
  }}
  tl.to({{}}, {{ duration: 0.01 }}, {dur} - 0.01);
  window.__timelines["main"] = tl;
}}
document.fonts.load('400 100px Anton').then(() => document.fonts.load('italic 60px ISerif')).then(() => document.fonts.ready).then(build);
</script>
</body></html>
"""
    (wd / "index.html").write_text(page)
    print("wrote index.html", len(cues), "cues", dur, "s")


if __name__ == "__main__":
    main()

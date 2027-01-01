"""Write index.html (HyperFrames) for the layer edit from assets/timing.json.

    python3 build.py <workdir>

Every beat has a mode:
  behind  you in your room; a chrome-silver condensed word behind your head; an optional line graphic in the room behind it
          ("graphic": "wave" | "radar" | "gauge")
  plain   you in your room, captions only (and the optional graphic)
  scene   a dark striped curtain with a diagonal light: a small label, big silver words as you say them, glass pills ("pills")
Any beat can carry a "plate": a small dark glass pill with a dot that slides in beside your head on the key word.
Captions: the words in small caps as you say them; the key word drops in under them, big, in serif italic.
"""
import html
import json
import math
import re
import sys
from pathlib import Path

W, H = 1080, 1920


def tidy(w):
    return re.sub(r"[^\w?'!$%.,-]", "", w).rstrip(".,")


def graphic(kind, gi, y):
    if kind == "wave":
        pts = " ".join(f"{x},{y + 60 * math.sin(x / 95):.0f}" for x in range(-40, W + 60, 20))
        return f'<svg id="gx{gi}" class="gx" viewBox="0 0 {W} {H}"><polyline pathLength="1" points="{pts}"/></svg>'
    if kind == "radar":
        return (f'<svg id="gx{gi}" class="gx" viewBox="0 0 {W} {H}"><g transform="translate({W / 2:.0f},{y:.0f})">'
                f'<circle r="420" class="dot"/><circle r="300" class="dot"/><g class="sw"><path class="sweep" d="M0 0 L 420 0 A 420 420 0 0 0 297 -297 Z"/></g></g></svg>')
    if kind == "gauge":
        ticks = "".join(f'<line x1="0" y1="-430" x2="0" y2="-{400 if k % 3 else 385}" transform="rotate({a})"/>'
                        for k, a in enumerate(range(-70, 71, 10)))
        return (f'<svg id="gx{gi}" class="gx" viewBox="0 0 {W} {H}"><g transform="translate({W / 2:.0f},{y + 380:.0f})">{ticks}'
                f'<path pathLength="1" class="arc" d="M -404 -147 A 430 430 0 0 1 404 -147"/></g></svg>')
    return ""


def main():
    wd = Path(sys.argv[1])
    t = json.loads((wd / "assets" / "timing.json").read_text())
    words, groups, dur = t["words"], t["groups"], t["duration"]
    BLUE = t.get("color", "#5AB8FF")
    CAP_Y = t.get("caption_y", 0.7)
    HEAD_MIN = 0.25
    big = {i for g in groups for i in (g.get("big") or [])}
    say = lambda ix: " ".join(tidy(words[i]["w"]) for i in ix)
    L = {"room": [], "behind": [], "front": [], "scene": [], "cap": []}
    cues = []

    for gi, g in enumerate(groups):
        mode = g.get("mode", "behind")
        t0, t1 = round(g["t0"], 3), round(g["t1"], 3)
        s0, s1 = g["span"]
        ht = g.get("head_top", t.get("head_top", 0.2))
        shift = max(0.0, HEAD_MIN - ht) if mode != "scene" else 0.0
        top_y = min(0.45, max(ht, HEAD_MIN) - 0.02)
        cues.append({"k": "mode", "m": mode, "t": t0, "t1": t1, "y": round(shift * H)})
        if g.get("graphic") and mode != "scene":
            L["room"].append(graphic(g["graphic"], gi, top_y * H))
            cues.append({"k": "gx", "id": f"gx{gi}", "g": g["graphic"], "t": t0, "t1": t1})
        if mode == "behind" and g.get("big"):
            L["behind"].append(f'<div id="bw{gi}" class="bw" style="top:{top_y * 100:.1f}%"><div class="word">{html.escape(say(g["big"]).upper())}</div></div>')
            cues.append({"k": "bw", "id": f"bw{gi}", "t": round(max(t0, words[g["big"][0]]["s"] - 0.06), 3), "t1": t1})
        if mode == "scene":
            first = (g.get("big") or [s1])[0]
            label = say(range(s0, first)).upper()
            bigw = "".join(f'<span id="sw{gi}_{i}" class="sw">{html.escape(tidy(words[i]["w"]).upper())}</span>' for i in (g.get("big") or []))
            pills = "".join(f'<div class="pill sp" style="left:{[90, 520, 140, 560][k % 4]}px;top:{[1180, 1290, 1420, 1520][k % 4]}px"><i></i>{html.escape(p)}</div>'
                            for k, p in enumerate(g.get("pills", [])[:4]))
            L["scene"].append(f'<div id="sc{gi}" class="scene"><div class="lab">{html.escape(label)}</div><div class="sbig">{bigw}</div>{pills}</div>')
            cues.append({"k": "scene", "id": f"sc{gi}", "t": t0, "t1": t1})
            cues += [{"k": "sw", "id": f"sw{gi}_{i}", "t": round(words[i]["s"], 3)} for i in (g.get("big") or [])]
        if g.get("plate"):
            at = (g.get("big") or [s0])[0]
            L["front"].append(f'<div id="pl{gi}" class="pill plate" style="top:{(max(ht, HEAD_MIN) + 0.1) * 100:.1f}%"><i></i>{html.escape(g["plate"])}</div>')
            cues.append({"k": "plate", "id": f"pl{gi}", "t": round(min(words[at]["s"] + 0.1, t1 - 0.3), 3), "t1": t1})

    gid = {i: gi for gi, g in enumerate(groups) for i in range(g["span"][0], g["span"][1] + 1)}
    cur, lines = [], []
    for i, w in enumerate(words):
        if cur and (len(cur) == 4 or gid.get(i) != gid.get(cur[-1]) or w["s"] - words[cur[-1]]["e"] > 0.2 or re.search(r"[.!?,]$", words[cur[-1]]["w"])):
            lines.append(cur)
            cur = []
        cur.append(i)
    if cur:
        lines.append(cur)
    plates = []
    for ci, c in enumerate(lines):
        if groups[gid.get(c[0], 0)].get("mode") == "scene":
            continue
        small = "".join(f'<span id="c{i}" class="cw">{html.escape(tidy(words[i]["w"]).upper())}</span>' for i in c if i not in big)
        it = "".join(f'<span id="c{i}" class="ci">{html.escape(tidy(words[i]["w"]).lower())}</span>' for i in c if i in big)
        L["cap"].append(f'<div id="cp{ci}" class="cap" style="top:{CAP_Y * 100:.1f}%"><div class="sm">{small}</div><div class="it">{it}</div></div>')
        plates.append({"k": "cp", "id": f"cp{ci}", "t": round(max(0.0, words[c[0]]["s"] - 0.02), 3),
                       "t1": round(min(words[c[-1]]["e"] + 0.3, groups[gid.get(c[0], 0)]["t1"]), 3)})   # never into the next beat
        cues += [{"k": "ck" if i in big else "cw", "id": f"c{i}", "t": round(words[i]["s"], 3)} for i in c]
    for a, b in zip(plates, plates[1:]):
        a["t1"] = min(a["t1"], b["t"])
    cues += plates

    page = f"""<!doctype html>
<html lang="en"><head><meta charset="UTF-8" />
<meta name="viewport" content="width={W}, height={H}" />
<title>layer edit</title>
<script src="https://cdn.jsdelivr.net/npm/gsap@3.14.2/dist/gsap.min.js"></script>
<style>
@font-face {{ font-family: "Inter"; src: url("fonts/Inter.ttf") format("truetype"); font-weight: 100 900; }}
@font-face {{ font-family: "Anton"; src: url("fonts/Anton.ttf") format("truetype"); }}
@font-face {{ font-family: "ISerif"; src: url("fonts/InstrumentSerif-Italic.ttf") format("truetype"); font-style: italic; }}
body {{ margin: 0; background: #111; }}
#root {{ position: relative; width: 100%; height: 100%; overflow: hidden; background: #111; font-family: Inter, sans-serif; color: #fff; }}
.vid {{ position: absolute; inset: 0; width: 100%; height: 100%; object-fit: cover; }}
.layer, .mv {{ position: absolute; inset: 0; }}
#pw {{ -webkit-mask-image: linear-gradient(to bottom, transparent 0%, #000 8%); }}
.gx {{ position: absolute; inset: 0; width: 100%; height: 100%; overflow: visible; opacity: 0; }}
.gx polyline, .gx .arc {{ fill: none; stroke: rgba(255,255,255,.85); stroke-width: 3; stroke-dasharray: 1; stroke-dashoffset: 1; filter: drop-shadow(0 0 8px rgba(255,255,255,.6)); }}
.gx .dot {{ fill: none; stroke: rgba(255,255,255,.35); stroke-width: 2; stroke-dasharray: 3 9; }}
.gx .sweep {{ fill: rgba(255,255,255,.22); }}
.gx line {{ stroke: rgba(255,255,255,.7); stroke-width: 3; }}
.bw {{ position: absolute; left: 0; width: 100%; height: 0; opacity: 0; }}
.bw .word {{ position: absolute; left: 0; right: 0; top: 0; transform: translateY(-62%); text-align: center; white-space: nowrap; font-family: Anton;
  font-size: 380px; line-height: 1; background: linear-gradient(to bottom, #FFFFFF 0%, #D9DDE2 35%, #8E959E 55%, #F2F4F6 75%, #A7ADB5 100%);
  -webkit-background-clip: text; background-clip: text; color: transparent; filter: drop-shadow(0 8px 24px rgba(0,0,0,.35)); }}
.pill {{ position: absolute; display: flex; align-items: center; gap: 14px; padding: 14px 26px 14px 16px; border-radius: 18px; opacity: 0;
  background: rgba(20,22,26,.72); border: 1px solid rgba(255,255,255,.18); font-size: 32px; font-weight: 600; color: #F2F4F6; white-space: nowrap;
  box-shadow: 0 10px 30px rgba(0,0,0,.35); backdrop-filter: blur(8px); }}
.pill i {{ width: 22px; height: 22px; border-radius: 50%; border: 3px solid {BLUE}; box-shadow: 0 0 10px {BLUE}; }}
.plate {{ right: 70px; }}
.scene {{ position: absolute; inset: 0; opacity: 0; text-align: center;
  background: linear-gradient(118deg, rgba(255,255,255,0) 40%, rgba(255,255,255,.10) 52%, rgba(255,255,255,0) 64%),
              repeating-linear-gradient(90deg, #2a2c30 0px, #1b1c1f 18px, #34363b 26px, #1f2023 40px); }}
.scene .lab {{ position: absolute; left: 60px; right: 60px; top: 21%; font-size: 40px; font-weight: 700; letter-spacing: .05em; color: #F2F4F6; }}
.scene .sbig {{ position: absolute; left: 40px; right: 40px; top: 25%; font-family: Anton; font-size: 180px; line-height: 1.02; }}
.sw {{ display: inline-block; opacity: 0; margin: 0 .08em; background: linear-gradient(to bottom, #FFFFFF 0%, #D9DDE2 35%, #8E959E 55%, #F2F4F6 75%, #A7ADB5 100%);
  -webkit-background-clip: text; background-clip: text; color: transparent; }}
.cap {{ position: absolute; left: 0; right: 0; text-align: center; opacity: 0; transform: translateY(-50%); }}
.cap .sm {{ font-size: 42px; font-weight: 700; letter-spacing: .04em; text-shadow: 0 2px 12px rgba(0,0,0,.6); }}
.cap .it {{ font-family: ISerif; font-style: italic; font-size: 120px; line-height: .9; text-shadow: 0 4px 20px rgba(0,0,0,.55); }}
.cw, .ci {{ display: none; margin: 0 .12em; }}
</style></head>
<body>
<div id="root" data-composition-id="main" data-start="0" data-width="{W}" data-height="{H}" data-duration="{dur}">
  <div id="vw" class="mv"><video id="bg" class="vid" src="assets/bg.mp4" data-start="0" data-duration="{dur}" data-track-index="0" muted playsinline></video></div>
  <div class="layer">{"".join(L["room"])}</div>
  <div class="layer">{"".join(L["behind"])}</div>
  <div id="pw" class="mv"><video id="person" class="vid" src="assets/person.webm" data-start="0" data-duration="{dur}" data-track-index="1" muted playsinline></video></div>
  <div class="layer">{"".join(L["front"])}</div>
  <div class="layer">{"".join(L["scene"])}</div>
  <div class="layer">{"".join(L["cap"])}</div>
</div>
<script>
const CUES = {json.dumps(cues)};
function fit() {{
  document.querySelectorAll(".bw .word").forEach(el => {{
    const w = el.scrollWidth;
    if (w > 0.9 * {W}) el.style.fontSize = Math.floor(380 * 0.9 * {W} / w) + "px";
  }});
  document.querySelectorAll(".scene .sbig").forEach(el => {{
    const w = el.scrollWidth;
    if (w > {W} - 80) el.style.fontSize = Math.floor(180 * ({W} - 80) / w) + "px";
  }});
}}
function build() {{
  fit();
  const tl = gsap.timeline({{ paused: true }});
  let prev = null;
  for (const c of CUES) {{
    const el = c.id ? document.getElementById(c.id) : null;
    if (c.k === "mode") {{
      tl.set(["#vw", "#pw"], {{ y: c.y }}, c.t);
      if (prev !== null && (c.m === "scene") !== (prev === "scene"))
        tl.fromTo("#root", {{ filter: "blur(16px)" }}, {{ filter: "blur(0px)", duration: 0.2, ease: "power2.out", immediateRender: false }}, c.t);
      prev = c.m;
    }} else if (c.k === "gx") {{
      tl.set(el, {{ opacity: 1 }}, c.t);
      if (c.g === "radar") tl.fromTo(el.querySelector(".sw"), {{ rotation: 0, svgOrigin: "0 0" }}, {{ rotation: 300, svgOrigin: "0 0", duration: c.t1 - c.t, ease: "none", immediateRender: false }}, c.t);
      else tl.to(el.querySelector("polyline, .arc"), {{ strokeDashoffset: 0, duration: Math.min(1.0, c.t1 - c.t), ease: "power1.inOut" }}, c.t);
      tl.set(el, {{ opacity: 0 }}, c.t1);
    }} else if (c.k === "bw") {{
      tl.fromTo(el, {{ opacity: 0 }}, {{ opacity: 1, duration: 0.1, immediateRender: false }}, c.t);
      tl.fromTo(el.querySelector(".word"), {{ scale: 0.88, filter: "blur(10px)" }}, {{ scale: 1, filter: "blur(0px)", duration: 0.2, ease: "power3.out", immediateRender: false }}, c.t);
      tl.to(el.querySelector(".word"), {{ scale: 1.04, duration: Math.max(0.1, c.t1 - c.t - 0.2), ease: "none" }}, c.t + 0.2);
      tl.set(el, {{ opacity: 0 }}, c.t1);
    }} else if (c.k === "scene") {{
      tl.set(el, {{ opacity: 1 }}, c.t);
      el.querySelectorAll(".sp").forEach((p, k) => tl.fromTo(p, {{ opacity: 0, x: -30 }}, {{ opacity: 1, x: 0, duration: 0.2, immediateRender: false }}, c.t + 0.3 + k * 0.25));
      tl.set(el, {{ opacity: 0 }}, c.t1);
    }} else if (c.k === "sw") {{
      tl.fromTo(el, {{ opacity: 0, y: 40 }}, {{ opacity: 1, y: 0, duration: 0.18, ease: "power3.out", immediateRender: false }}, c.t);
    }} else if (c.k === "plate") {{
      tl.fromTo(el, {{ opacity: 0, x: 40 }}, {{ opacity: 1, x: 0, duration: 0.2, ease: "power2.out", immediateRender: false }}, c.t);
      tl.set(el, {{ opacity: 0 }}, c.t1);
    }} else if (c.k === "cp") {{
      tl.set(el, {{ opacity: 1 }}, c.t);
      tl.set(el, {{ opacity: 0 }}, c.t1);
    }} else if (c.k === "cw") {{
      tl.set(el, {{ display: "inline-block" }}, c.t);
    }} else if (c.k === "ck") {{
      tl.set(el, {{ display: "inline-block" }}, c.t);
      tl.fromTo(el, {{ opacity: 0, y: -30 }}, {{ opacity: 1, y: 0, duration: 0.2, ease: "power3.out", immediateRender: false }}, c.t);
    }}
  }}
  tl.to({{}}, {{ duration: 0.01 }}, {dur} - 0.01);
  window.__timelines["main"] = tl;
}}
document.fonts.load('400 100px Anton').then(() => document.fonts.load('700 42px Inter')).then(() => document.fonts.load('italic 100px ISerif'))
  .then(() => document.fonts.ready).then(build);
</script>
</body></html>
"""
    (wd / "index.html").write_text(page)
    print("wrote index.html", len(cues), "cues", dur, "s")


if __name__ == "__main__":
    main()

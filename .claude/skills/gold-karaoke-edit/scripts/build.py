"""Write index.html (HyperFrames) for the gold-karaoke edit from assets/timing.json.

    python3 build.py <workdir>

Every beat has a mode:
  behind    you in your (darkened, warm) room, a tall cream-to-gold word behind your head, a thin ring turning behind it
  headline  you, a little smaller, cut out with a gold rim over a blurred dark copy of the room, a headline at the top
  quote     your line set big, word by word, over a blurred dark copy of the shot (you are not in front)
  title     an amber glow scene: a small label, then big condensed words as you say them
Karaoke captions in a dark pill run under behind and headline beats: words appear as you say them, one gold word per line.
A gold wipe crosses the frame whenever a quote or title beat starts or ends.
"""
import html
import json
import re
import sys
from pathlib import Path

W, H = 1080, 1920
STOP = set("""a an the and or but so if then than that this these those to of in on at by for with from as is are was were be been
it it's its i you he she we they me my your our their what which who when where there here just very really not no all any some can
could will would should about into out up off also too only own same each more most other such like get got says said say""".split())


def tidy(w):
    return re.sub(r"[^\w?'!$%.,-]", "", w).rstrip(".,")


def norm(w):
    return re.sub(r"[^\w']", "", w).lower()


def chunks(words, groups, mx=4):
    gid = {i: gi for gi, g in enumerate(groups) for i in range(g["span"][0], g["span"][1] + 1)}
    out, cur = [], []
    for i, w in enumerate(words):
        if cur and (len(cur) == mx or gid.get(i) != gid.get(cur[-1]) or w["s"] - words[cur[-1]]["e"] > 0.2
                    or re.search(r"[.!?,]$", words[cur[-1]]["w"])):
            out.append(cur)
            cur = []
        cur.append(i)
    if cur:
        out.append(cur)
    return out, gid


def main():
    wd = Path(sys.argv[1])
    t = json.loads((wd / "assets" / "timing.json").read_text())
    words, groups, dur = t["words"], t["groups"], t["duration"]
    GOLD = t.get("color", "#E9B44C")
    CAP_Y = t.get("caption_y", 0.78)
    HEAD_MIN = 0.25
    big = {i for g in groups for i in g["big"]}
    layers = {"behind": [], "headline": [], "quote": [], "title": [], "kara": []}
    cues = []

    def span(i, j, cls=""):
        out = []
        for k in range(i, j + 1):
            w = tidy(words[k]["w"])
            w = w[:1].upper() + w[1:] if k == i else w          # a headline or quote starts with a capital
            out.append(f'<span id="{cls}{k}" class="q{" gs" if k in big else ""}">{html.escape(w)}</span>')
        return " ".join(out)

    for gi, g in enumerate(groups):
        mode = g.get("mode", "behind")
        t0, t1 = round(g["t0"], 3), round(g["t1"], 3)
        ht = g.get("head_top", t.get("head_top", 0.2))
        shift = max(0.0, HEAD_MIN - ht) if mode in ("behind", "headline") else 0.0
        cues.append({"k": "mode", "m": mode, "t": t0, "t1": t1, "y": round(shift * H), "g": gi})
        s0, s1 = g["span"]
        if mode == "behind":
            key = " ".join(tidy(words[i]["w"]) for i in g["big"]).upper()
            top_y = min(0.45, max(ht, HEAD_MIN) - 0.02)
            layers["behind"].append(
                f'<div id="bw{gi}" class="bw" style="top:{top_y * 100:.1f}%"><svg class="ring" viewBox="0 0 200 200">'
                f'<circle cx="100" cy="100" r="92" /><circle class="tick" cx="100" cy="100" r="80" /></svg>'
                f'<div class="word">{html.escape(key)}</div></div>')
            cues.append({"k": "bw", "id": f"bw{gi}", "t": round(max(t0, words[g["big"][0]]["s"] - 0.06), 3), "t1": t1})
        elif mode == "headline":
            hs, he = g.get("headline", [max(s0, g["big"][0] - 2), min(s1, g["big"][-1] + 2)])
            layers["headline"].append(f'<div id="hl{gi}" class="hl">{span(hs, he, f"h{gi}_")}</div>')
            cues.append({"k": "hl", "id": f"hl{gi}", "t": t0, "t1": t1})
        elif mode == "quote":
            layers["quote"].append(f'<div id="qt{gi}" class="qt"><i class="dash"></i><div>{span(s0, s1, f"q{gi}_")}</div></div>')
            cues.append({"k": "qt", "id": f"qt{gi}", "t": t0, "t1": t1})
            for k in range(s0, s1 + 1):
                cues.append({"k": "qw", "id": f"q{gi}_{k}", "t": round(words[k]["s"], 3)})
        elif mode == "title":
            first_big = g["big"][0]
            lab_end = min(first_big - 1, s0 + 3)                 # label = up to 4 words before the key word
            label = " ".join(tidy(words[k]["w"]) for k in range(s0, lab_end + 1)).upper()
            lines, cur = [], []
            for k in range(lab_end + 1, s1 + 1):
                cur.append(k)
                if len(cur) == 2:
                    lines.append(cur)
                    cur = []
            if cur:
                lines.append(cur)
            body = "".join("<div class='tl'>" + " ".join(
                f'<span id="t{gi}_{k}" class="tw{" gc" if k in big else ""}">{html.escape(tidy(words[k]["w"]).upper())}</span>' for k in ln)
                + "</div>" for ln in lines)
            layers["title"].append(f'<div id="tt{gi}" class="tt"><div class="lab">{html.escape(label)}</div>{body}</div>')
            cues.append({"k": "tt", "id": f"tt{gi}", "t": t0, "t1": t1})
            for ln in lines:
                for k in ln:
                    cues.append({"k": "tw", "id": f"t{gi}_{k}", "t": round(words[k]["s"], 3)})

    ch, gid = chunks(words, groups)
    plates = []
    for ci, c in enumerate(ch):
        if groups[gid.get(c[0], 0)].get("mode") in ("quote", "title"):
            continue
        gold = [i for i in c if i in big]
        if not gold:
            cand = [i for i in c if norm(words[i]["w"]) not in STOP and len(norm(words[i]["w"])) >= 5]
            gold = [max(cand, key=lambda i: len(norm(words[i]["w"])))] if cand else []
        spans = "".join(f'<span id="k{i}" class="kw{" kg" if i in gold else ""}">{html.escape(tidy(words[i]["w"]).upper())}</span>' for i in c)
        layers["kara"].append(f'<div id="kp{ci}" class="kp" style="top:{CAP_Y * 100:.1f}%">{spans}</div>')
        plates.append({"k": "kp", "id": f"kp{ci}", "t": round(max(0.0, words[c[0]]["s"] - 0.02), 3), "t1": round(words[c[-1]]["e"] + 0.25, 3)})
        for i in c:
            cues.append({"k": "kw", "id": f"k{i}", "t": round(words[i]["s"], 3)})
    for a, b in zip(plates, plates[1:]):
        a["t1"] = min(a["t1"], b["t"])
    cues += plates

    page = f"""<!doctype html>
<html lang="en"><head><meta charset="UTF-8" />
<meta name="viewport" content="width={W}, height={H}" />
<title>gold karaoke edit</title>
<script src="https://cdn.jsdelivr.net/npm/gsap@3.14.2/dist/gsap.min.js"></script>
<style>
@font-face {{ font-family: "Inter"; src: url("fonts/Inter.ttf") format("truetype"); font-weight: 100 900; }}
@font-face {{ font-family: "Anton"; src: url("fonts/Anton.ttf") format("truetype"); }}
@font-face {{ font-family: "ISerif"; src: url("fonts/InstrumentSerif-Italic.ttf") format("truetype"); font-style: italic; }}
body {{ margin: 0; background: #0b0806; }}
#root {{ position: relative; width: 100%; height: 100%; overflow: hidden; background: #0b0806; font-family: Inter, sans-serif; color: #fff; }}
.vid {{ position: absolute; inset: 0; width: 100%; height: 100%; object-fit: cover; }}
.layer, .mv {{ position: absolute; inset: 0; }}
#fade {{ position: absolute; inset: 0; background: linear-gradient(to bottom, #0b0806 0%, rgba(11,8,6,.75) 8%, rgba(11,8,6,0) 26%),
  radial-gradient(ellipse at 50% 55%, rgba(0,0,0,0) 45%, rgba(0,0,0,.45) 100%); }}
#dim {{ position: absolute; inset: 0; background: #0b0806; opacity: 0; }}
#pw {{ transform-origin: 50% 70%; -webkit-mask-image: linear-gradient(to bottom, transparent 0%, #000 8%); }}
.bw {{ position: absolute; left: 0; width: 100%; height: 0; opacity: 0; }}
.bw .word {{ position: absolute; left: 0; right: 0; top: 0; transform: translateY(-62%); text-align: center; white-space: nowrap;
  font-family: Anton; font-size: 400px; line-height: 1; letter-spacing: 0.005em;
  background: linear-gradient(to bottom, #FFF6E6 0%, #F6DFAE 45%, {GOLD} 100%); -webkit-background-clip: text; background-clip: text; color: transparent;
  filter: drop-shadow(0 0 30px rgba(233,180,76,.35)); }}
.ring {{ position: absolute; left: 50%; top: 0; width: 900px; height: 900px; transform: translate(-50%, -50%); overflow: visible; }}
.ring circle {{ fill: none; stroke: rgba(255,226,170,.28); stroke-width: .6; stroke-dasharray: 2 4; }}
.ring .tick {{ stroke: rgba(255,226,170,.5); stroke-width: 1.4; stroke-dasharray: 40 460; }}
.hl {{ position: absolute; left: 60px; right: 60px; top: 10.5%; text-align: center; opacity: 0; font-size: 76px; font-weight: 600; letter-spacing: -0.02em; }}
.gs {{ font-family: ISerif; font-style: italic; font-weight: 400; font-size: 1.12em; color: {GOLD}; letter-spacing: 0; }}
.gc {{ color: {GOLD}; }}
.qt {{ position: absolute; left: 84px; right: 84px; top: 34%; opacity: 0; font-size: 100px; font-weight: 600; line-height: 1.08; letter-spacing: -0.02em; }}
.qt .dash {{ display: block; width: 56px; height: 4px; background: {GOLD}; margin-bottom: 44px; }}
.qt .q {{ opacity: 0; }}
.tt {{ position: absolute; inset: 0; opacity: 0; text-align: center; padding-top: 34%;
  background: radial-gradient(ellipse at 50% 62%, #8a5a1c 0%, #3b2510 38%, #120c07 75%); }}
.tt .lab {{ font-size: 38px; font-weight: 600; letter-spacing: .08em; color: rgba(255,246,230,.9); margin-bottom: 36px; }}
.tt .tl {{ font-family: Anton; font-size: 190px; line-height: 1.06; color: #FFF3DF; }}
.tt .tw {{ display: inline-block; opacity: 0; margin: 0 .08em; }}
.kp {{ position: absolute; left: 50%; transform: translate(-50%, -50%); white-space: nowrap; opacity: 0; background: rgba(18,14,10,.72);
  border-radius: 14px; padding: 12px 24px 14px; font-size: 50px; font-weight: 700; letter-spacing: .03em; }}
.kw {{ display: none; margin: 0 .14em; }}
.kg {{ color: {GOLD}; }}
#wipe {{ position: absolute; top: 0; bottom: 0; left: 0; width: 70%; transform: translateX(-110%);
  background: linear-gradient(90deg, rgba(233,180,76,0) 0%, rgba(246,214,150,.95) 45%, rgba(255,240,210,1) 55%, rgba(233,180,76,0) 100%); }}
</style></head>
<body>
<div id="root" data-composition-id="main" data-start="0" data-width="{W}" data-height="{H}" data-duration="{dur}">
  <div id="vw" class="mv"><video id="bg" class="vid" src="assets/bg.mp4" data-start="0" data-duration="{dur}" data-track-index="0" muted playsinline></video></div>
  <div id="fade"></div>
  <div id="dim"></div>
  <div id="behind" class="layer">{"".join(layers["behind"])}</div>
  <div id="pw" class="mv"><video id="person" class="vid" src="assets/person.webm" data-start="0" data-duration="{dur}" data-track-index="1" muted playsinline></video></div>
  <div class="layer">{"".join(layers["headline"])}</div>
  <div class="layer">{"".join(layers["quote"])}</div>
  <div class="layer">{"".join(layers["title"])}</div>
  <div class="layer">{"".join(layers["kara"])}</div>
  <div id="wipe"></div>
</div>
<script>
const CUES = {json.dumps(cues)};
function fit() {{
  document.querySelectorAll(".bw .word").forEach(el => {{
    const fs = 400; el.style.fontSize = fs + "px";
    const w = el.scrollWidth;
    if (w > 0.9 * {W}) el.style.fontSize = Math.floor(fs * 0.9 * {W} / w) + "px";
  }});
}}
function build() {{
  fit();
  const tl = gsap.timeline({{ paused: true }});
  let prev = null;
  for (const c of CUES) {{
    const el = c.id ? document.getElementById(c.id) : null;
    if (c.k === "mode") {{
      const head = c.m === "headline", quote = c.m === "quote";
      tl.set("#vw", {{ y: c.y, filter: head ? "blur(16px) brightness(0.8)" : quote ? "blur(26px) brightness(0.7)" : "blur(0px) brightness(1)" }}, c.t);
      tl.set("#pw", {{ y: c.y, opacity: (quote || c.m === "title") ? 0 : 1, scale: 1,
                      filter: head ? "drop-shadow(0 0 3px rgba(255,214,140,.9)) drop-shadow(0 0 22px rgba(233,160,60,.55))" : "none" }}, c.t);
      tl.set("#dim", {{ opacity: quote ? 0.25 : 0 }}, c.t);
      const flashy = m => m === "quote" || m === "title";
      if (prev !== null && (flashy(c.m) || flashy(prev))) tl.fromTo("#wipe", {{ x: -0.8 * {W} }}, {{ x: 1.5 * {W}, duration: 0.26, ease: "power2.inOut" }}, c.t - 0.13);
      prev = c.m;
    }} else if (c.k === "bw") {{
      const span = c.t1 - c.t;
      tl.fromTo(el, {{ opacity: 0 }}, {{ opacity: 1, duration: 0.12 }}, c.t);
      tl.fromTo(el.querySelector(".word"), {{ scale: 0.86, y: 30 }}, {{ scale: 1, y: 0, duration: 0.22, ease: "power3.out" }}, c.t);
      tl.fromTo(el.querySelector(".word"), {{ scale: 1 }}, {{ scale: 1.05, duration: Math.max(0.1, span - 0.22), ease: "none" }}, c.t + 0.22);
      tl.fromTo(el.querySelector(".ring"), {{ rotation: 0 }}, {{ rotation: 40 * span, duration: span, ease: "none" }}, c.t);
      tl.set(el, {{ opacity: 0 }}, c.t1);
    }} else if (c.k === "hl") {{
      tl.fromTo(el, {{ opacity: 0, y: -16 }}, {{ opacity: 1, y: 0, duration: 0.2, ease: "power2.out" }}, c.t);
      tl.set(el, {{ opacity: 0 }}, c.t1);
    }} else if (c.k === "qt" || c.k === "tt") {{
      tl.set(el, {{ opacity: 1 }}, c.t);
      tl.set(el, {{ opacity: 0 }}, c.t1);
    }} else if (c.k === "qw") {{
      tl.fromTo(el, {{ opacity: 0 }}, {{ opacity: 1, duration: 0.12 }}, c.t);
    }} else if (c.k === "tw") {{
      tl.fromTo(el, {{ opacity: 0, y: 40 }}, {{ opacity: 1, y: 0, duration: 0.16, ease: "power3.out" }}, c.t);
    }} else if (c.k === "kp") {{
      tl.set(el, {{ opacity: 1 }}, c.t);
      tl.set(el, {{ opacity: 0 }}, c.t1);
    }} else if (c.k === "kw") {{
      tl.set(el, {{ display: "inline-block" }}, c.t);
      tl.fromTo(el, {{ opacity: 0.2 }}, {{ opacity: 1, duration: 0.08 }}, c.t);
    }}
  }}
  tl.to({{}}, {{ duration: 0.01 }}, {dur} - 0.01);
  window.__timelines["main"] = tl;
}}
document.fonts.load('400 100px Anton').then(() => document.fonts.load('700 50px Inter')).then(() => document.fonts.load('italic 70px ISerif'))
  .then(() => document.fonts.ready).then(build);
</script>
</body></html>
"""
    (wd / "index.html").write_text(page)
    print("wrote index.html", len(cues), "cues", dur, "s")


if __name__ == "__main__":
    main()

"""Write index.html (HyperFrames) for the paper explainer from assets/timing.json.

    python3 build.py <workdir>

One tall cream board. Each section sits one step below the last; the camera glides down to it as it starts.
A section: small grey lead-in, big black words that rise in as they are said, an optional small grey tail after a drawn arrow.
Key words get a hand mark: "ul" (coral serif italic + drawn underline), "hl" (yellow highlighter swipe), "circle" (coral serif
italic inside a drawn ink circle). Your footage plays in a tilted card that moves right, left or away with each section.
"""
import html
import json
import re
import sys
from pathlib import Path

W, H = 1080, 1920
VIEW_Y = 500          # where a section's top sits in the frame
STEP = 900            # board distance between sections
CARD_W, CARD_H = 470, 588


def tidy(w):
    return re.sub(r"[^\w?'!$%.,:;-]", "", w)


def main():
    wd = Path(sys.argv[1])
    t = json.loads((wd / "assets" / "timing.json").read_text())
    words, groups, dur = t["words"], t["groups"], t["duration"]
    CORAL = t.get("color", "#D4553F")
    secs, cues = [], []
    for si, g in enumerate(groups):
        card = g.get("card")
        left, width = (60, 470) if card == "right" else (560, 470) if card == "left" else (60, 960)
        size = 104 if card else 96
        marks = {k["i"]: k["mark"] for k in g.get("keys", [])}

        def run(r, cls):
            if not r:
                return ""
            out = []
            for i in range(r[0], r[1] + 1):
                w = html.escape(tidy(words[i]["w"]))
                m = marks.get(i)
                if m == "ul":
                    out.append(f'<span id="w{i}" class="{cls} key"><em>{w}</em><svg class="ul" viewBox="0 0 100 14" preserveAspectRatio="none">'
                               f'<path pathLength="1" d="M2 9 C 22 4, 48 12, 98 5"/></svg></span>')
                elif m == "circle":
                    out.append(f'<span id="w{i}" class="{cls} key"><em>{w}</em><svg class="ci" viewBox="0 0 100 60" preserveAspectRatio="none">'
                               f'<path pathLength="1" d="M52 4 C 86 2, 99 20, 95 34 C 90 54, 30 58, 9 44 C -3 33, 6 9, 42 5"/></svg></span>')
                elif m == "hl":
                    out.append(f'<span id="w{i}" class="{cls} key hlw"><i class="hl"></i><b>{w}</b></span>')
                else:
                    out.append(f'<span id="w{i}" class="{cls}">{w}</span>')
                cues.append({"k": "mark" if m else cls, "m": m, "id": f"w{i}", "t": round(words[i]["s"], 3)})
            return " ".join(out)

        lead = run(g.get("lead"), "lw")
        big = run(g.get("big"), "bw")
        tail = run(g.get("tail"), "lw")
        arrow = ('<svg class="arrow" id="a%d" viewBox="0 0 40 70"><path pathLength="1" d="M18 2 C 32 22, 6 34, 20 60 M 10 50 L 20 62 L 30 51"/></svg>' % si
                 if g.get("tail") else "")
        if g.get("tail"):
            cues.append({"k": "arrow", "id": f"a{si}", "t": round(words[g["tail"][0]]["s"] - 0.25, 3)})
        secs.append(f'<section style="top:{VIEW_Y + si * STEP}px;left:{left}px;width:{width}px">'
                    f'<div class="lead">{lead}</div><div class="big" style="font-size:{size}px">{big}</div>'
                    f'{arrow}<div class="tail">{tail}</div></section>')
        cues.append({"k": "sec", "i": si, "t": round(g["t0"], 3), "card": card})

    page = f"""<!doctype html>
<html lang="en"><head><meta charset="UTF-8" />
<meta name="viewport" content="width={W}, height={H}" />
<title>paper explainer</title>
<script src="https://cdn.jsdelivr.net/npm/gsap@3.14.2/dist/gsap.min.js"></script>
<style>
@font-face {{ font-family: "Inter"; src: url("fonts/Inter.ttf") format("truetype"); font-weight: 100 900; }}
@font-face {{ font-family: "ISerif"; src: url("fonts/InstrumentSerif-Italic.ttf") format("truetype"); font-style: italic; }}
body {{ margin: 0; background: #F3EEE6; }}
#root {{ position: relative; width: 100%; height: 100%; overflow: hidden; font-family: Inter, sans-serif; color: #1B1A18;
  background: radial-gradient(ellipse at 50% 35%, #FAF6F0 0%, #F3EEE6 55%, #EAE2D6 100%); }}
#board {{ position: absolute; left: 0; top: 0; width: {W}px; height: {VIEW_Y + len(groups) * STEP + H}px; }}
section {{ position: absolute; }}
.lead, .tail {{ font-size: 44px; font-weight: 700; letter-spacing: -0.02em; color: #8E8780; line-height: 1.15; }}
.lead {{ margin-bottom: 22px; }}
.tail {{ margin-top: 8px; }}
.big {{ font-weight: 800; letter-spacing: -0.045em; line-height: 1.02; }}
.lw, .bw {{ display: inline-block; opacity: 0; position: relative; }}
.key em {{ font-family: ISerif; font-style: italic; font-weight: 400; color: {CORAL}; letter-spacing: 0; font-size: 1.08em; padding: 0 .04em; }}
.key svg {{ position: absolute; overflow: visible; pointer-events: none; }}
.key path {{ fill: none; stroke-linecap: round; stroke-linejoin: round; stroke-dasharray: 1; stroke-dashoffset: 1; vector-effect: non-scaling-stroke; }}
.ul {{ left: 0; right: 0; bottom: -0.08em; width: 100%; height: .2em; }}
.ul path {{ stroke: {CORAL}; stroke-width: 5; }}
.ci {{ left: -14%; top: -16%; width: 128%; height: 132%; }}
.ci path {{ stroke: #1B1A18; stroke-width: 4; }}
.hlw b {{ position: relative; font-weight: 800; }}
.hl {{ position: absolute; left: -0.08em; right: -0.08em; top: 0.12em; bottom: 0.02em; background: #F3C568; border-radius: 10px;
  transform: scaleX(0); transform-origin: left center; }}
.arrow {{ display: block; width: 46px; height: 78px; margin: 6px 0 0 18px; overflow: visible; }}
.arrow path {{ fill: none; stroke: #1B1A18; stroke-width: 3.5; stroke-linecap: round; stroke-linejoin: round; stroke-dasharray: 1; stroke-dashoffset: 1; vector-effect: non-scaling-stroke; }}
#card {{ position: absolute; left: 550px; top: {VIEW_Y}px; width: {CARD_W}px; height: {CARD_H}px; border-radius: 26px; overflow: hidden; opacity: 0;
  box-shadow: 0 30px 60px rgba(60,40,20,.22), 0 6px 14px rgba(60,40,20,.15); background: #222; }}
#card video {{ position: absolute; inset: 0; width: 100%; height: 100%; object-fit: cover; }}
</style></head>
<body>
<div id="root" data-composition-id="main" data-start="0" data-width="{W}" data-height="{H}" data-duration="{dur}">
  <div id="board">{"".join(secs)}</div>
  <div id="card"><video id="cv" src="assets/card.mp4" data-start="0" data-duration="{dur}" data-track-index="0" muted playsinline></video></div>
</div>
<script>
const CUES = {json.dumps(cues)};
const POS = {{ right: {{ x: 0, r: 3 }}, left: {{ x: -490, r: -3 }} }};
function build() {{
  const tl = gsap.timeline({{ paused: true }});
  let shown = false;
  for (const c of CUES) {{
    const el = c.id ? document.getElementById(c.id) : null;
    if (c.k === "sec") {{
      const t = Math.max(0, c.t - 0.22);
      if (c.i > 0) tl.to("#board", {{ y: -c.i * {STEP}, duration: 0.5, ease: "power2.inOut" }}, t);
      if (c.card) {{
        const p = POS[c.card];
        if (!shown) tl.fromTo("#card", {{ x: p.x, rotation: p.r, y: 260, opacity: 0 }}, {{ y: 0, opacity: 1, duration: 0.5, ease: "power3.out" }}, t);
        else tl.to("#card", {{ x: p.x, rotation: p.r, y: 0, opacity: 1, duration: 0.5, ease: "power2.inOut" }}, t);
        shown = true;
      }} else if (shown) {{
        tl.to("#card", {{ y: -520, opacity: 0, duration: 0.45, ease: "power2.in" }}, t);
        shown = false;
      }}
    }} else if (c.k === "lw") {{
      tl.fromTo(el, {{ opacity: 0, y: 14 }}, {{ opacity: 1, y: 0, duration: 0.14, ease: "power2.out" }}, c.t);
    }} else if (c.k === "bw") {{
      tl.fromTo(el, {{ opacity: 0, y: 46 }}, {{ opacity: 1, y: 0, duration: 0.18, ease: "power3.out" }}, c.t);
    }} else if (c.k === "mark") {{
      tl.fromTo(el, {{ opacity: 0, y: 46 }}, {{ opacity: 1, y: 0, duration: 0.18, ease: "power3.out" }}, c.t);
      if (c.m === "hl") tl.to(el.querySelector(".hl"), {{ scaleX: 1, duration: 0.3, ease: "power2.out" }}, c.t + 0.12);
      else tl.to(el.querySelector("path"), {{ strokeDashoffset: 0, duration: c.m === "circle" ? 0.4 : 0.3, ease: "power1.inOut" }}, c.t + 0.14);
    }} else if (c.k === "arrow") {{
      tl.to(el.querySelector("path"), {{ strokeDashoffset: 0, duration: 0.3, ease: "power1.inOut" }}, c.t);
    }}
  }}
  tl.to({{}}, {{ duration: 0.01 }}, {dur} - 0.01);
  window.__timelines["main"] = tl;
}}
document.fonts.load('800 100px Inter').then(() => document.fonts.load('italic 100px ISerif')).then(() => document.fonts.ready).then(build);
</script>
</body></html>
"""
    (wd / "index.html").write_text(page)
    print("wrote index.html", len(cues), "cues", dur, "s")


if __name__ == "__main__":
    main()

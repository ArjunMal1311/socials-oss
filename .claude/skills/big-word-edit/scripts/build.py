"""Write index.html (HyperFrames) for the big-word edit from assets/timing.json.

    python3 build.py <workdir>

The top big word sits just over the top of the head (timing.head_top), so the cut-out head covers part of it.

Layers: bg.mp4 (graded) -> top big words (behind the head) -> person.webm (alpha) -> lead-in lines + waist words.
"""
import html
import json
import re
import sys
from pathlib import Path

W, H = 1080, 1920


def clean(words, i):
    """Lowercase, but keep a capital that is not just the start of a sentence (names: Shopify, Claude)."""
    w = re.sub(r"[^\w?'!-]", "", words[i]["w"])
    sentence_start = i == 0 or re.search(r"[.!?]$", words[i - 1]["w"])
    return w if (w[:1].isupper() and not sentence_start and w != "I") else w.lower()


def rgb(hexc):
    hexc = hexc.lstrip("#")
    return ",".join(str(int(hexc[k:k + 2], 16)) for k in (0, 2, 4))


def main():
    wd = Path(sys.argv[1])
    t = json.loads((wd / "assets" / "timing.json").read_text())
    words, dur = t["words"], t["duration"]
    LIME, C = t.get("color", "#D4F062"), rgb(t.get("color", "#D4F062"))
    TOP_Y = min(0.62, max(0.16, t.get("head_top", 0.2) + 0.035))   # big word overlaps the top of the head
    TOP_LEAD_Y = TOP_Y - 0.067
    WAIST_Y = t.get("waist_y", 0.765)
    WAIST_LEAD_Y = WAIST_Y - 0.053
    els, cues = [], []
    for gi, g in enumerate(t["groups"]):
        for slot in ("top", "waist"):
            if slot not in g:
                continue
            s = g[slot]
            lead_y = TOP_LEAD_Y if slot == "top" else WAIST_LEAD_Y
            big_y = TOP_Y if slot == "top" else WAIST_Y
            layer = "behind" if slot == "top" else "front"
            if s["lead"]:
                spans = []
                for i in range(s["lead"][0], s["lead"][1] + 1):
                    spans.append(f'<span id="w{i}" class="lw">{html.escape(words[i]["w"])}</span>')
                    cues.append({"k": "lead", "id": f"w{i}", "t": words[i]["s"]})
                els.append(("front", f'<div class="lead g{gi}" style="top:{lead_y * 100:.1f}%">{" ".join(spans)}</div>'))
            b = s["big"]
            bid = f"b{gi}{slot[0]}"
            els.append((layer, f'<div class="bigwrap g{gi}" style="top:{big_y * 100:.1f}%"><div id="{bid}" class="big {slot}" data-fit="{0.86 if slot == "top" else 0.62}">'
                               f'{html.escape(clean(words, b))}</div></div>'))
            t_in = words[b]["s"] - 0.05
            cues.append({"k": slot, "id": bid, "t": round(max(0.0, t_in), 3), "t_word": words[b]["s"]})
        cues.append({"k": "out", "g": gi, "t": round(g["t1"] - 0.1, 3), "last": gi == len(t["groups"]) - 1})

    behind = "\n".join(e for l, e in els if l == "behind")
    front = "\n".join(e for l, e in els if l == "front")
    page = f"""<!doctype html>
<html lang="en"><head><meta charset="UTF-8" />
<meta name="viewport" content="width={W}, height={H}" />
<title>big word edit</title>
<script src="https://cdn.jsdelivr.net/npm/gsap@3.14.2/dist/gsap.min.js"></script>
<style>
@font-face {{ font-family: "Inter"; src: url("fonts/Inter.ttf") format("truetype"); font-weight: 100 900; }}
body {{ margin: 0; background: #000; }}
#root {{ position: relative; width: 100%; height: 100%; overflow: hidden; font-family: Inter, sans-serif; }}
.vid {{ position: absolute; inset: 0; width: 100%; height: 100%; object-fit: cover; }}
.layer {{ position: absolute; inset: 0; }}
.lead {{ position: absolute; left: 0; right: 0; text-align: center; transform: translateY(-50%); font-size: 50px; font-weight: 400;
        color: rgba(255,255,255,.92); letter-spacing: -0.5px; text-shadow: 0 2px 14px rgba(0,0,0,.35); }}
.lw {{ opacity: 0; display: inline-block; }}
.bigwrap {{ position: absolute; left: 0; right: 0; height: 0; display: flex; justify-content: center; align-items: center; }}
.big {{ font-weight: 800; letter-spacing: -0.045em; line-height: 1; white-space: nowrap; color: {LIME}; opacity: 0;
       text-shadow: 0 0 40px rgba({C},.6), 0 0 14px rgba({C},.55), 0 0 3px rgba({C},.8); }}
.big.waist {{ color: rgba({C},0); -webkit-text-stroke: 3px {LIME}; text-shadow: none; }}
</style></head>
<body>
<div id="root" data-composition-id="main" data-start="0" data-width="{W}" data-height="{H}" data-duration="{dur}">
  <video id="bg" class="vid" src="assets/bg.mp4" data-start="0" data-duration="{dur}" data-track-index="0" muted playsinline></video>
  <div id="behind" class="layer">{behind}</div>
  <video id="person" class="vid" src="assets/person.webm" data-start="0" data-duration="{dur}" data-track-index="1" muted playsinline></video>
  <div id="front" class="layer">{front}</div>
</div>
<script>
const CUES = {json.dumps(cues)};
function fit() {{
  document.querySelectorAll(".big").forEach(el => {{
    const target = parseFloat(el.dataset.fit) * {W};
    let fs = el.classList.contains("top") ? 330 : 200;
    el.style.fontSize = fs + "px";
    const w = el.getBoundingClientRect().width;
    if (w > target) el.style.fontSize = Math.floor(fs * target / w) + "px";
  }});
}}
function build() {{
  fit();
  const tl = gsap.timeline({{ paused: true }});
  for (const c of CUES) {{
    if (c.k === "lead") {{
      tl.fromTo("#" + c.id, {{ opacity: 0, filter: "blur(6px)" }}, {{ opacity: 1, filter: "blur(0px)", duration: 0.1, ease: "power1.out" }}, c.t);
    }} else if (c.k === "top") {{
      tl.fromTo("#" + c.id, {{ x: -320, opacity: 0, filter: "blur(18px)" }}, {{ x: 0, opacity: 1, filter: "blur(0px)", duration: 0.17, ease: "power3.out" }}, c.t);
      tl.to("#" + c.id, {{ opacity: 0.55, duration: 0.03 }}, c.t + 0.2).to("#" + c.id, {{ opacity: 1, duration: 0.03 }}, c.t + 0.26);
    }} else if (c.k === "waist") {{
      tl.fromTo("#" + c.id, {{ opacity: 0, y: 24 }}, {{ opacity: 0.95, y: 0, duration: 0.14, ease: "power2.out" }}, c.t);
      tl.to("#" + c.id, {{ color: "rgba({C},1)", duration: 0.05 }}, c.t + 0.12);
      tl.fromTo("#" + c.id, {{ scale: 1.08 }}, {{ scale: 1, duration: 0.18, ease: "power2.out" }}, c.t + 0.12);
    }} else if (c.k === "out" && !c.last) {{
      tl.to(".g" + c.g, {{ opacity: 0, filter: "blur(10px)", duration: 0.1, ease: "power1.in" }}, c.t);
    }}
  }}
  tl.to({{}}, {{ duration: 0.01 }}, {dur} - 0.01);
  window.__timelines["main"] = tl;
}}
document.fonts.load('800 100px Inter').then(() => document.fonts.ready).then(build);
</script>
</body></html>
"""
    (wd / "index.html").write_text(page)
    print("wrote index.html", len(cues), "cues", dur, "s")


if __name__ == "__main__":
    main()

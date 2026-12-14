"""Write index.html (HyperFrames) for the bold-caption edit from assets/timing.json.

    python3 build.py <workdir>

Your face full frame (punch zooms are already in face.mp4). Captions: heavy condensed caps, 1-3 words at a time,
each word pops in as it is said, white with a thick black outline; key words in the highlight colours (alternating).
"""
import html
import json
import re
import sys
from pathlib import Path

W, H = 1080, 1920


def tidy(w):
    return re.sub(r"[^\w?'!$%.,-]", "", w).rstrip(".,").upper()


def main():
    wd = Path(sys.argv[1])
    t = json.loads((wd / "assets" / "timing.json").read_text())
    words, chunks, dur = t["words"], t["chunks"], t["duration"]
    cols = t["colors"]
    cy = int(H * t["caption_y"])
    divs, cues, nk = [], [], 0
    for ci, c in enumerate(chunks):
        a, b = c["span"]
        spans = []
        for i in range(a, b + 1):
            if i == c.get("key"):
                spans.append(f'<span id="w{i}" class="w key" style="color:{cols[nk % len(cols)]}">{html.escape(tidy(words[i]["w"]))}</span>')
                nk += 1
            else:
                spans.append(f'<span id="w{i}" class="w">{html.escape(tidy(words[i]["w"]))}</span>')
            cues.append({"k": "w", "id": f"w{i}", "t": round(words[i]["s"], 3), "key": i == c.get("key")})
        divs.append(f'<div class="chunk" id="c{ci}">{" ".join(spans)}</div>')
        cues.append({"k": "c", "id": f"c{ci}", "t0": round(c["t0"], 3), "t1": round(c["t1"], 3)})
    page = f"""<!doctype html>
<html lang="en"><head><meta charset="UTF-8" />
<meta name="viewport" content="width={W}, height={H}" />
<title>bold caption edit</title>
<script src="https://cdn.jsdelivr.net/npm/gsap@3.14.2/dist/gsap.min.js"></script>
<style>
@font-face {{ font-family: "Archivo"; src: url("fonts/Archivo.ttf") format("truetype"); font-weight: 100 900; font-stretch: 62% 125%; }}
body {{ margin: 0; background: #000; }}
#root {{ position: relative; width: 100%; height: 100%; overflow: hidden; background: #000; }}
#face {{ position: absolute; inset: 0; width: 100%; height: 100%; object-fit: cover; }}
.chunk {{ position: absolute; left: 60px; right: 60px; top: {cy}px; transform: translateY(-50%); text-align: center; display: none;
  font-family: Archivo, sans-serif; font-weight: 900; font-stretch: 88%; font-size: 104px; line-height: 1.0; letter-spacing: -0.01em;
  color: #fff; }}
.w {{ display: inline-block; opacity: 0; margin: 0 .09em; -webkit-text-stroke: 14px #000; paint-order: stroke fill;
  text-shadow: 0 8px 0 rgba(0,0,0,.55), 0 14px 30px rgba(0,0,0,.45); }}
.key {{ font-size: 1.16em; }}
</style></head>
<body>
<div id="root" data-composition-id="main" data-start="0" data-width="{W}" data-height="{H}" data-duration="{dur}">
  <video id="face" src="assets/face.mp4" data-start="0" data-duration="{dur}" data-track-index="0" muted playsinline></video>
  {"".join(divs)}
</div>
<script>
const CUES = {json.dumps(cues)};
function build() {{
  const tl = gsap.timeline({{ paused: true }});
  for (const c of CUES) {{
    const el = document.getElementById(c.id);
    if (c.k === "c") {{
      tl.set(el, {{ display: "block" }}, c.t0);
      tl.set(el, {{ display: "none" }}, c.t1);
    }} else if (c.key) {{
      tl.fromTo(el, {{ opacity: 0, scale: 1.6, rotation: -4 }}, {{ opacity: 1, scale: 1, rotation: -2, duration: 0.16, ease: "back.out(2.6)" }}, c.t);
    }} else {{
      tl.fromTo(el, {{ opacity: 0, scale: 0.7, y: 18 }}, {{ opacity: 1, scale: 1, y: 0, duration: 0.1, ease: "back.out(2)" }}, c.t);
    }}
  }}
  tl.to({{}}, {{ duration: 0.01 }}, {dur} - 0.01);
  window.__timelines["main"] = tl;
}}
document.fonts.load('900 100px Archivo').then(() => document.fonts.ready).then(build);
</script>
</body></html>
"""
    (wd / "index.html").write_text(page)
    print("wrote index.html", len(chunks), "chunks", dur, "s")


if __name__ == "__main__":
    main()

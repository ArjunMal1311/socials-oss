"""Write index.html (HyperFrames) for the extrude-title edit from assets/timing.json.

    python3 build.py <workdir>

Every beat: your face full frame and a minimal caption (small white words, the key word "key" big and heavy in the middle).
A beat with "title": [first, last] also builds those words as a huge white 3D title (heavy italic, extruded grey sides, a soft
shadow), word by word as you say them, at the top ("pos": "top") or bottom of the frame; numbers in a title count up.
"""
import html
import json
import re
import sys
from pathlib import Path

W, H = 1080, 1920


def tidy(w):
    return re.sub(r"[^\w?'!$%.,-]", "", w).rstrip(".,")


def main():
    wd = Path(sys.argv[1])
    t = json.loads((wd / "assets" / "timing.json").read_text())
    words, beats, dur = t["words"], t["beats"], t["duration"]
    ext = ", ".join(f"{k * 0.8:.1f}px {k * 1.1:.1f}px 0 rgb({150 - k * 4},{150 - k * 4},{156 - k * 4})" for k in range(1, 21))
    divs, cues = [], []
    for bi, b in enumerate(beats):
        s0, s1 = b["span"]
        tt = set(range(b["title"][0], b["title"][1] + 1)) if b.get("title") else set()
        if tt:
            ws = "".join(f'<span id="x{i}" class="xw" data-n="{html.escape(tidy(words[i]["w"]))}">{html.escape(tidy(words[i]["w"]).upper())}</span> ' for i in sorted(tt))
            top = 150 if b.get("pos", "top") == "top" else 1180
            divs.append(f'<div class="ttl" id="tt{bi}" style="top:{top}px">{ws}</div>')
            cues.append({"k": "ttl", "id": f"tt{bi}", "t": b["t0"], "t1": b["t1"]})
            for i in sorted(tt):
                num = re.sub(r"[^0-9.]", "", words[i]["w"])
                cues.append({"k": "xw", "id": f"x{i}", "t": words[i]["s"], "num": float(num) if num and num != "." else None, "txt": tidy(words[i]["w"]).upper()})
        rest = [i for i in range(s0, s1 + 1) if i not in tt]
        if rest:
            cap = "".join(f'<span id="c{i}" class="{"ck" if i == b.get("key") else "cw"}">{html.escape(tidy(words[i]["w"]))}</span> ' for i in rest)
            divs.append(f'<div class="cap" id="cp{bi}" style="top:{1480 if tt and b.get("pos", "top") == "top" else (1000 if tt else 1300)}px">{cap}</div>')
            cues.append({"k": "cap", "id": f"cp{bi}", "t": b["t0"], "t1": b["t1"]})
            cues += [{"k": "cw", "id": f"c{i}", "t": words[i]["s"], "key": i == b.get("key")} for i in rest]
    page = f"""<!doctype html>
<html lang="en"><head><meta charset="UTF-8" />
<meta name="viewport" content="width={W}, height={H}" />
<title>extrude title edit</title>
<script src="https://cdn.jsdelivr.net/npm/gsap@3.14.2/dist/gsap.min.js"></script>
<style>
@font-face {{ font-family: "Archivo"; src: url("fonts/Archivo.ttf") format("truetype"); font-weight: 100 900; font-stretch: 62% 125%; }}
@font-face {{ font-family: "Inter"; src: url("fonts/Inter.ttf") format("truetype"); font-weight: 100 900; }}
body {{ margin: 0; background: #000; }}
#root {{ position: relative; width: 100%; height: 100%; overflow: hidden; background: #000; font-family: Inter, sans-serif; color: #fff; }}
#face {{ position: absolute; inset: 0; width: 100%; height: 100%; object-fit: cover; }}
.ttl {{ position: absolute; left: 40px; right: 40px; text-align: center; opacity: 0; font-family: Archivo; font-weight: 900; font-stretch: 95%;
  font-size: 200px; line-height: .95; letter-spacing: -.01em; color: #F8F8F6; transform: skewX(-9deg);
  text-shadow: {ext}, 16px 30px 40px rgba(0,0,0,.55); }}
.xw {{ display: inline-block; opacity: 0; white-space: nowrap; }}
.cap {{ position: absolute; left: 50px; right: 50px; text-align: center; opacity: 0; text-shadow: 0 3px 16px rgba(0,0,0,.6); }}
.cw {{ display: none; font-size: 40px; font-weight: 500; margin: 0 .12em; }}
.ck {{ display: none; font-size: 104px; font-weight: 800; letter-spacing: -.03em; margin: 0 .08em; }}
</style></head>
<body>
<div id="root" data-composition-id="main" data-start="0" data-width="{W}" data-height="{H}" data-duration="{dur}">
  <video id="face" src="assets/face.mp4" data-start="0" data-duration="{dur}" data-track-index="0" muted playsinline></video>
  {"".join(divs)}
</div>
<script>
const CUES = {json.dumps(cues)};
function fit() {{
  document.querySelectorAll(".ttl").forEach(el => {{
    el.querySelectorAll(".xw").forEach(x => {{ const w = x.scrollWidth; if (w > 990) x.style.fontSize = Math.floor(200 * 990 / w) + "px"; }});
  }});
}}
function build() {{
  fit();
  const tl = gsap.timeline({{ paused: true }});
  for (const c of CUES) {{
    const el = document.getElementById(c.id);
    if (c.k === "ttl" || c.k === "cap") {{ tl.set(el, {{ opacity: 1 }}, c.t); tl.set(el, {{ opacity: 0 }}, c.t1); }}
    else if (c.k === "xw") {{
      tl.fromTo(el, {{ opacity: 0, scale: 1.5, y: -40, filter: "blur(8px)" }}, {{ opacity: 1, scale: 1, y: 0, filter: "blur(0px)", duration: 0.2, ease: "power3.out", immediateRender: false }}, c.t);
      if (c.num !== null) {{
        const o = {{ v: 0 }}, dec = (c.txt.split(".")[1] || "").replace(/[^0-9]/g, "").length, suf = c.txt.replace(/[0-9.,]/g, "");
        el.textContent = "0" + suf;
        tl.fromTo(o, {{ v: 0 }}, {{ v: c.num, duration: 0.6, ease: "power2.out", immediateRender: false,
          onUpdate: () => {{ el.textContent = Number(o.v.toFixed(dec)).toLocaleString("en-US", {{ minimumFractionDigits: dec }}) + suf; }} }}, c.t);
      }}
    }} else if (c.k === "cw") {{
      tl.set(el, {{ display: "inline-block" }}, c.t);
      if (c.key) tl.fromTo(el, {{ opacity: 0, scale: 1.3 }}, {{ opacity: 1, scale: 1, duration: 0.15, ease: "power3.out", immediateRender: false }}, c.t);
    }}
  }}
  tl.to({{}}, {{ duration: 0.01 }}, {dur} - 0.01);
  window.__timelines["main"] = tl;
}}
document.fonts.load('900 150px Archivo').then(() => document.fonts.load('500 40px Inter')).then(() => document.fonts.ready).then(build);
</script>
</body></html>
"""
    (wd / "index.html").write_text(page)
    print("wrote index.html", len(cues), "cues", dur, "s")


if __name__ == "__main__":
    main()

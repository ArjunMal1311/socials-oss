"""Write index.html (HyperFrames) for the filler-cut preview from assets/report.json.

    python3 build.py <workdir>

The cleaned clip full frame with plain captions; a panel at the bottom shows the original clip's waveform with every cut in red,
a playhead that runs along the original and jumps over each cut, a label for each cut as it is skipped ("repeat: it is",
"0.7 s pause"), and a running total of time removed.
"""
import html
import json
import re
import subprocess
import sys
from pathlib import Path

W, H = 1080, 1920
PW, PX = 920, 80          # waveform width and left edge


def tidy(w):
    return re.sub(r"[^\w?'!$%.,-]", "", w).rstrip(".,")


def main():
    wd = Path(sys.argv[1])
    r = json.loads((wd / "assets" / "report.json").read_text())
    words, dur, od = r["words"], r["duration"], r["orig_duration"]
    if (wd / "assets" / "orig.mp4").exists():
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(wd / "assets" / "orig.mp4"), "-filter_complex",
                        f"aformat=channel_layouts=mono,showwavespic=s={PW}x150:colors=#E8E8E8:scale=sqrt", "-frames:v", "1", str(wd / "assets" / "wave.png")], check=True)
    x = lambda t: PX + t / od * PW
    boxes = "".join(f'<div class="cut {c["kind"]}" style="left:{x(c["t0"]):.0f}px;width:{max(4, x(c["t1"]) - x(c["t0"])):.0f}px"></div>' for c in r["cuts"])
    cues, labels, removed = [], [], 0.0
    segs = r["segments"]
    for k, (s, e, c0) in enumerate(segs):
        cues.append({"k": "ph", "x0": x(s), "x1": x(e), "t": c0, "d": e - s})
    for k, c in enumerate(r["cuts"]):
        nxt = next((sg for sg in segs if sg[0] >= c["t1"] - 1e-3), None)
        if not nxt:
            continue
        removed += c["t1"] - c["t0"]
        txt = f'{"repeat" if c["kind"] == "repeat" else c["kind"]}: {c["text"]}' if c["kind"] != "pause" else c["text"]
        labels.append(f'<div class="lab {c["kind"]}" id="lb{k}">&#9986; {html.escape(txt)}</div>')
        cues.append({"k": "lab", "id": f"lb{k}", "t": nxt[2], "tot": round(removed, 1)})
    caps = []
    for i, w in enumerate(words):
        lo = max(0, i - 3)
        caps.append(f'<div class="cap" id="cp{i}">{html.escape(" ".join(tidy(words[j]["w"]) for j in range(lo, i + 1)))}</div>')
        cues.append({"k": "cap", "id": f"cp{i}", "t": w["s"], "t1": words[i + 1]["s"] if i + 1 < len(words) else dur})
    page = f"""<!doctype html>
<html lang="en"><head><meta charset="UTF-8" />
<meta name="viewport" content="width={W}, height={H}" />
<title>filler cut</title>
<script src="https://cdn.jsdelivr.net/npm/gsap@3.14.2/dist/gsap.min.js"></script>
<style>
@font-face {{ font-family: "Inter"; src: url("fonts/Inter.ttf") format("truetype"); font-weight: 100 900; }}
body {{ margin: 0; background: #000; }}
#root {{ position: relative; width: 100%; height: 100%; overflow: hidden; background: #000; font-family: Inter, sans-serif; color: #fff; }}
#face {{ position: absolute; inset: 0; width: 100%; height: 100%; object-fit: cover; }}
#panel {{ position: absolute; left: 50px; right: 50px; top: 1500px; height: 340px; border-radius: 28px; background: rgba(14,14,16,.86);
  box-shadow: 0 20px 50px rgba(0,0,0,.5); }}
#panel .t {{ position: absolute; left: 30px; top: 22px; font-size: 26px; font-weight: 700; letter-spacing: .12em; color: #9A9AA2; }}
#tot {{ position: absolute; right: 30px; top: 16px; font-size: 34px; font-weight: 800; color: #FF5A5A; }}
#wave {{ position: absolute; left: {PX - 50}px; top: 90px; width: {PW}px; height: 150px; }}
.cut {{ position: absolute; top: 80px; height: 170px; background: rgba(255,70,70,.45); border-left: 2px solid #FF4646; border-right: 2px solid #FF4646; margin-left: -50px; }}
.cut.pause {{ background: rgba(255,170,60,.35); border-color: #FFAA3C; }}
#ph {{ position: absolute; top: 70px; height: 190px; width: 4px; margin-left: -52px; background: #fff; box-shadow: 0 0 12px #fff; }}
#lg {{ position: absolute; left: 30px; bottom: 22px; font-size: 24px; color: #9A9AA2; }}
#lg b {{ display: inline-block; width: 18px; height: 18px; border-radius: 4px; vertical-align: -2px; margin: 0 8px 0 18px; }}
.lab {{ position: absolute; left: 50%; top: 1400px; transform: translateX(-50%); padding: 12px 26px; border-radius: 30px; background: #FF4646;
  font-size: 34px; font-weight: 700; white-space: nowrap; opacity: 0; }}
.lab.pause {{ background: #E8902A; }}
.cap {{ position: absolute; left: 60px; right: 60px; top: 1250px; text-align: center; display: none; font-size: 64px; font-weight: 800; letter-spacing: -.02em;
  text-shadow: 0 4px 22px rgba(0,0,0,.65); }}
</style></head>
<body>
<div id="root" data-composition-id="main" data-start="0" data-width="{W}" data-height="{H}" data-duration="{dur}">
  <video id="face" src="assets/clean.mp4" data-start="0" data-duration="{dur}" data-track-index="0" muted playsinline></video>
  {"".join(caps)}
  <div id="panel"><div class="t">ORIGINAL TAKE · {od:.1f} S</div><div id="tot">-0.0 s</div><img id="wave" src="assets/wave.png" />{boxes}<div id="ph"></div>
    <div id="lg"><b style="background:#FF4646"></b>fillers and repeats<b style="background:#FFAA3C"></b>long pauses</div></div>
  {"".join(labels)}
</div>
<script>
const CUES = {json.dumps(cues)};
function build() {{
  const tl = gsap.timeline({{ paused: true }});
  const tot = document.getElementById("tot");
  for (const c of CUES) {{
    if (c.k === "ph") tl.fromTo("#ph", {{ left: c.x0 }}, {{ left: c.x1, duration: c.d, ease: "none", immediateRender: false }}, c.t);
    else if (c.k === "lab") {{
      const el = document.getElementById(c.id);
      tl.fromTo(el, {{ opacity: 0, y: 20, scale: .8 }}, {{ opacity: 1, y: 0, scale: 1, duration: .18, ease: "back.out(2)", immediateRender: false }}, c.t);
      tl.to(el, {{ opacity: 0, duration: .2 }}, c.t + 0.9);
      tl.call(() => {{}}, null, c.t);
      tl.set(tot, {{ textContent: "-" + c.tot.toFixed(1) + " s" }}, c.t);
    }} else if (c.k === "cap") {{
      const el = document.getElementById(c.id);
      tl.set(el, {{ display: "block" }}, c.t); tl.set(el, {{ display: "none" }}, c.t1);
    }}
  }}
  tl.to({{}}, {{ duration: 0.01 }}, {dur} - 0.01);
  window.__timelines["main"] = tl;
}}
document.fonts.load('800 60px Inter').then(() => document.fonts.ready).then(build);
</script>
</body></html>
"""
    (wd / "index.html").write_text(page)
    print("wrote index.html", len(cues), "cues", dur, "s")


if __name__ == "__main__":
    main()

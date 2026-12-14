"""Write index.html (HyperFrames) for the sticky-note edit from assets/timing.json.

    python3 build.py <workdir>

talk beats: you full frame; sticky notes ("notes": [{"at": word, "text": "..."}]) slap on around you as you say them and stay,
so the frame fills up like a planning wall; a plain bold caption shows your last few words.
screen beats: you dimmed behind a retro monitor; the "head" words type onto the screen in yellow as you say them, "sub" under them.
Notes keep their places on screen beats too.
"""
import html
import json
import re
import sys
from pathlib import Path

W, H = 1080, 1920
COLS = ["#F7E35A", "#F78FB3", "#7FD8E8", "#A8E06B", "#F9A65A", "#C9A7F5"]
SLOTS = [(40, 90, -5), (830, 110, 4), (300, 80, 3), (836, 470, -4), (560, 100, -3), (830, 830, 5), (60, 1570, -3), (820, 1560, 4)]   # clear of the face


def tidy(w):
    return re.sub(r"[^\w?'!$%.,/-]", "", w).rstrip(".,")


def main():
    wd = Path(sys.argv[1])
    t = json.loads((wd / "assets" / "timing.json").read_text())
    words, beats, dur = t["words"], t["beats"], t["duration"]
    notes, screens, caps, cues = [], [], [], []
    n = 0
    for bi, b in enumerate(beats):
        s0, s1 = b["span"]
        mode = b.get("mode", "talk")
        cues.append({"k": "beat", "m": mode, "t": b["t0"], "t1": b["t1"]})
        for nt in b.get("notes", []):
            x, y, r = SLOTS[n % len(SLOTS)]
            notes.append(f'<div class="note" id="n{n}" style="left:{x}px;top:{y}px;background:{COLS[n % len(COLS)]};--r:{r}deg">'
                         f'<i></i>{html.escape(nt["text"])}</div>')
            cues.append({"k": "note", "id": f"n{n}", "t": words[nt["at"]]["s"]})
            n += 1
        if mode == "screen":
            hd = range(b["head"][0], b["head"][1] + 1)
            head = " ".join(f'<span id="h{i}" class="hw">{html.escape(tidy(words[i]["w"]).upper())}</span>' for i in hd)
            screens.append(f'<div class="crt" id="sc{bi}"><div class="glass"><div class="hd">{head}</div><div class="sub">{html.escape(b.get("sub", ""))}</div></div></div>')
            cues.append({"k": "screen", "id": f"sc{bi}", "t": b["t0"], "t1": b["t1"]})
            cues += [{"k": "hw", "id": f"h{i}", "t": words[i]["s"]} for i in hd]
        else:
            for i in range(s0, s1 + 1):
                lo = max(s0, i - 3)
                caps.append(f'<div class="cap" id="cp{i}">{html.escape(" ".join(tidy(words[j]["w"]) for j in range(lo, i + 1)).upper())}</div>')
                cues.append({"k": "cap", "id": f"cp{i}", "t": words[i]["s"], "t1": words[i + 1]["s"] if i < s1 else b["t1"]})
    page = f"""<!doctype html>
<html lang="en"><head><meta charset="UTF-8" />
<meta name="viewport" content="width={W}, height={H}" />
<title>sticky note edit</title>
<script src="https://cdn.jsdelivr.net/npm/gsap@3.14.2/dist/gsap.min.js"></script>
<style>
@font-face {{ font-family: "Archivo"; src: url("fonts/Archivo.ttf") format("truetype"); font-weight: 100 900; font-stretch: 62% 125%; }}
@font-face {{ font-family: "Inter"; src: url("fonts/Inter.ttf") format("truetype"); font-weight: 100 900; }}
body {{ margin: 0; background: #000; }}
#root {{ position: relative; width: 100%; height: 100%; overflow: hidden; background: #000; font-family: Inter, sans-serif; color: #fff; }}
#vw {{ position: absolute; inset: 0; }}
#face {{ position: absolute; inset: 0; width: 100%; height: 100%; object-fit: cover; }}
.note {{ position: absolute; width: 214px; height: 200px; padding: 40px 18px 14px; box-sizing: border-box; color: #1E1E1E; opacity: 0;
  font-family: Archivo; font-weight: 800; font-stretch: 80%; font-size: 40px; line-height: 1.02; text-transform: uppercase;
  transform: rotate(var(--r)); box-shadow: 4px 10px 18px rgba(0,0,0,.4); }}
.note i {{ position: absolute; left: 70px; top: -12px; width: 74px; height: 28px; background: rgba(255,255,255,.55); transform: rotate(-4deg); }}
.crt {{ position: absolute; left: 150px; top: 560px; width: 780px; height: 620px; border-radius: 46px; background: linear-gradient(160deg, #E4DCC6, #B9AE92);
  box-shadow: 0 30px 70px rgba(0,0,0,.6), inset 0 -8px 0 rgba(0,0,0,.15); opacity: 0; }}
.glass {{ position: absolute; inset: 50px 50px 70px; border-radius: 40px / 50px; background: radial-gradient(ellipse at 50% 40%, #2A2A2A, #0B0B0B 75%);
  box-shadow: inset 0 0 50px rgba(0,0,0,.9); display: flex; flex-direction: column; align-items: center; justify-content: center; text-align: center; overflow: hidden; }}
.glass::after {{ content: ""; position: absolute; inset: 0; background: repeating-linear-gradient(0deg, rgba(255,255,255,.04) 0 2px, transparent 2px 5px); }}
.hd {{ font-family: Archivo; font-weight: 900; font-stretch: 85%; font-size: 120px; line-height: .95; color: #F4E04D; padding: 0 30px;
  text-shadow: 0 0 18px rgba(244,224,77,.45); }}
.hw {{ display: none; }}
.sub {{ margin-top: 16px; font-size: 32px; font-weight: 700; letter-spacing: .06em; text-transform: uppercase; color: #fff; }}
.cap {{ position: absolute; left: 60px; right: 60px; top: 1450px; text-align: center; display: none; font-family: Archivo; font-weight: 900;
  font-stretch: 85%; font-size: 74px; line-height: 1; text-shadow: 0 4px 0 rgba(0,0,0,.6), 0 8px 26px rgba(0,0,0,.5); }}
</style></head>
<body>
<div id="root" data-composition-id="main" data-start="0" data-width="{W}" data-height="{H}" data-duration="{dur}">
  <div id="vw"><video id="face" src="assets/face.mp4" data-start="0" data-duration="{dur}" data-track-index="0" muted playsinline></video></div>
  {"".join(screens)}
  {"".join(notes)}
  {"".join(caps)}
</div>
<script>
const CUES = {json.dumps(cues)};
function build() {{
  const tl = gsap.timeline({{ paused: true }});
  for (const c of CUES) {{
    const el = c.id ? document.getElementById(c.id) : null;
    if (c.k === "beat" && c.m === "screen") {{
      tl.to("#vw", {{ filter: "brightness(.35) blur(4px)", duration: 0.2 }}, c.t);
      tl.to("#vw", {{ filter: "brightness(1) blur(0px)", duration: 0.2 }}, c.t1 - 0.05);
    }} else if (c.k === "note") {{
      tl.fromTo(el, {{ opacity: 0, scale: 1.6, rotation: 0 }}, {{ opacity: 1, scale: 1, rotation: "+=0", duration: 0.16, ease: "power4.in", immediateRender: false }}, c.t);
    }} else if (c.k === "screen") {{
      tl.fromTo(el, {{ opacity: 0, scale: .9 }}, {{ opacity: 1, scale: 1, duration: 0.22, ease: "power3.out", immediateRender: false }}, c.t);
      tl.set(el, {{ opacity: 0 }}, c.t1);
    }} else if (c.k === "hw") {{ tl.set(el, {{ display: "inline" }}, c.t); }}
    else if (c.k === "cap") {{ tl.set(el, {{ display: "block" }}, c.t); tl.set(el, {{ display: "none" }}, c.t1); }}
  }}
  tl.to({{}}, {{ duration: 0.01 }}, {dur} - 0.01);
  window.__timelines["main"] = tl;
}}
document.fonts.load('900 100px Archivo').then(() => document.fonts.ready).then(build);
</script>
</body></html>
"""
    (wd / "index.html").write_text(page)
    print("wrote index.html", len(cues), "cues", dur, "s")


if __name__ == "__main__":
    main()

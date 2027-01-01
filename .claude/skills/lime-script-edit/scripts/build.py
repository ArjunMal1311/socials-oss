"""Write index.html (HyperFrames) for the lime-script edit from assets/timing.json.

    python3 build.py <workdir>

talk beats: you in a dark cinematic grade with a black fade at the bottom and a name lower third (name + outlined pill).
Captions: small lowercase words as you say them; the "big" words in large lime, the "script" word in a flowing script.
popup beats: you darkened and blurred behind a retro desktop dialog (title bar, headline words typed in as you say them, Done).
"""
import html
import json
import re
import sys
from pathlib import Path

W, H = 1080, 1920
LIME = "#D8F35A"


def tidy(w):
    return re.sub(r"[^\w?'!$%.,-]", "", w).rstrip(".,")


def main():
    wd = Path(sys.argv[1])
    t = json.loads((wd / "assets" / "timing.json").read_text())
    words, beats, dur = t["words"], t["beats"], t["duration"]
    divs, cues = [], []
    for bi, b in enumerate(beats):
        s0, s1 = b["span"]
        mode = b.get("mode", "talk")
        cues.append({"k": "beat", "m": mode, "t": b["t0"], "t1": b["t1"]})
        if mode == "popup":
            hd = set(range(b["head"][0], b["head"][1] + 1))
            head = " ".join(f'<span id="h{i}" class="hw">{html.escape(tidy(words[i]["w"]).upper())}</span>' for i in sorted(hd))
            divs.append(f'<div class="pop" id="pp{bi}"><div class="bar"><span>{html.escape(b.get("window", "Note"))}</span><i>&times;</i></div>'
                        f'<div class="pb"><div class="ph">{head}</div><div class="btn">{html.escape(b.get("button", "Done"))}</div></div></div>')
            cues.append({"k": "pop", "id": f"pp{bi}", "t": b["t0"], "t1": b["t1"]})
            cues += [{"k": "hw", "id": f"h{i}", "t": words[i]["s"]} for i in sorted(hd)]
            continue
        big = set(range(b["big"][0], b["big"][1] + 1)) if b.get("big") else set()
        sm = "".join(f'<span id="c{i}" class="cs">{html.escape(tidy(words[i]["w"]).lower())}</span> ' for i in range(s0, s1 + 1) if i not in big)
        bg = "".join(f'<span id="c{i}" class="{"cx" if i == b.get("script") else "cb"}">{html.escape(tidy(words[i]["w"]).lower())}</span> '
                     for i in sorted(big))
        divs.append(f'<div class="cap" id="cp{bi}"><div class="sm">{sm}</div><div class="bg">{bg}</div></div>')
        cues.append({"k": "cap", "id": f"cp{bi}", "t": b["t0"], "t1": b["t1"]})
        cues += [{"k": "cw", "id": f"c{i}", "t": words[i]["s"], "big": i in big} for i in range(s0, s1 + 1)]
    page = f"""<!doctype html>
<html lang="en"><head><meta charset="UTF-8" />
<meta name="viewport" content="width={W}, height={H}" />
<title>lime script edit</title>
<script src="https://cdn.jsdelivr.net/npm/gsap@3.14.2/dist/gsap.min.js"></script>
<style>
@font-face {{ font-family: "Inter"; src: url("fonts/Inter.ttf") format("truetype"); font-weight: 100 900; }}
@font-face {{ font-family: "Archivo"; src: url("fonts/Archivo.ttf") format("truetype"); font-weight: 100 900; font-stretch: 62% 125%; }}
@font-face {{ font-family: "Script"; src: url("fonts/GreatVibes.ttf") format("truetype"); }}
body {{ margin: 0; background: #000; }}
#root {{ position: relative; width: 100%; height: 100%; overflow: hidden; background: #000; font-family: Inter, sans-serif; color: #fff; }}
#vw {{ position: absolute; inset: 0; }}
#face {{ position: absolute; inset: 0; width: 100%; height: 100%; object-fit: cover; }}
#fade {{ position: absolute; left: 0; right: 0; bottom: 0; height: 48%; background: linear-gradient(to bottom, rgba(0,0,0,0), rgba(0,0,0,.7) 50%, rgba(0,0,0,.95)); }}
#lt {{ position: absolute; left: 70px; top: 1560px; }}
#lt b {{ display: block; font-size: 58px; font-weight: 700; letter-spacing: -.02em; }}
#lt small {{ display: inline-block; margin-top: 10px; padding: 6px 18px; border: 2px solid rgba(255,255,255,.7); border-radius: 30px; font-size: 24px; }}
.cap {{ position: absolute; left: 40px; right: 40px; top: 1270px; text-align: center; opacity: 0; text-shadow: 0 3px 18px rgba(0,0,0,.7); }}
.sm {{ font-size: 40px; font-weight: 400; min-height: 48px; }}
.bg {{ color: {LIME}; font-size: 112px; font-weight: 700; letter-spacing: -.04em; line-height: 1; }}
.cs, .cb, .cx {{ display: none; }}
.cx {{ font-family: Script; font-weight: 400; font-size: 1.35em; letter-spacing: 0; }}
.pop {{ position: absolute; left: 130px; width: 820px; top: 720px; opacity: 0; background: #C9C9C9; color: #111;
  border: 4px solid; border-color: #F4F4F4 #4A4A4A #4A4A4A #F4F4F4; box-shadow: 10px 14px 0 rgba(0,0,0,.45); }}
.bar {{ display: flex; justify-content: space-between; align-items: center; padding: 8px 14px; color: #fff; font-size: 28px; font-weight: 700;
  background: linear-gradient(90deg, #0A1F8F, #3A7BD5); }}
.bar i {{ font-style: normal; width: 38px; height: 34px; background: #C9C9C9; color: #111; text-align: center; line-height: 32px;
  border: 3px solid; border-color: #F4F4F4 #4A4A4A #4A4A4A #F4F4F4; }}
.pb {{ padding: 50px 40px 40px; text-align: center; }}
.ph {{ font-family: Archivo; font-weight: 900; font-stretch: 85%; font-size: 92px; line-height: 1; min-height: 92px; }}
.hw {{ display: none; }}
.btn {{ display: inline-block; margin-top: 40px; padding: 12px 70px; font-size: 32px; border: 4px solid; border-color: #F4F4F4 #4A4A4A #4A4A4A #F4F4F4;
  outline: 2px dotted #333; outline-offset: -12px; }}
</style></head>
<body>
<div id="root" data-composition-id="main" data-start="0" data-width="{W}" data-height="{H}" data-duration="{dur}">
  <div id="vw"><video id="face" src="assets/face.mp4" data-start="0" data-duration="{dur}" data-track-index="0" muted playsinline></video>
  <div id="fade"></div>
  <div id="lt"><b>{html.escape(t.get("name", ""))}</b><small>{html.escape(t.get("title", ""))}</small></div></div>
  {"".join(divs)}
</div>
<script>
const CUES = {json.dumps(cues)};
function build() {{
  const tl = gsap.timeline({{ paused: true }});
  for (const c of CUES) {{
    const el = c.id ? document.getElementById(c.id) : null;
    if (c.k === "beat") {{
      if (c.m === "popup") {{
        tl.to("#vw", {{ filter: "blur(10px) brightness(.45)", duration: 0.2 }}, c.t);
        tl.to("#vw", {{ filter: "blur(0px) brightness(1)", duration: 0.2 }}, c.t1 - 0.05);
      }}
    }} else if (c.k === "cap") {{ tl.set(el, {{ opacity: 1 }}, c.t); tl.set(el, {{ opacity: 0 }}, c.t1); }}
    else if (c.k === "cw") {{
      tl.set(el, {{ display: "inline-block" }}, c.t);
      tl.fromTo(el, {{ opacity: 0, y: c.big ? 20 : 8 }}, {{ opacity: 1, y: 0, duration: c.big ? 0.18 : 0.1, ease: "power2.out", immediateRender: false }}, c.t);
    }} else if (c.k === "pop") {{
      tl.fromTo(el, {{ opacity: 0, scale: .6 }}, {{ opacity: 1, scale: 1, duration: 0.16, ease: "steps(4)", immediateRender: false }}, c.t + 0.05);
      tl.set(el, {{ opacity: 0 }}, c.t1);
    }} else if (c.k === "hw") {{
      tl.set(el, {{ display: "inline" }}, c.t);
    }}
  }}
  tl.to({{}}, {{ duration: 0.01 }}, {dur} - 0.01);
  window.__timelines["main"] = tl;
}}
document.fonts.load('700 100px Inter').then(() => document.fonts.load('400 100px Script')).then(() => document.fonts.load('900 90px Archivo')).then(() => document.fonts.ready).then(build);
</script>
</body></html>
"""
    (wd / "index.html").write_text(page)
    print("wrote index.html", len(cues), "cues", dur, "s")


if __name__ == "__main__":
    main()

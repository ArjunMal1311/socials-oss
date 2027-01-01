"""Write index.html (HyperFrames) with word-timed captions in one of six styles per beat, from assets/timing.json.

    python3 build.py <workdir>

Each beat picks a "style" (the "key" word gets the accent):
  bold     heavy condensed caps, thick black outline, key word yellow and bigger, words pop in
  karaoke  a dark rounded pill with the whole line; the word being said lights gold
  serif    small sans words, the key word big in serif italic
  box      white bold words, the key word inside a blue box that wipes in
  neon     thin glowing outline letters, the key word in pink
  type     monospace on a black strip, typed letter by letter with a caret
Captions sit at "caption_y" (share of the height, 0.74 default). "show_style": true adds a small tag naming the style.
"""
import html
import json
import re
import sys
from pathlib import Path

W, H = 1080, 1920
NAMES = {"bold": "BOLD", "karaoke": "KARAOKE", "serif": "SERIF MIX", "box": "HIGHLIGHT BOX", "neon": "NEON", "type": "TYPEWRITER"}


def tidy(w):
    return re.sub(r"[^\w?'!$%.,-]", "", w).rstrip(".,")


def main():
    wd = Path(sys.argv[1])
    t = json.loads((wd / "assets" / "timing.json").read_text())
    words, beats, dur = t["words"], t["beats"], t["duration"]
    cy = int(H * t.get("caption_y", 0.74))
    divs, cues = [], []
    for bi, b in enumerate(beats):
        st, s0, s1, key = b.get("style", "bold"), b["span"][0], b["span"][1], b.get("key")
        cur, lines = [], []
        for i in range(s0, s1 + 1):
            cur.append(i)
            if len(cur) == (4 if st in ("karaoke", "type") else 3) or i == s1 or re.search(r"[.,!?]$", words[i]["w"]):
                lines.append(cur)
                cur = []
        if t.get("show_style"):
            divs.append(f'<div class="tag" id="tg{bi}">STYLE {bi + 1} · {NAMES.get(st, st.upper())}</div>')
            cues.append({"k": "blk", "id": f"tg{bi}", "t": b["t0"], "t1": b["t1"]})
        for li, ln in enumerate(lines):
            lid = f"l{bi}_{li}"
            t1 = words[lines[li + 1][0]]["s"] if li + 1 < len(lines) else b["t1"]
            if st == "type":
                txt = " ".join(tidy(words[i]["w"]) for i in ln)
                chars, pos = "", 0
                for i in ln:
                    w = tidy(words[i]["w"]) + " "
                    span = max(0.04, words[i]["e"] - words[i]["s"])
                    for k, ch in enumerate(w):
                        chars += f'<span id="{lid}c{pos}">{html.escape(ch) if ch != " " else "&nbsp;"}</span>'
                        cues.append({"k": "ch", "id": f"{lid}c{pos}", "t": round(words[i]["s"] + span * k / len(w), 3)})
                        pos += 1
                divs.append(f'<div class="cap s-type" id="{lid}" style="top:{cy}px"><div class="strip">{chars}<u></u></div></div>')
            else:
                sp = "".join(f'<span id="w{i}" class="w{" key" if i == key else ""}">{html.escape(tidy(words[i]["w"]).upper() if st in ("bold", "box") else tidy(words[i]["w"]))}</span> ' for i in ln)
                divs.append(f'<div class="cap s-{st}" id="{lid}" style="top:{cy}px"><div class="in">{sp}</div></div>')
                cues += [{"k": "w", "st": st, "id": f"w{i}", "t": words[i]["s"], "e": words[i]["e"], "key": i == key} for i in ln]
            cues.append({"k": "blk", "id": lid, "t": words[ln[0]]["s"] - 0.02, "t1": t1})
    page = f"""<!doctype html>
<html lang="en"><head><meta charset="UTF-8" />
<meta name="viewport" content="width={W}, height={H}" />
<title>caption pack</title>
<script src="https://cdn.jsdelivr.net/npm/gsap@3.14.2/dist/gsap.min.js"></script>
<style>
@font-face {{ font-family: "Archivo"; src: url("fonts/Archivo.ttf") format("truetype"); font-weight: 100 900; font-stretch: 62% 125%; }}
@font-face {{ font-family: "Inter"; src: url("fonts/Inter.ttf") format("truetype"); font-weight: 100 900; }}
@font-face {{ font-family: "ISerif"; src: url("fonts/InstrumentSerif-Italic.ttf") format("truetype"); font-style: italic; }}
body {{ margin: 0; background: #000; }}
#root {{ position: relative; width: 100%; height: 100%; overflow: hidden; background: #000; font-family: Inter, sans-serif; color: #fff; }}
#face {{ position: absolute; inset: 0; width: 100%; height: 100%; object-fit: cover; }}
.tag {{ position: absolute; left: 50%; top: 150px; transform: translateX(-50%); padding: 10px 26px; border-radius: 30px; background: rgba(0,0,0,.6);
  font-size: 28px; font-weight: 700; letter-spacing: .12em; opacity: 0; white-space: nowrap; }}
.cap {{ position: absolute; left: 50px; right: 50px; text-align: center; transform: translateY(-50%); opacity: 0; }}
.w {{ display: inline-block; }}
.s-bold .w {{ font-family: Archivo; font-weight: 900; font-stretch: 88%; font-size: 100px; -webkit-text-stroke: 14px #000; paint-order: stroke fill;
  text-shadow: 0 8px 0 rgba(0,0,0,.5); margin: 0 .06em; opacity: 0; }}
.s-bold .key {{ color: #FFE11F; font-size: 118px; }}
.s-karaoke .in {{ display: inline-block; padding: 18px 30px; border-radius: 26px; background: rgba(12,12,14,.78); }}
.s-karaoke .w {{ font-size: 60px; font-weight: 700; color: rgba(255,255,255,.55); margin: 0 .1em; }}
.s-serif .w {{ font-size: 50px; font-weight: 500; text-shadow: 0 3px 18px rgba(0,0,0,.6); opacity: 0; margin: 0 .1em; }}
.s-serif .key {{ display: block; font-family: ISerif; font-style: italic; font-weight: 400; font-size: 140px; line-height: .95; }}
.s-box .w {{ font-family: Archivo; font-weight: 800; font-stretch: 95%; font-size: 84px; text-shadow: 0 4px 18px rgba(0,0,0,.55); opacity: 0; margin: 0 .08em; position: relative; }}
.s-box .key {{ padding: 0 .18em; background: linear-gradient(#2F6BFF, #2F6BFF) no-repeat left / 0% 100%; text-shadow: none; }}
.s-neon .w {{ font-family: Archivo; font-weight: 700; font-stretch: 100%; font-size: 96px; color: transparent; -webkit-text-stroke: 3px #7DF9FF;
  filter: drop-shadow(0 0 10px #7DF9FF) drop-shadow(0 0 26px #22D3EE); opacity: 0; margin: 0 .08em; }}
.s-neon .key {{ -webkit-text-stroke-color: #FF6AD5; filter: drop-shadow(0 0 10px #FF6AD5) drop-shadow(0 0 28px #E11D8F); }}
.s-type .strip {{ display: inline-block; padding: 16px 26px; background: #000; font-family: monospace; font-size: 58px; color: #E8FFE8; text-align: left; }}
.s-type span {{ display: none; }}
.s-type u {{ display: inline-block; width: 26px; height: 56px; background: #E8FFE8; vertical-align: -8px; text-decoration: none; }}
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
    if (c.k === "blk") {{ tl.set(el, {{ opacity: 1 }}, c.t); tl.set(el, {{ opacity: 0 }}, c.t1); }}
    else if (c.k === "ch") {{ tl.set(el, {{ display: "inline" }}, c.t); }}
    else if (c.k === "w") {{
      if (c.st === "bold") tl.fromTo(el, {{ opacity: 0, scale: c.key ? 1.6 : .7 }}, {{ opacity: 1, scale: 1, duration: .14, ease: "back.out(2.4)", immediateRender: false }}, c.t);
      else if (c.st === "karaoke") {{ tl.set(el, {{ color: "#FFC83D", scale: 1.08 }}, c.t); tl.set(el, {{ color: "#FFFFFF", scale: 1 }}, c.e); }}
      else if (c.st === "serif") tl.fromTo(el, {{ opacity: 0, y: c.key ? 20 : 10, filter: c.key ? "blur(8px)" : "blur(0px)" }}, {{ opacity: 1, y: 0, filter: "blur(0px)", duration: .2, immediateRender: false }}, c.t);
      else if (c.st === "box") {{
        tl.fromTo(el, {{ opacity: 0, y: 14 }}, {{ opacity: 1, y: 0, duration: .12, immediateRender: false }}, c.t);
        if (c.key) tl.to(el, {{ backgroundSize: "100% 100%", duration: .25, ease: "power2.out" }}, c.t + .05);
      }} else if (c.st === "neon") tl.fromTo(el, {{ opacity: 0 }}, {{ opacity: 1, duration: .06, repeat: 2, yoyo: false, immediateRender: false }}, c.t);
    }}
  }}
  tl.to({{}}, {{ duration: 0.01 }}, {dur} - 0.01);
  window.__timelines["main"] = tl;
}}
document.fonts.load('900 100px Archivo').then(() => document.fonts.load('italic 100px ISerif')).then(() => document.fonts.load('700 60px Inter')).then(() => document.fonts.ready).then(build);
</script>
</body></html>
"""
    (wd / "index.html").write_text(page)
    print("wrote index.html", len(cues), "cues", dur, "s")


if __name__ == "__main__":
    main()

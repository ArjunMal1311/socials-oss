"""Write index.html (HyperFrames) for the slam-word edit from assets/timing.json.

    python3 build.py <workdir>

Layers, back to front:
  camera (shakes on every slam): [bg.mp4 (graded) + top fade] -> giant marquee word (behind the head) -> [person.webm (alpha)]
  the two [ ] layers move down together on beats where the head starts too high, so the word has room above it
  then, outside the camera: captions on a dark plate (word by word, key words on a blue block) and the context chip.
"""
import html
import json
import re
import sys
from pathlib import Path

W, H = 1080, 1920


def rgb(hexc):
    hexc = hexc.lstrip("#")
    return ",".join(str(int(hexc[k:k + 2], 16)) for k in (0, 2, 4))


def tidy(w):
    return re.sub(r"[^\w?'!$%.,-]", "", w).rstrip(".,")


def chunks(words, groups):
    """Caption chunks of 1-3 words, never across a beat, a pause over 0.2 s or a sentence end."""
    gid = {}
    for gi, g in enumerate(groups):
        for i in range(g["span"][0], g["span"][1] + 1):
            gid[i] = gi
    out, cur = [], []
    for i, w in enumerate(words):
        if cur and (len(cur) == 3 or gid.get(i) != gid.get(cur[-1]) or w["s"] - words[cur[-1]]["e"] > 0.2
                    or re.search(r"[.!?,]$", words[cur[-1]]["w"])):
            out.append(cur)
            cur = []
        cur.append(i)
    if cur:
        out.append(cur)
    return out


def main():
    wd = Path(sys.argv[1])
    t = json.loads((wd / "assets" / "timing.json").read_text())
    words, groups, dur = t["words"], t["groups"], t["duration"]
    C = rgb(t.get("color", "#2F5BFF"))
    HEAD_MIN = 0.27       # the head never starts above this; when it does, the shot is pushed down and the top fades to black
    CAP_Y = t.get("caption_y", 0.79)
    accent = {i for g in groups for i in g["big"]}

    behind, front, cues = [], [], []
    for gi, g in enumerate(groups):
        key = " ".join(tidy(words[i]["w"]) for i in g["big"]).upper()
        t_in = round(max(0.0, words[g["big"][0]]["s"] - 0.04), 3)
        t_out = round(g["t1"], 3)
        ht = g.get("head_top", t.get("head_top", 0.2))
        shift = max(0.0, HEAD_MIN - ht)                                  # share of the height the shot moves down
        top_y = min(0.45, max(ht, HEAD_MIN) - 0.022)                       # the head covers the bottom of the word
        cues.append({"k": "shift", "t": round(g["t0"], 3), "y": round(shift * H)})
        rep = "".join(f'<span class="rep">{html.escape(key)}</span>' for _ in range(8))
        behind.append(f'<div id="m{gi}" class="marq" style="top:{top_y * 100:.1f}%"><div class="track">{rep}</div></div>')
        cues.append({"k": "marquee", "id": f"m{gi}", "t": t_in, "t1": t_out, "last": gi == len(groups) - 1})
        if g.get("chip"):
            front.append(f'<div id="c{gi}" class="chip"><i></i>{html.escape(g["chip"])}</div>')
            cues.append({"k": "chip", "id": f"c{gi}", "t": round(g["t0"] + 0.05, 3), "t1": t_out})

    plates = []
    for ci, ch in enumerate(chunks(words, groups)):
        spans = []
        for i in ch:
            cls = "w acc" if i in accent else "w"
            spans.append(f'<span id="w{i}" class="{cls}">{html.escape(tidy(words[i]["w"]))}</span>')
            cues.append({"k": "acc" if i in accent else "word", "id": f"w{i}", "t": round(words[i]["s"], 3)})
        front.append(f'<div id="p{ci}" class="plate" style="top:{CAP_Y * 100:.1f}%">{"".join(spans)}</div>')
        plates.append({"k": "plate", "id": f"p{ci}", "t": round(max(0.0, words[ch[0]]["s"] - 0.02), 3), "t1": 0})
    for a, b in zip(plates, plates[1:]):            # a plate stays until the next one starts
        a["t1"] = b["t"]
    if plates:
        plates[-1]["t1"] = dur
    cues += plates

    page = f"""<!doctype html>
<html lang="en"><head><meta charset="UTF-8" />
<meta name="viewport" content="width={W}, height={H}" />
<title>slam word edit</title>
<script src="https://cdn.jsdelivr.net/npm/gsap@3.14.2/dist/gsap.min.js"></script>
<style>
@font-face {{ font-family: "Inter"; src: url("fonts/Inter.ttf") format("truetype"); font-weight: 100 900; }}
@font-face {{ font-family: "Archivo"; src: url("fonts/Archivo.ttf") format("truetype"); font-weight: 100 900; font-stretch: 62% 125%; }}
@font-face {{ font-family: "ISerif"; src: url("fonts/InstrumentSerif-Italic.ttf") format("truetype"); font-style: italic; }}
body {{ margin: 0; background: #000; }}
#root {{ position: relative; width: 100%; height: 100%; overflow: hidden; background: #000; font-family: Inter, sans-serif; }}
#cam {{ position: absolute; inset: 0; }}
.vid {{ position: absolute; inset: 0; width: 100%; height: 100%; object-fit: cover; }}
.layer {{ position: absolute; inset: 0; }}
.mv {{ position: absolute; inset: 0; }}
#pw {{ -webkit-mask-image: linear-gradient(to bottom, transparent 0%, #000 9%); mask-image: linear-gradient(to bottom, transparent 0%, #000 9%); }}
#fade {{ position: absolute; inset: 0; background: linear-gradient(to bottom, #000 0%, rgba(0,0,0,.9) 8%, rgba(0,0,0,.3) 20%, rgba(0,0,0,0) 30%); }}
.marq {{ position: absolute; left: 0; width: 100%; height: 0; opacity: 0; }}
.track {{ position: absolute; left: 0; top: 0; transform: translateY(-50%); white-space: nowrap; }}
.marq .rep {{ display: inline-block; padding-right: .32em; font-family: Archivo; font-weight: 800; font-stretch: 100%; letter-spacing: 0.03em;
  line-height: 1; color: rgb({C}); text-shadow: 0 0 6px rgba({C},1), 0 0 22px rgba({C},.9), 0 0 50px rgba({C},.7), 0 0 110px rgba({C},.45); }}
.plate {{ position: absolute; left: 50%; transform: translate(-50%, -50%); white-space: nowrap; opacity: 0;
  background: rgba(30,30,36,.78); border-radius: 18px; padding: 8px 22px 12px; font-size: 76px; font-weight: 600; color: #fff;
  letter-spacing: -0.01em; box-shadow: 0 6px 30px rgba(0,0,0,.35); }}
.w {{ display: none; opacity: 0; margin: 0 .12em; }}
.acc {{ font-family: ISerif; font-style: italic; font-weight: 400; font-size: 86px; padding: 0 16px 2px; border-radius: 10px;
  background: rgb({C}); box-shadow: 0 0 22px rgba({C},.85), 0 0 60px rgba({C},.45); clip-path: inset(0 100% 0 0 round 10px); }}
.chip {{ position: absolute; left: 54px; top: 128px; opacity: 0; display: flex; align-items: center; gap: 14px; font-size: 30px; font-weight: 500;
  color: rgba(255,255,255,.92); background: rgba(22,22,30,.8); border-radius: 40px; padding: 10px 24px 10px 16px; }}
.chip i {{ width: 22px; height: 22px; border-radius: 50%; background: rgb({C}); box-shadow: 0 0 12px rgba({C},.9); }}
</style></head>
<body>
<div id="root" data-composition-id="main" data-start="0" data-width="{W}" data-height="{H}" data-duration="{dur}">
  <div id="cam">
    <div id="vw" class="mv"><video id="bg" class="vid" src="assets/bg.mp4" data-start="0" data-duration="{dur}" data-track-index="0" muted playsinline></video>
    <div id="fade"></div></div>
    <div id="behind" class="layer">{"".join(behind)}</div>
    <div id="pw" class="mv"><video id="person" class="vid" src="assets/person.webm" data-start="0" data-duration="{dur}" data-track-index="1" muted playsinline></video></div>
  </div>
  <div id="front" class="layer">{"".join(front)}</div>
</div>
<script>
const CUES = {json.dumps(cues)};
function fit() {{
  document.querySelectorAll(".marq").forEach(el => {{
    const reps = el.querySelectorAll(".rep");
    let fs = 300; reps.forEach(r => r.style.fontSize = fs + "px");
    const w = reps[0].getBoundingClientRect().width;          // one word plus its gap
    if (w > 0.95 * {W}) {{ fs = Math.floor(fs * 0.95 * {W} / w); reps.forEach(r => r.style.fontSize = fs + "px"); }}
    const w2 = reps[0].getBoundingClientRect().width;
    el.dataset.period = w2;
    el.querySelector(".track").style.left = Math.max(0, ({W} - w2 * 0.76) / 2) + "px";   // first copy centred, the next peeks in
  }});
}}
function shake(tl, t) {{
  [16, -12, 9, -6, 3, 0].forEach((a, i) => tl.set("#cam", {{ x: a, y: -a * 0.6 }}, t + i * 0.034));
}}
function build() {{
  fit();
  const tl = gsap.timeline({{ paused: true }});
  for (const c of CUES) {{
    const el = document.getElementById(c.id);
    if (c.k === "shift") {{
      tl.set(["#vw", "#pw"], {{ y: c.y }}, c.t);
    }} else if (c.k === "marquee") {{
      const p = parseFloat(el.dataset.period), span = c.t1 - c.t;
      tl.fromTo(el, {{ opacity: 0, scale: 1.7, filter: "blur(14px)" }}, {{ opacity: 1, scale: 1, filter: "blur(0px)", duration: 0.11, ease: "power4.in" }}, c.t);
      shake(tl, c.t + 0.1);
      tl.fromTo(el.querySelector(".track"), {{ x: 0 }}, {{ x: -Math.min(p, 190 * span), duration: span, ease: "none" }}, c.t + 0.11);
      if (!c.last) tl.to(el, {{ opacity: 0, filter: "blur(16px)", duration: 0.08, ease: "power1.in" }}, c.t1 - 0.08);
    }} else if (c.k === "plate") {{
      tl.set(el, {{ opacity: 1 }}, c.t);
      tl.set(el, {{ opacity: 0 }}, c.t1);
    }} else if (c.k === "word") {{
      tl.set(el, {{ display: "inline-block" }}, c.t);
      tl.fromTo(el, {{ opacity: 0, y: 10, scale: 0.9 }}, {{ opacity: 1, y: 0, scale: 1, duration: 0.08, ease: "back.out(2)" }}, c.t);
    }} else if (c.k === "acc") {{
      tl.set(el, {{ display: "inline-block", opacity: 1 }}, c.t);
      tl.fromTo(el, {{ clipPath: "inset(0 100% 0 0 round 10px)" }}, {{ clipPath: "inset(0 0% 0 0 round 10px)", duration: 0.12, ease: "power2.out" }}, c.t);
    }} else if (c.k === "chip") {{
      tl.fromTo(el, {{ opacity: 0, y: -14 }}, {{ opacity: 1, y: 0, duration: 0.12, ease: "power2.out" }}, c.t);
      tl.to(el, {{ opacity: 0, duration: 0.06 }}, c.t1 - 0.06);
    }}
  }}
  tl.to({{}}, {{ duration: 0.01 }}, {dur} - 0.01);
  window.__timelines["main"] = tl;
}}
document.fonts.load('800 100px Archivo').then(() => document.fonts.load('600 76px Inter')).then(() => document.fonts.load('italic 86px ISerif'))
  .then(() => document.fonts.ready).then(build);
</script>
</body></html>
"""
    (wd / "index.html").write_text(page)
    print("wrote index.html", len(cues), "cues", dur, "s")


if __name__ == "__main__":
    main()

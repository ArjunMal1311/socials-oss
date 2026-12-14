"""Write index.html (HyperFrames) for the podcast-graph edit from assets/timing.json.

    python3 build.py <workdir>

talk beats: you full frame with a cinematic dark fade at the bottom, a date tag top right, a name lower third with an orange
bar, and two-tier captions (small caps for the run-up, the key words big in serif italic caps).
chart beats: a clean off-white scene - your words build the title one by one with the key words in an orange box, a line chart
draws, a big number counts in the corner with a small label, and a row of tabs with one active.
"""
import html
import json
import re
import sys
from pathlib import Path

W, H = 1080, 1920
OR = "#F26A21"


def tidy(w):
    return re.sub(r"[^\w?'!$%.,-]", "", w).rstrip(".,")


def main():
    wd = Path(sys.argv[1])
    t = json.loads((wd / "assets" / "timing.json").read_text())
    words, beats, dur = t["words"], t["beats"], t["duration"]
    L, cues = {"scene": [], "cap": []}, []
    for bi, b in enumerate(beats):
        s0, s1 = b["span"]
        mode = b.get("mode", "talk")
        cues.append({"k": "beat", "m": mode, "t": b["t0"], "t1": b["t1"]})
        if mode == "chart":
            hl = set(range(b["hl"][0], b["hl"][1] + 1)) if b.get("hl") else set()
            ttl = ""
            for i in range(s0, s1 + 1):
                cls = "tw hlw" if i in hl else "tw"
                ttl += f'<span id="t{i}" class="{cls}">{"<i></i>" if i in hl else ""}<b>{html.escape(tidy(words[i]["w"]))}</b></span> '
                cues.append({"k": "tw", "id": f"t{i}", "t": words[i]["s"], "hl": i in hl})
            vals = b.get("line", [5, 4, 6, 3, 5, 2])
            lo, hi = min(vals), max(vals)
            pts = " ".join(f"{60 + k * (760 / (len(vals) - 1)):.0f},{300 - (v - lo) / max(1e-6, hi - lo) * 240:.0f}" for k, v in enumerate(vals))
            last = pts.split()[-1].split(",")
            tabs = "".join(f'<span class="{"on" if k == b.get("active", 0) else ""}">{html.escape(x)}</span>' for k, x in enumerate(b.get("tabs", [])))
            L["scene"].append(
                f'<div class="scene" id="sc{bi}"><div class="ttl">{ttl}</div>'
                f'<div class="ch"><div class="cht">{html.escape(b.get("chart_title", ""))}</div><div class="chs">{html.escape(b.get("chart_sub", ""))}</div>'
                f'<svg viewBox="0 0 880 340"><line x1="40" y1="300" x2="860" y2="300" class="ax"/><polyline id="pl{bi}" pathLength="1" points="{pts}"/>'
                f'<circle id="pd{bi}" cx="{last[0]}" cy="{last[1]}" r="9"/></svg></div>'
                f'<div class="num"><b id="nm{bi}">{html.escape(b.get("num", ""))}</b><small>{html.escape(b.get("num_label", ""))}</small></div>'
                f'<div class="tabs">{tabs}</div></div>')
            cues.append({"k": "chart", "id": f"sc{bi}", "pl": f"pl{bi}", "pd": f"pd{bi}", "nm": f"nm{bi}", "num": b.get("num", ""),
                         "from": b.get("num_from"), "t": b["t0"], "t1": b["t1"], "nt": words[b["num_at"]]["s"] if "num_at" in b else b["t0"] + 0.6})
        else:
            big = set(b.get("big", []))
            lines, cur = [], []
            for i in range(s0, s1 + 1):
                cur.append(i)
                if len(cur) == 4 or i in big and (i + 1 not in big) or re.search(r"[.,!?]$", words[i]["w"]):
                    lines.append(cur)
                    cur = []
            if cur:
                lines.append(cur)
            for li, ln in enumerate(lines):
                sm = " ".join(f'<span id="c{i}" class="cs">{html.escape(tidy(words[i]["w"]).upper())}</span>' for i in ln if i not in big)
                bg = " ".join(f'<span id="c{i}" class="cb">{html.escape(tidy(words[i]["w"]).upper())}</span>' for i in ln if i in big)
                cid = f"cp{bi}_{li}"
                L["cap"].append(f'<div class="cap" id="{cid}"><div class="sm">{sm}</div><div class="bg">{bg}</div></div>')
                t1 = words[lines[li + 1][0]]["s"] if li + 1 < len(lines) else b["t1"]
                cues.append({"k": "cap", "id": cid, "t": words[ln[0]]["s"] - 0.02, "t1": min(t1, b["t1"])})
                cues += [{"k": "cw", "id": f"c{i}", "t": words[i]["s"], "big": i in big} for i in ln]
    page = f"""<!doctype html>
<html lang="en"><head><meta charset="UTF-8" />
<meta name="viewport" content="width={W}, height={H}" />
<title>podcast graph edit</title>
<script src="https://cdn.jsdelivr.net/npm/gsap@3.14.2/dist/gsap.min.js"></script>
<style>
@font-face {{ font-family: "Inter"; src: url("fonts/Inter.ttf") format("truetype"); font-weight: 100 900; }}
@font-face {{ font-family: "ISerif"; src: url("fonts/InstrumentSerif-Italic.ttf") format("truetype"); font-style: italic; }}
body {{ margin: 0; background: #000; }}
#root {{ position: relative; width: 100%; height: 100%; overflow: hidden; background: #000; font-family: Inter, sans-serif; color: #fff; }}
#face {{ position: absolute; inset: 0; width: 100%; height: 100%; object-fit: cover; }}
#fade {{ position: absolute; left: 0; right: 0; bottom: 0; height: 52%; background: linear-gradient(to bottom, rgba(0,0,0,0), rgba(0,0,0,.55) 45%, rgba(0,0,0,.92)); }}
#tag {{ position: absolute; right: 70px; top: 120px; font-family: ISerif; font-style: italic; font-size: 40px; color: rgba(255,255,255,.85); }}
#lt {{ position: absolute; left: 70px; top: 1650px; border-left: 6px solid {OR}; padding-left: 20px; }}
#lt b {{ display: block; font-size: 48px; font-weight: 600; letter-spacing: -.01em; }}
#lt small {{ display: block; font-size: 26px; color: rgba(255,255,255,.75); margin-top: 6px; }}
.cap {{ position: absolute; left: 50px; right: 50px; top: 1390px; text-align: center; opacity: 0; }}
.sm {{ font-size: 36px; font-weight: 600; letter-spacing: .03em; min-height: 44px; }}
.bg {{ font-family: ISerif; font-style: italic; font-size: 118px; line-height: .95; letter-spacing: -.01em; text-shadow: 0 6px 30px rgba(0,0,0,.6); }}
.cs, .cb {{ display: none; }}
.scene {{ position: absolute; inset: 0; background: #F3F2EF; color: #1A1A1A; opacity: 0; }}
.ttl {{ position: absolute; left: 70px; right: 70px; top: 260px; text-align: center; font-size: 70px; font-weight: 500; letter-spacing: -.02em; line-height: 1.2; }}
.tw {{ display: inline-block; opacity: 0; position: relative; }}
.tw b {{ position: relative; font-weight: 500; }}
.hlw b {{ color: #fff; padding: 0 .12em; }}
.hlw i {{ position: absolute; inset: 4px -2px 0 -2px; background: {OR}; transform: scaleX(0); transform-origin: left center; }}
.ch {{ position: absolute; left: 100px; right: 100px; top: 640px; }}
.cht {{ font-size: 34px; font-weight: 700; }}
.chs {{ font-size: 24px; color: #777; margin-top: 4px; }}
.ch svg {{ width: 880px; height: 340px; margin-top: 30px; overflow: visible; }}
.ch .ax {{ stroke: #BBB; stroke-width: 2; }}
.ch polyline {{ fill: none; stroke: #1A1A1A; stroke-width: 5; stroke-linejoin: round; stroke-dasharray: 1; stroke-dashoffset: 1; }}
.ch circle {{ fill: {OR}; opacity: 0; }}
.num {{ position: absolute; right: 110px; top: 1180px; text-align: right; }}
.num b {{ display: block; font-size: 150px; font-weight: 700; letter-spacing: -.04em; line-height: 1; }}
.num small {{ display: block; font-size: 26px; color: #666; margin-top: 10px; }}
.tabs {{ position: absolute; left: 0; right: 0; top: 1500px; text-align: center; font-size: 32px; }}
.tabs span {{ display: inline-block; padding: 8px 30px; margin: 0 10px; border-radius: 30px; color: #333; }}
.tabs span.on {{ background: #1A1A1A; color: #fff; }}
</style></head>
<body>
<div id="root" data-composition-id="main" data-start="0" data-width="{W}" data-height="{H}" data-duration="{dur}">
  <video id="face" src="assets/face.mp4" data-start="0" data-duration="{dur}" data-track-index="0" muted playsinline></video>
  <div id="fade"></div>
  <div id="tag">{html.escape(t.get("tag", ""))}</div>
  <div id="lt"><b>{html.escape(t.get("name", ""))}</b><small>{html.escape(t.get("title", ""))}</small></div>
  {"".join(L["cap"])}
  {"".join(L["scene"])}
</div>
<script>
const CUES = {json.dumps(cues)};
function fmt(v, like) {{
  const dec = like.includes(".") ? like.split(".")[1].replace(/[^0-9]/g, "").length : 0;
  const pre = like.match(/^[^0-9-]*/)[0], suf = like.match(/[^0-9.,]*$/)[0];
  return pre + Number(v.toFixed(dec)).toLocaleString("en-US", {{ minimumFractionDigits: dec }}) + suf;
}}
function build() {{
  const tl = gsap.timeline({{ paused: true }});
  let prev = null;
  for (const c of CUES) {{
    const el = c.id ? document.getElementById(c.id) : null;
    if (c.k === "beat") {{
      if (prev !== null && prev !== c.m)
        tl.fromTo("#root", {{ filter: "blur(16px)" }}, {{ filter: "blur(0px)", duration: 0.25, ease: "power2.out", immediateRender: false }}, c.t);
      prev = c.m;
    }} else if (c.k === "cap") {{
      tl.set(el, {{ opacity: 1 }}, c.t); tl.set(el, {{ opacity: 0 }}, c.t1);
    }} else if (c.k === "cw") {{
      tl.set(el, {{ display: "inline" }}, c.t);
      if (c.big) tl.fromTo(el, {{ opacity: 0, filter: "blur(8px)" }}, {{ opacity: 1, filter: "blur(0px)", duration: 0.2, immediateRender: false }}, c.t);
    }} else if (c.k === "chart") {{
      tl.set(el, {{ opacity: 1 }}, c.t);
      tl.to("#" + c.pl, {{ strokeDashoffset: 0, duration: Math.min(1.4, c.t1 - c.t - 0.2), ease: "power1.inOut" }}, c.t + 0.2);
      tl.to("#" + c.pd, {{ opacity: 1, duration: 0.15 }}, c.t + Math.min(1.6, c.t1 - c.t - 0.05));
      const nm = document.getElementById(c.nm);
      if (c.from !== null && c.from !== undefined) {{
        const o = {{ v: c.from }}; const target = parseFloat(c.num.replace(/[^0-9.-]/g, ""));
        nm.textContent = fmt(c.from, c.num);
        tl.fromTo(o, {{ v: c.from }}, {{ v: target, duration: 0.7, ease: "power2.out", immediateRender: false, onUpdate: () => {{ nm.textContent = fmt(o.v, c.num); }} }}, c.nt);
      }}
      tl.fromTo(nm.parentNode, {{ opacity: 0, y: 30 }}, {{ opacity: 1, y: 0, duration: 0.25, immediateRender: false }}, c.from !== null && c.from !== undefined ? c.t + 0.3 : c.nt);
      tl.set(el, {{ opacity: 0 }}, c.t1);
    }} else if (c.k === "tw") {{
      tl.fromTo(el, {{ opacity: 0, y: 12 }}, {{ opacity: 1, y: 0, duration: 0.15, immediateRender: false }}, c.t);
      if (c.hl) tl.to(el.querySelector("i"), {{ scaleX: 1, duration: 0.22, ease: "power2.out" }}, c.t);
    }}
  }}
  tl.to({{}}, {{ duration: 0.01 }}, {dur} - 0.01);
  window.__timelines["main"] = tl;
}}
document.fonts.load('600 36px Inter').then(() => document.fonts.load('italic 100px ISerif')).then(() => document.fonts.ready).then(build);
</script>
</body></html>
"""
    (wd / "index.html").write_text(page)
    print("wrote index.html", len(cues), "cues", dur, "s")


if __name__ == "__main__":
    main()

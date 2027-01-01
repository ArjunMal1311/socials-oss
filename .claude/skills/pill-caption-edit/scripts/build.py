"""Write index.html (HyperFrames) for the pill-caption edit from assets/timing.json.

    python3 build.py <workdir>

Your face full frame in a warm terracotta grade, a terracotta fade up from the bottom, a name lower third with a tick badge.
Every beat is one caption block, left aligned: the first line in small caps, the next lines in big condensed caps; the key
phrase ("pill": [first, last]) sits in a rounded terracotta pill. "alert": true puts a small "!" badge before the block.
Words appear as they are said; the block clears at the end of the beat.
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
    words, beats, dur = t["words"], t["beats"], t["duration"]
    C = t.get("color", "#C45A3C")
    blocks, cues = [], []
    for bi, b in enumerate(beats):
        s0, s1 = b["span"]
        pill = set(range(b["pill"][0], b["pill"][1] + 1)) if b.get("pill") else set()
        lines, cur = [], []
        for i in range(s0, s1 + 1):
            cur.append(i)
            if (len(cur) >= (3 if lines else 4) and (i + 1 not in pill or i not in pill)) or i == s1:
                lines.append(cur)
                cur = []
        out = ""
        for li, ln in enumerate(lines):
            cls = "ls" if li == 0 else "lb"
            parts, inpill = [], []
            for i in ln + [None]:
                if i is not None and i in pill:
                    inpill.append(i)
                    continue
                if inpill:
                    parts.append('<span class="pill" id="pp%d">' % inpill[0] + " ".join(f'<span id="w{j}" class="w">{html.escape(tidy(words[j]["w"]))}</span>' for j in inpill) + "</span>")
                    cues.append({"k": "pill", "id": f"pp{inpill[0]}", "t": words[inpill[0]]["s"]})
                    inpill = []
                if i is not None:
                    parts.append(f'<span id="w{i}" class="w">{html.escape(tidy(words[i]["w"]))}</span>')
            out += f'<div class="{cls}">{" ".join(parts)}</div>'
        bang = '<b class="bang">!</b>' if b.get("alert") else ""
        blocks.append(f'<div class="blk" id="bk{bi}">{bang}{out}</div>')
        cues.append({"k": "blk", "id": f"bk{bi}", "t": b["t0"], "t1": b["t1"]})
        cues += [{"k": "w", "id": f"w{i}", "t": words[i]["s"]} for i in range(s0, s1 + 1)]
    page = f"""<!doctype html>
<html lang="en"><head><meta charset="UTF-8" />
<meta name="viewport" content="width={W}, height={H}" />
<title>pill caption edit</title>
<script src="https://cdn.jsdelivr.net/npm/gsap@3.14.2/dist/gsap.min.js"></script>
<style>
@font-face {{ font-family: "Inter"; src: url("fonts/Inter.ttf") format("truetype"); font-weight: 100 900; }}
@font-face {{ font-family: "Anton"; src: url("fonts/Anton.ttf") format("truetype"); }}
body {{ margin: 0; background: #000; }}
#root {{ position: relative; width: 100%; height: 100%; overflow: hidden; background: #000; font-family: Inter, sans-serif; color: #fff; }}
#face {{ position: absolute; inset: 0; width: 100%; height: 100%; object-fit: cover; }}
#fade {{ position: absolute; left: 0; right: 0; bottom: 0; height: 50%;
  background: linear-gradient(to bottom, rgba(180,86,58,0), rgba(180,86,58,.55) 45%, rgba(150,66,42,.92)); }}
#lt {{ position: absolute; left: 70px; top: 1720px; padding: 10px 18px; border-radius: 10px; background: rgba(0,0,0,.35); }}
#lt b {{ font-size: 34px; font-weight: 700; }}
#lt b i {{ display: inline-block; width: 26px; height: 26px; border-radius: 50%; background: #3B9BF6; margin-left: 10px; vertical-align: -3px;
  background-image: linear-gradient(45deg, transparent 45%, #fff 45%, #fff 55%, transparent 55%); }}
#lt small {{ display: block; font-size: 22px; opacity: .8; margin-top: 2px; }}
.blk {{ position: absolute; left: 70px; right: 60px; top: 1330px; opacity: 0; }}
.bang {{ position: absolute; left: 0; top: -70px; width: 50px; height: 50px; border-radius: 50%; background: {C}; display: grid; place-items: center;
  font-size: 34px; font-weight: 900; }}
.ls {{ font-size: 44px; font-weight: 500; letter-spacing: .01em; margin-bottom: 6px; text-shadow: 0 2px 14px rgba(0,0,0,.35); }}
.lb {{ font-family: Anton; font-size: 92px; line-height: .98; letter-spacing: .005em; text-shadow: 0 4px 22px rgba(0,0,0,.3); }}
.w {{ display: none; }}
.pill {{ display: inline-block; vertical-align: middle; background: {C}; border-radius: 16px; padding: 4px 18px 6px; font-family: Inter; font-weight: 700;
  font-size: 44px; letter-spacing: .02em; line-height: 1.2; transform-origin: left center; box-shadow: 0 6px 20px rgba(80,20,0,.3); }}
.lb .pill {{ font-family: Anton; font-weight: 400; font-size: 88px; padding: 0 20px 4px; }}
</style></head>
<body>
<div id="root" data-composition-id="main" data-start="0" data-width="{W}" data-height="{H}" data-duration="{dur}">
  <video id="face" src="assets/face.mp4" data-start="0" data-duration="{dur}" data-track-index="0" muted playsinline></video>
  <div id="fade"></div>
  <div id="lt"><b>{html.escape(t.get("name", ""))}<i></i></b><small>{html.escape(t.get("title", ""))}</small></div>
  {"".join(blocks)}
</div>
<script>
const CUES = {json.dumps(cues)};
function build() {{
  const tl = gsap.timeline({{ paused: true }});
  for (const c of CUES) {{
    const el = document.getElementById(c.id);
    if (c.k === "blk") {{ tl.set(el, {{ opacity: 1 }}, c.t); tl.set(el, {{ opacity: 0 }}, c.t1); }}
    else if (c.k === "w") {{
      tl.set(el, {{ display: "inline" }}, c.t);
      tl.fromTo(el, {{ opacity: 0 }}, {{ opacity: 1, duration: 0.08, immediateRender: false }}, c.t);
    }} else if (c.k === "pill") {{
      tl.fromTo(el, {{ scaleX: 0.2, opacity: 0 }}, {{ scaleX: 1, opacity: 1, duration: 0.18, ease: "back.out(2)", immediateRender: false }}, c.t);
    }}
  }}
  tl.to({{}}, {{ duration: 0.01 }}, {dur} - 0.01);
  window.__timelines["main"] = tl;
}}
document.fonts.load('400 100px Anton').then(() => document.fonts.load('700 44px Inter')).then(() => document.fonts.ready).then(build);
</script>
</body></html>
"""
    (wd / "index.html").write_text(page)
    print("wrote index.html", len(cues), "cues", dur, "s")


if __name__ == "__main__":
    main()

"""Write index.html (HyperFrames) for the split-tool / numbered-list edit from assets/timing.json.

    python3 build.py <workdir>

Layout on a light background ("bg": "grid" or "sky"): a two-line header at the top (plain line + a blue box line), a browser
card under it showing the tool's page, a one-line caption under the card, and your face in a rounded frame at the bottom.
Beat modes:
  split   that layout; "page": {"title", "body", "dark": bool, "hl": [word, "phrase in body"]} changes the card on this beat
  number  the header becomes "<label> Number" + a blue box with the number word ("One"); the card shows "page"
  stat    a dark full-screen moment: the card shows a huge gradient number ("stat") and a label that gets highlighted
  full    your face full screen with a big serif italic caption (good for the opening line)
Captions everywhere: 1-3 words at a time; words in "keys" go blue serif italic.
"""
import html
import json
import re
import sys
from pathlib import Path

W, H = 1080, 1920
BLUE = "#2F6BFF"


def tidy(w):
    return re.sub(r"[^\w?'!$%.,-]", "", w).rstrip(".,")


def main():
    wd = Path(sys.argv[1])
    t = json.loads((wd / "assets" / "timing.json").read_text())
    words, beats, dur = t["words"], t["beats"], t["duration"]
    keys = set(t.get("keys", []))
    hdr = t.get("header", ["", ""])
    divs, cues = [], []
    # captions: chunks of up to 3 words inside each beat
    for bi, b in enumerate(beats):
        s0, s1 = b["span"]
        mode = b.get("mode", "split")
        cues.append({"k": "beat", "m": mode, "i": bi, "t": b["t0"], "t1": b["t1"]})
        if b.get("page") or mode == "stat":
            p = b.get("page", {})
            body = html.escape(p.get("body", ""))
            hl = p.get("hl")
            if hl:
                body = body.replace(html.escape(hl[1]), f'<mark id="mk{bi}">{html.escape(hl[1])}</mark>', 1)
                cues.append({"k": "mark", "id": f"mk{bi}", "t": words[hl[0]]["s"]})
            if mode == "stat":
                inner = f'<div class="stat"><b id="st{bi}">{html.escape(b.get("stat", ""))}</b><div class="pbody">{body}</div></div>'
            else:
                inner = f'<div class="ptitle">{html.escape(p.get("title", ""))}</div><div class="pbody">{body}</div>'
            divs.append(f'<div class="page {"dark" if p.get("dark") or mode == "stat" else ""}" id="pg{bi}">{inner}</div>')
            cues.append({"k": "page", "id": f"pg{bi}", "t": b["t0"], "t1": b["t1"]})
        if mode == "number":
            divs.append(f'<div class="numhead" id="nh{bi}"><div>{html.escape(b.get("label", "Number"))}</div><span>{html.escape(b.get("number", ""))}</span></div>')
            cues.append({"k": "nh", "id": f"nh{bi}", "t": b["t0"], "t1": b["t1"]})
        cur, chunks = [], []
        for i in range(s0, s1 + 1):
            cur.append(i)
            if len(cur) == 3 or re.search(r"[.,!?]$", words[i]["w"]) or i == s1 or words[i]["e"] - words[cur[0]]["s"] > 0.8:
                chunks.append(cur)
                cur = []
        for ci, c in enumerate(chunks):
            cid = f"cp{bi}_{ci}"
            sp = " ".join(f'<span class="{"ck" if i in keys else "cw"}">{html.escape(tidy(words[i]["w"]))}</span>' for i in c)
            divs.append(f'<div class="cap {"capf" if mode == "full" else ("capd" if mode == "stat" else "")}" id="{cid}">{sp}</div>')
            t1 = words[chunks[ci + 1][0]]["s"] if ci + 1 < len(chunks) else b["t1"]
            cues.append({"k": "cap", "id": cid, "t": words[c[0]]["s"] - 0.02, "t1": t1})
    bg = ("background-color: #EDEDEB; background-image: linear-gradient(rgba(0,0,0,.06) 2px, transparent 2px), linear-gradient(90deg, rgba(0,0,0,.06) 2px, transparent 2px); background-size: 90px 90px;"
          if t.get("bg", "grid") == "grid" else
          "background: radial-gradient(ellipse at 30% 10%, #FFFFFF 0%, #E6EEF6 45%, #D3E0EC 100%);")
    page = f"""<!doctype html>
<html lang="en"><head><meta charset="UTF-8" />
<meta name="viewport" content="width={W}, height={H}" />
<title>numbered list edit</title>
<script src="https://cdn.jsdelivr.net/npm/gsap@3.14.2/dist/gsap.min.js"></script>
<style>
@font-face {{ font-family: "Inter"; src: url("fonts/Inter.ttf") format("truetype"); font-weight: 100 900; }}
@font-face {{ font-family: "ISerif"; src: url("fonts/InstrumentSerif-Italic.ttf") format("truetype"); font-style: italic; }}
body {{ margin: 0; background: #EDEDEB; }}
#root {{ position: relative; width: 100%; height: 100%; overflow: hidden; font-family: Inter, sans-serif; color: #111; {bg} }}
#dark {{ position: absolute; inset: 0; opacity: 0; background: radial-gradient(ellipse at 50% 40%, #1B2235 0%, #07080C 70%); }}
#hdr {{ position: absolute; left: 0; right: 0; top: 70px; text-align: center; }}
#hdr div {{ font-size: 64px; font-weight: 700; letter-spacing: -.03em; }}
#hdr span, .numhead span {{ display: inline-block; margin-top: 8px; padding: 0 22px 4px; background: {BLUE}; color: #fff; font-family: ISerif; font-style: italic;
  font-size: 82px; line-height: 1.1; box-shadow: 0 0 0 4px rgba(47,107,255,.25); }}
.numhead {{ position: absolute; left: 0; right: 0; top: 70px; text-align: center; opacity: 0; background: inherit; }}
.numhead div {{ font-size: 64px; font-weight: 700; letter-spacing: -.03em; }}
#card {{ position: absolute; left: 80px; right: 80px; top: 300px; height: 560px; border-radius: 22px; background: #fff; overflow: hidden;
  box-shadow: 0 0 0 3px rgba(47,107,255,.55), 0 30px 60px rgba(0,0,0,.18); }}
#bar {{ height: 52px; background: #F3F3F5; border-bottom: 1px solid #DDD; display: flex; align-items: center; padding: 0 20px; gap: 10px; }}
#bar i {{ width: 16px; height: 16px; border-radius: 50%; background: #FF5F57; }} #bar i:nth-child(2) {{ background: #FEBC2E; }} #bar i:nth-child(3) {{ background: #28C840; }}
#bar u {{ flex: 1; margin: 0 60px; height: 30px; border-radius: 8px; background: #E4E4E8; text-decoration: none; font-size: 20px; color: #666; text-align: center; line-height: 30px; }}
.page {{ position: absolute; left: 0; right: 0; top: 52px; bottom: 0; padding: 50px 56px; background: #fff; opacity: 0; }}
.page.dark {{ background: #0D0F14; color: #F2F2F2; }}
.ptitle {{ font-size: 66px; font-weight: 800; letter-spacing: -.04em; line-height: 1.02; }}
.pbody {{ margin-top: 26px; font-size: 46px; line-height: 1.35; color: #555; }}
.dark .pbody {{ color: #B9BCC6; }}
mark {{ background: linear-gradient(90deg, rgba(47,107,255,.85), rgba(47,107,255,.85)) no-repeat; background-size: 0% 100%; color: inherit; padding: 0 4px; }}
.stat b {{ display: block; font-size: 230px; font-weight: 800; letter-spacing: -.05em; line-height: 1; margin-top: 30px;
  background: linear-gradient(180deg, #FFFFFF, #7FA6FF); -webkit-background-clip: text; background-clip: text; color: transparent; }}
#facew {{ position: absolute; left: 110px; right: 110px; top: 1010px; height: 860px; border-radius: 30px; overflow: hidden;
  box-shadow: 0 0 0 5px {BLUE}, 0 30px 60px rgba(0,0,0,.25); }}
#face {{ position: absolute; inset: 0; width: 100%; height: 100%; object-fit: cover; object-position: 50% 58%; }}
.cap {{ position: absolute; left: 40px; right: 40px; top: 885px; text-align: center; display: none; font-size: 66px; font-weight: 700; letter-spacing: -.03em; }}
.capd {{ color: #fff; }}
.capf {{ top: 1450px; color: #fff; font-size: 74px; text-shadow: 0 4px 24px rgba(0,0,0,.6); }}
.ck {{ font-family: ISerif; font-style: italic; font-weight: 400; color: {BLUE}; font-size: 1.15em; }}
.capf .ck, .capd .ck {{ color: #8FB0FF; }}
</style></head>
<body>
<div id="root" data-composition-id="main" data-start="0" data-width="{W}" data-height="{H}" data-duration="{dur}">
  <div id="dark"></div>
  <div id="hdr"><div>{html.escape(hdr[0])}</div><span>{html.escape(hdr[1])}</span></div>
  <div id="card"><div id="bar"><i></i><i></i><i></i><u>{html.escape(t.get("url", ""))}</u></div>{"".join(d for d in divs if 'class="page' in d)}</div>
  <div id="facew"><video id="face" src="assets/face.mp4" data-start="0" data-duration="{dur}" data-track-index="0" muted playsinline></video></div>
  {"".join(d for d in divs if 'class="page' not in d)}
</div>
<script>
const CUES = {json.dumps(cues)};
function build() {{
  const tl = gsap.timeline({{ paused: true }});
  let prev = null;
  for (const c of CUES) {{
    const el = c.id ? document.getElementById(c.id) : null;
    if (c.k === "beat") {{
      const full = c.m === "full", stat = c.m === "stat";
      tl.set("#facew", {{ left: full ? 0 : 110, right: full ? 0 : 110, top: full ? 0 : 1010, height: full ? 1920 : 860, borderRadius: full ? 0 : 30,
                          opacity: stat ? 0 : 1, boxShadow: full ? "none" : "0 0 0 5px {BLUE}, 0 30px 60px rgba(0,0,0,.25)" }}, c.t);
      tl.set("#card", {{ opacity: full ? 0 : 1, top: stat ? 520 : 300, height: stat ? 700 : 560 }}, c.t);
      tl.set("#dark", {{ opacity: stat ? 1 : 0 }}, c.t);
      tl.set("#hdr", {{ opacity: (full || stat || c.m === "number") ? 0 : 1 }}, c.t);
      if (prev !== null && prev !== c.m) tl.fromTo("#root", {{ filter: "blur(14px)" }}, {{ filter: "blur(0px)", duration: 0.22, ease: "power2.out", immediateRender: false }}, c.t);
      if (c.i === 0 || prev !== c.m) tl.fromTo("#card", {{ scale: .94 }}, {{ scale: 1, duration: 0.3, ease: "power3.out", immediateRender: false }}, c.t);
      prev = c.m;
    }} else if (c.k === "page") {{
      tl.fromTo(el, {{ opacity: 0, y: 30 }}, {{ opacity: 1, y: 0, duration: 0.22, ease: "power2.out", immediateRender: false }}, c.t);
      tl.set(el, {{ opacity: 0 }}, c.t1);
    }} else if (c.k === "mark") {{ tl.to(el, {{ backgroundSize: "100% 100%", color: "#fff", duration: 0.35, ease: "power2.out" }}, c.t); }}
    else if (c.k === "nh") {{
      tl.set(el, {{ opacity: 1 }}, c.t);
      tl.fromTo(el.querySelector("span"), {{ scale: .4, opacity: 0 }}, {{ scale: 1, opacity: 1, duration: 0.25, ease: "back.out(2)", immediateRender: false }}, c.t + 0.1);
      tl.set(el, {{ opacity: 0 }}, c.t1);
    }} else if (c.k === "cap") {{ tl.set(el, {{ display: "block" }}, c.t); tl.set(el, {{ display: "none" }}, c.t1); }}
  }}
  tl.to({{}}, {{ duration: 0.01 }}, {dur} - 0.01);
  window.__timelines["main"] = tl;
}}
document.fonts.load('700 64px Inter').then(() => document.fonts.load('italic 80px ISerif')).then(() => document.fonts.ready).then(build);
</script>
</body></html>
"""
    (wd / "index.html").write_text(page)
    print("wrote index.html", len(cues), "cues", dur, "s")


if __name__ == "__main__":
    main()

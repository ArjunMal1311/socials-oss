"""Write index.html (HyperFrames) for the glass-ribbon edit from assets/timing.json.

    python3 build.py <workdir>

Beat modes:
  speaker  you in your room (darkened, washed violet); a glass ribbon wraps behind you; an optional cream card behind your head
           ("card": {"title", "rows"}) whose rows tick as the beat goes on; a cream pill under your chin ("pill")
  cards    no you: a violet scene with glowing orbs, a light line drawing down, cream cards stacking along it ("cards"),
           and a search bar typing your next words letter by letter ("search")
  button   no you: a cream button with the key words; a cursor clicks it on the key word, rings ripple out
Captions on every beat: up to two small words, then the key word ("big") in large serif italic.
"""
import html
import json
import re
import sys
from pathlib import Path

W, H = 1080, 1920
ICON = ('<svg viewBox="0 0 24 24"><circle cx="9" cy="8" r="3.2"/><path d="M3 19c0-3.3 2.7-5.5 6-5.5s6 2.2 6 5.5"/>'
        '<circle cx="17" cy="9" r="2.4"/><path d="M15.5 13.8c2.9.1 5 2 5 4.7"/></svg>')
CURSOR = '<svg viewBox="0 0 24 24"><path d="M4 2 L4 19 L8.6 14.6 L11.6 21.4 L14.4 20.2 L11.4 13.5 L17.6 13.5 Z"/></svg>'


def tidy(w):
    return re.sub(r"[^\w?'!$%.,-]", "", w).rstrip(".,")


def main():
    wd = Path(sys.argv[1])
    t = json.loads((wd / "assets" / "timing.json").read_text())
    words, groups, dur = t["words"], t["groups"], t["duration"]
    AC = t.get("color", "#8E72FF")
    CAP_Y = t.get("caption_y", 0.71)
    HEAD_MIN = 0.25
    L = {"card": [], "front": [], "scene": [], "cap": []}
    cues = []
    rib_y = None
    for gi, g in enumerate(groups):
        mode = g.get("mode", "speaker")
        t0, t1 = round(g["t0"], 3), round(g["t1"], 3)
        s0, s1 = g["span"]
        big = g.get("big") or [s1]
        ht = g.get("head_top", t.get("head_top", 0.25))
        shift = max(0.0, HEAD_MIN - ht) if mode == "speaker" else 0.0
        if mode == "speaker" and rib_y is None:
            rib_y = (max(ht, HEAD_MIN) + 0.05) * H
        cues.append({"k": "mode", "m": mode, "t": t0, "t1": t1, "y": round(shift * H)})
        span = (t1 - t0)
        if mode == "speaker":
            if g.get("card"):
                c = g["card"]
                rows = "".join(f'<div class="row" id="r{gi}_{k}"><b></b><span>{html.escape(r)}</span></div>' for k, r in enumerate(c.get("rows", [])[:3]))
                ttl = "<br>".join(html.escape(x) for x in c.get("title", "").split("|"))
                top = max(0.05, max(ht, HEAD_MIN) - 0.17) * H
                L["card"].append(f'<div class="card" id="cd{gi}" style="top:{top:.0f}px"><div class="ttl">{ttl}</div>{rows}</div>'
                                 f'<div class="tile" id="tl{gi}" style="top:{top + 20:.0f}px">{ICON}</div>')
                cues.append({"k": "card", "id": f"cd{gi}", "tile": f"tl{gi}", "t": t0, "t1": t1})
                n = len(c.get("rows", [])[:3])
                for k in range(n):
                    cues.append({"k": "row", "id": f"r{gi}_{k}", "t": round(t0 + 0.35 + k * max(0.3, (span - 0.6) / max(1, n)), 3)})
            if g.get("pill"):
                L["front"].append(f'<div class="pill" id="pl{gi}" style="top:{(CAP_Y + 0.065) * H:.0f}px">{html.escape(g["pill"])}</div>')
                cues.append({"k": "pill", "id": f"pl{gi}", "t": round(t0 + 0.05, 3), "t1": t1})
        elif mode == "cards":
            items = g.get("cards") or [" ".join(tidy(words[i]["w"]) for i in big)]
            pos = [(250, 1080, -4), (420, 840, 3), (300, 610, -2)]
            cs = "".join(f'<div class="qc" id="q{gi}_{k}" style="left:{pos[k][0]}px;top:{pos[k][1]}px;--r:{pos[k][2]}deg">'
                         f'<div class="qt">{html.escape(x)}</div><div class="qd">&middot;&middot;&middot;</div><i>{ICON}</i></div>'
                         for k, x in enumerate(items[:3]))
            srch = g.get("search", "")
            chars = "".join(f'<span id="k{gi}_{k}">{html.escape(ch) if ch != " " else "&nbsp;"}</span>' for k, ch in enumerate(srch))
            line = ('<svg class="ln" viewBox="0 0 1080 1920"><path pathLength="1" d="M 1100 330 C 760 300, 820 520, 640 640 '
                    'S 380 820, 560 980 S 700 1180, 200 1300 S -60 1380, -80 1420"/></svg>')
            L["scene"].append(f'<div class="scene" id="sc{gi}">{line}{cs}<div class="search"><em></em><div class="typed">{chars}<u></u></div></div></div>')
            cues.append({"k": "scene", "id": f"sc{gi}", "t": t0, "t1": t1})
            n = min(3, len(items))
            for k in range(n):
                cues.append({"k": "qc", "id": f"q{gi}_{k}", "t": round(t0 + 0.15 + k * max(0.35, (span - 0.6) / max(1, n)), 3)})
            if srch:
                ts = t0 + 0.35
                step = max(0.025, min(0.07, (t1 - 0.15 - ts) / len(srch)))
                cues += [{"k": "ch", "id": f"k{gi}_{k}", "t": round(ts + k * step, 3)} for k in range(len(srch))]
        elif mode == "button":
            label = g.get("label") or " ".join(tidy(words[i]["w"]) for i in big)
            L["scene"].append(f'<div class="scene" id="sc{gi}"><div class="rings">' + "".join(f'<b id="rg{gi}_{k}"></b>' for k in range(3)) +
                              f'</div><div class="btn" id="bt{gi}">{html.escape(label)} &rarr;</div><div class="cur" id="cu{gi}">{CURSOR}</div></div>')
            click = round(max(t0 + 0.55, min(t1 - 0.3, words[big[0]]["s"])), 3)
            cues.append({"k": "scene", "id": f"sc{gi}", "t": t0, "t1": t1})
            cues.append({"k": "btn", "id": f"bt{gi}", "cur": f"cu{gi}", "rg": [f"rg{gi}_{k}" for k in range(3)], "t": t0, "click": click, "t1": t1})
        # caption: up to two small words before the key word, then the key word in serif italic
        pre = [i for i in range(max(s0, big[0] - 2), big[0])]
        sm = "".join(f'<span id="c{i}" class="cw">{html.escape(tidy(words[i]["w"]))}</span>' for i in pre)
        it = "".join(f'<span id="c{i}" class="ci">{html.escape(tidy(words[i]["w"]))}</span>' for i in big)
        cy = CAP_Y - (0.04 if mode == "cards" else 0.0)
        L["cap"].append(f'<div id="cp{gi}" class="cap" style="top:{cy * H:.0f}px">{sm}{it}</div>')
        cues.append({"k": "cp", "id": f"cp{gi}", "t": round(words[pre[0] if pre else big[0]]["s"] - 0.03, 3), "t1": t1})
        cues += [{"k": "cw", "id": f"c{i}", "t": round(words[i]["s"], 3)} for i in pre]
        cues += [{"k": "ck", "id": f"c{i}", "t": round(words[i]["s"], 3)} for i in big]
    rib_y = rib_y or 0.42 * H
    y = rib_y
    ribbon = (f'<svg id="rib" viewBox="0 0 1080 1920"><defs><linearGradient id="rgd" x1="0" x2="1">'
              f'<stop offset="0" stop-color="{AC}" stop-opacity=".35"/><stop offset=".45" stop-color="#D6C9FF" stop-opacity=".9"/>'
              f'<stop offset="1" stop-color="{AC}" stop-opacity=".25"/></linearGradient></defs><g id="ribg">'
              f'<path class="band" d="M -160 {y + 120:.0f} C 200 {y - 160:.0f}, 520 {y + 260:.0f}, 820 {y - 40:.0f} S 1150 {y - 260:.0f}, 1260 {y - 120:.0f}"/>'
              f'<path class="edge" d="M -160 {y + 47:.0f} C 200 {y - 233:.0f}, 520 {y + 187:.0f}, 820 {y - 113:.0f} S 1150 {y - 333:.0f}, 1260 {y - 193:.0f}"/>'
              f'<path class="edge" d="M -160 {y + 193:.0f} C 200 {y - 87:.0f}, 520 {y + 333:.0f}, 820 {y + 33:.0f} S 1150 {y - 187:.0f}, 1260 {y - 47:.0f}"/>'
              f'<path class="band2" d="M -160 {y + 330:.0f} C 260 {y + 120:.0f}, 600 {y + 470:.0f}, 1260 {y + 150:.0f}"/></g></svg>')
    page = f"""<!doctype html>
<html lang="en"><head><meta charset="UTF-8" />
<meta name="viewport" content="width={W}, height={H}" />
<title>glass ribbon edit</title>
<script src="https://cdn.jsdelivr.net/npm/gsap@3.14.2/dist/gsap.min.js"></script>
<style>
@font-face {{ font-family: "Inter"; src: url("fonts/Inter.ttf") format("truetype"); font-weight: 100 900; }}
@font-face {{ font-family: "ISerif"; src: url("fonts/InstrumentSerif-Italic.ttf") format("truetype"); font-style: italic; }}
body {{ margin: 0; background: #0B0620; }}
#root {{ position: relative; width: 100%; height: 100%; overflow: hidden; background: #0B0620; font-family: Inter, sans-serif; color: #fff; }}
.vid {{ position: absolute; inset: 0; width: 100%; height: 100%; object-fit: cover; }}
.layer, .mv {{ position: absolute; inset: 0; }}
#pw {{ -webkit-mask-image: linear-gradient(to bottom, transparent 0%, #000 6%); }}
#rib {{ position: absolute; inset: 0; width: 100%; height: 100%; overflow: visible; }}
#rib .band {{ fill: none; stroke: url(#rgd); stroke-width: 150; stroke-linecap: round; opacity: .85; filter: blur(1.5px); }}
#rib .band2 {{ fill: none; stroke: url(#rgd); stroke-width: 70; stroke-linecap: round; opacity: .6; filter: blur(2px); }}
#rib .edge {{ fill: none; stroke: #E4DAFF; stroke-width: 3.5; opacity: .9; filter: drop-shadow(0 0 10px {AC}) drop-shadow(0 0 24px {AC}); }}
.card {{ position: absolute; left: 56px; width: 450px; padding: 26px 30px 30px; border-radius: 22px; opacity: 0;
  background: rgba(241,236,228,.92); color: #2A2433; box-shadow: 0 24px 60px rgba(10,0,40,.45); }}
.card .ttl {{ font-family: ISerif; font-style: italic; font-size: 54px; line-height: .95; margin-bottom: 20px; }}
.row {{ display: flex; align-items: center; gap: 14px; font-size: 26px; color: rgba(42,36,51,.35); margin-top: 12px; }}
.row b {{ width: 26px; height: 26px; border-radius: 50%; border: 2.5px solid rgba(42,36,51,.3); box-sizing: border-box; }}
.row.on {{ color: #2A2433; }}
.row.on b {{ background: {AC}; border-color: {AC}; box-shadow: 0 0 10px {AC}; }}
.tile {{ position: absolute; left: 548px; width: 76px; height: 76px; border-radius: 50%; opacity: 0; display: grid; place-items: center;
  background: rgba(241,236,228,.85); box-shadow: 0 10px 30px rgba(10,0,40,.4); }}
.tile svg, .qc i svg {{ width: 44px; height: 44px; fill: none; stroke: #3A2F55; stroke-width: 1.8; stroke-linecap: round; }}
.pill {{ position: absolute; left: 50%; transform: translate(-50%, -50%); padding: 14px 30px; border-radius: 40px; opacity: 0; white-space: nowrap;
  background: #F1ECE4; color: #2A2433; font-size: 30px; font-weight: 500; box-shadow: 0 10px 30px rgba(10,0,40,.45); }}
.scene {{ position: absolute; inset: 0; opacity: 0; overflow: hidden;
  background: radial-gradient(circle at 50% 42%, rgba(150,110,255,.55) 0%, rgba(80,40,190,.35) 28%, rgba(20,8,60,0) 60%),
              repeating-linear-gradient(90deg, rgba(255,255,255,.035) 0 3px, rgba(0,0,0,0) 3px 34px),
              linear-gradient(180deg, #160A3D 0%, #22105A 45%, #0D0628 100%); }}
.scene::before, .scene::after {{ content: ""; position: absolute; border-radius: 50%; filter: blur(2px);
  background: radial-gradient(circle at 35% 30%, rgba(220,205,255,.75), rgba(140,100,255,.35) 45%, rgba(80,40,200,0) 70%); }}
.scene::before {{ width: 150px; height: 150px; left: 60px; top: 150px; }}
.scene::after {{ width: 110px; height: 110px; right: 90px; top: 1320px; }}
.ln {{ position: absolute; inset: 0; width: 100%; height: 100%; overflow: visible; }}
.ln path {{ fill: none; stroke: #CDBEFF; stroke-width: 5; stroke-dasharray: 1; stroke-dashoffset: 1; filter: drop-shadow(0 0 8px {AC}) drop-shadow(0 0 22px {AC}); }}
.qc {{ position: absolute; width: 380px; height: 150px; border-radius: 22px; opacity: 0; transform: rotate(var(--r));
  background: rgba(241,236,228,.94); color: #2A2433; box-shadow: 0 24px 50px rgba(10,0,40,.5); }}
.qc .qt {{ position: absolute; left: 30px; top: 24px; font-size: 36px; font-weight: 600; }}
.qc .qd {{ position: absolute; left: 30px; top: 82px; font-size: 30px; color: rgba(42,36,51,.45); letter-spacing: .1em; }}
.qc i {{ position: absolute; right: 22px; top: 20px; width: 60px; height: 60px; border-radius: 50%; display: grid; place-items: center;
  background: rgba(255,255,255,.7); }}
.search {{ position: absolute; left: 120px; right: 120px; top: {CAP_Y * H + 70:.0f}px; height: 78px; border-radius: 40px; background: #F1ECE4;
  box-shadow: 0 14px 40px rgba(10,0,40,.5); display: flex; align-items: center; padding: 0 30px; gap: 18px; color: #2A2433; font-size: 32px; }}
.search em {{ width: 26px; height: 26px; border: 3.5px solid #3A2F55; border-radius: 50%; box-sizing: border-box; position: relative; flex: none; }}
.search em::after {{ content: ""; position: absolute; width: 12px; height: 3.5px; background: #3A2F55; right: -10px; bottom: -6px; transform: rotate(45deg); }}
.typed {{ white-space: nowrap; overflow: hidden; }}
.typed span {{ display: none; }}
.typed u {{ display: inline-block; width: 3px; height: 36px; background: #3A2F55; vertical-align: middle; margin-left: 2px; text-decoration: none; }}
.btn {{ position: absolute; left: 50%; top: 52%; transform: translate(-50%, -50%); padding: 30px 64px; border-radius: 60px; background: #F1ECE4;
  color: #2A2433; font-size: 50px; font-weight: 600; white-space: nowrap; box-shadow: 0 20px 60px rgba(10,0,40,.5), 0 0 60px rgba(160,130,255,.4); }}
.rings b {{ position: absolute; left: 50%; top: 52%; width: 520px; height: 220px; margin: -110px 0 0 -260px; border-radius: 120px;
  border: 2.5px solid rgba(205,190,255,.8); opacity: 0; }}
.cur {{ position: absolute; left: 0; top: 0; width: 70px; height: 70px; }}
.cur svg {{ width: 70px; height: 70px; fill: #fff; stroke: #1B1430; stroke-width: 1.4; filter: drop-shadow(0 4px 8px rgba(0,0,0,.5)); }}
.cap {{ position: absolute; left: 0; right: 0; text-align: center; opacity: 0; transform: translateY(-50%); white-space: nowrap;
  text-shadow: 0 4px 24px rgba(10,0,40,.7); }}
.cw {{ display: none; font-size: 54px; font-weight: 400; letter-spacing: -.01em; margin-right: .22em; vertical-align: baseline; }}
.ci {{ display: none; font-family: ISerif; font-style: italic; font-size: 124px; line-height: 1; margin-right: .12em; }}
</style></head>
<body>
<div id="root" data-composition-id="main" data-start="0" data-width="{W}" data-height="{H}" data-duration="{dur}">
  <div id="vw" class="mv"><video id="bg" class="vid" src="assets/bg.mp4" data-start="0" data-duration="{dur}" data-track-index="0" muted playsinline></video></div>
  <div class="layer" id="ribl">{ribbon}</div>
  <div class="layer">{"".join(L["card"])}</div>
  <div id="pw" class="mv"><video id="person" class="vid" src="assets/person.webm" data-start="0" data-duration="{dur}" data-track-index="1" muted playsinline></video></div>
  <div class="layer">{"".join(L["front"])}</div>
  <div class="layer">{"".join(L["scene"])}</div>
  <div class="layer">{"".join(L["cap"])}</div>
</div>
<script>
const CUES = {json.dumps(cues)};
function build() {{
  const tl = gsap.timeline({{ paused: true }});
  tl.fromTo("#ribg", {{ x: -50, y: 10 }}, {{ x: 50, y: -10, duration: {dur}, ease: "sine.inOut" }}, 0);
  tl.fromTo("#rib .edge, #rib .band", {{ strokeDasharray: "2400 2400", strokeDashoffset: 2400 }}, {{ strokeDashoffset: 0, duration: 0.9, ease: "power2.out" }}, 0);
  let prev = null;
  for (const c of CUES) {{
    const el = c.id ? document.getElementById(c.id) : null;
    if (c.k === "mode") {{
      tl.set(["#vw", "#pw"], {{ y: c.y }}, c.t);
      if (prev !== null && (c.m === "speaker") !== (prev === "speaker"))
        tl.fromTo("#root", {{ filter: "blur(18px)" }}, {{ filter: "blur(0px)", duration: 0.22, ease: "power2.out", immediateRender: false }}, c.t);
      prev = c.m;
    }} else if (c.k === "card") {{
      tl.fromTo(el, {{ opacity: 0, y: -30, scale: .94 }}, {{ opacity: 1, y: 0, scale: 1, duration: 0.3, ease: "power3.out", immediateRender: false }}, c.t);
      tl.fromTo("#" + c.tile, {{ opacity: 0, scale: .5 }}, {{ opacity: 1, scale: 1, duration: 0.25, ease: "back.out(2)", immediateRender: false }}, c.t + 0.2);
      tl.set([el, "#" + c.tile], {{ opacity: 0 }}, c.t1);
    }} else if (c.k === "row") {{
      tl.set(el, {{ className: "row on" }}, c.t);
    }} else if (c.k === "pill") {{
      tl.fromTo(el, {{ opacity: 0, y: 16 }}, {{ opacity: 1, y: 0, duration: 0.2, ease: "power2.out", immediateRender: false }}, c.t);
      tl.set(el, {{ opacity: 0 }}, c.t1);
    }} else if (c.k === "scene") {{
      tl.set(el, {{ opacity: 1 }}, c.t);
      const ln = el.querySelector(".ln path");
      if (ln) tl.fromTo(ln, {{ strokeDashoffset: 1 }}, {{ strokeDashoffset: 0, duration: Math.min(1.2, c.t1 - c.t), ease: "power1.inOut", immediateRender: false }}, c.t);
      tl.set(el, {{ opacity: 0 }}, c.t1);
    }} else if (c.k === "qc") {{
      tl.fromTo(el, {{ opacity: 0, scale: .82, filter: "blur(8px)" }}, {{ opacity: 1, scale: 1, filter: "blur(0px)", duration: 0.28, ease: "power3.out", immediateRender: false }}, c.t);
    }} else if (c.k === "ch") {{
      tl.set(el, {{ display: "inline" }}, c.t);
    }} else if (c.k === "btn") {{
      const cur = document.getElementById(c.cur);
      tl.fromTo(el, {{ opacity: 0, scale: .85 }}, {{ opacity: 1, scale: 1, duration: 0.3, ease: "back.out(1.8)", immediateRender: false }}, c.t);
      tl.fromTo(cur, {{ x: 900, y: 1500 }}, {{ x: 610, y: 1010, duration: Math.max(0.3, c.click - c.t - 0.05), ease: "power2.inOut", immediateRender: false }}, c.t);
      tl.to(el, {{ scale: .93, duration: 0.07 }}, c.click);
      tl.to(el, {{ scale: 1, duration: 0.18, ease: "back.out(3)" }}, c.click + 0.07);
      c.rg.forEach((r, k) => tl.fromTo("#" + r, {{ opacity: .8, scale: 1 }}, {{ opacity: 0, scale: 2.4, duration: 0.9, ease: "power2.out", immediateRender: false }}, c.click + k * 0.16));
    }} else if (c.k === "cp") {{
      tl.set(el, {{ opacity: 1 }}, c.t);
      tl.set(el, {{ opacity: 0 }}, c.t1);
    }} else if (c.k === "cw") {{
      tl.set(el, {{ display: "inline-block" }}, c.t);
      tl.fromTo(el, {{ opacity: 0, y: 14 }}, {{ opacity: 1, y: 0, duration: 0.15, ease: "power2.out", immediateRender: false }}, c.t);
    }} else if (c.k === "ck") {{
      tl.set(el, {{ display: "inline-block" }}, c.t);
      tl.fromTo(el, {{ opacity: 0, filter: "blur(10px)", y: 10 }}, {{ opacity: 1, filter: "blur(0px)", y: 0, duration: 0.25, ease: "power3.out", immediateRender: false }}, c.t);
    }}
  }}
  tl.to({{}}, {{ duration: 0.01 }}, {dur} - 0.01);
  window.__timelines["main"] = tl;
}}
document.fonts.load('400 54px Inter').then(() => document.fonts.load('italic 100px ISerif')).then(() => document.fonts.ready).then(build);
</script>
</body></html>
"""
    (wd / "index.html").write_text(page)
    print("wrote index.html", len(cues), "cues", dur, "s")


if __name__ == "__main__":
    main()

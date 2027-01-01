"""Write index.html (HyperFrames) for the paper story film from assets/timing.json.

    python3 build.py <workdir>

Every scene: cream paper, a small paper slip with the lead-in words, one big navy word or number (it can count up or down),
a small line under it, and one collage piece made of paper cut-outs with torn white edges:
  people  a grid of little figures popping in, with a key ("each figure = N")
  paper   a newspaper drops onto the paper, then a rubber stamp hits
  count   a sheet of squares that fill one by one while the number counts
  bars    two paper bars rise on a ruler; the second one gets a blue pen circle
  word    sky and drifting clouds only
  photo   no built-in piece: the scene is carried by its photos
Any scene can also have photos (cut-outs or torn prints, see photos.py), navy date tags and a rubber stamp.
The camera pushes in slowly on every scene, so something always moves.
"""
import html
import json
import re
import sys
from pathlib import Path

W, H = 1080, 1920
FIG = ('<svg class="fig" viewBox="0 0 80 130"><circle cx="40" cy="22" r="17"/>'
       '<path d="M14 128 L18 66 Q20 44 40 44 Q60 44 62 66 L66 128 Z"/></svg>')
CLOUD = ('<svg class="cloud" viewBox="0 0 300 140"><path d="M40 120 Q0 120 10 90 Q15 62 52 70 Q55 30 100 34 Q128 0 170 22 '
         'Q205 6 222 46 Q270 40 272 80 Q300 88 286 112 Q280 124 250 122 Z"/></svg>')


JAG = [0, 9, -4, 12, 2, -7, 10, -2, 6, -9, 4, 11, -5, 7, -1, 13, -6, 3, 9, -8, 5, 0, 10, -3, 8, -6]


def torn_polys():
    """clip-paths for the two wipes: A = visible right of a torn vertical edge at --q %, B = visible above a torn edge at --p %."""
    a = ", ".join(f"calc(var(--q) * 1% + {JAG[k % len(JAG)]}px) {y}%" for k, y in enumerate(range(0, 101, 4)))
    b = ", ".join(f"{x}% calc(var(--p) * 1% + {JAG[k % len(JAG)]}px)" for k, x in enumerate(range(100, -1, -4)))
    return f"polygon({a}, 110% 100%, 110% 0%)", f"polygon(-10% -10%, 110% -10%, 110% calc(var(--p) * 1% + 6px), {b}, -10% calc(var(--p) * 1% + 6px))"


def fmt(v, like):
    dec = len(like.split(".")[1].rstrip("%")) if "." in like else 0
    s = f"{v:,.{dec}f}" if "," in like else f"{v:.{dec}f}"
    return s + ("%" if like.endswith("%") else "")


def piece(sc, i, AC):
    k = sc.get("kind", "word")
    if k == "people":
        n = sc.get("figures", 50)
        cols = 10
        figs = "".join(f'<div class="fw" id="f{i}_{j}" style="left:{80 + (j % cols) * 92}px;top:{760 + (j // cols) * 150}px">{FIG}</div>'
                       for j in range(n))
        key = f'<div class="key" style="top:{760 + ((n - 1) // cols + 1) * 150 + 30}px">{html.escape(sc.get("key", ""))}</div>'
        return figs + key, n
    if k == "paper":
        st = html.escape(sc.get("stamp", ""))
        return (f'<div class="news cut" id="nw{i}"><div class="nh">{html.escape(sc.get("headline", ""))}</div>'
                f'<div class="ns">{html.escape(sc.get("subhead", ""))}</div><div class="cols"><i></i><i></i><i></i></div></div>'
                + (f'<div class="stamp" id="st{i}" style="color:{AC};border-color:{AC}">{st}</div>' if st else "")), 0
    if k == "count":
        n = int(sc.get("squares", 192))
        cols = 16
        sq = "".join(f'<b id="q{i}_{j}"></b>' for j in range(n))
        return f'<div class="sheet cut" style="grid-template-columns: repeat({cols}, 44px)">{sq}</div>', n
    if k == "bars":
        lo, hi = sc.get("axis", [0, 100])
        bars = sc.get("bars", [])
        tk = sc.get("ticks") or [[v, f"{v:g}%"] for v in range(int(lo), int(hi) + 1)]
        ticks = "".join(f'<div class="tick" style="bottom:{(v - lo) / (hi - lo) * 640:.0f}px"><span>{html.escape(str(lab))}</span></div>'
                        for v, lab in tk)
        gap = min(330, 800 // max(1, len(bars)))
        bw = min(220, gap - 40)
        out = f'<div class="chart"><div class="ruler" id="ax{i}">{ticks}</div>'
        for j, b in enumerate(bars):
            hgt = (b["value"] - lo) / (hi - lo) * 640
            hgt = max(hgt, 4)
            bx = 230 + j * gap
            txt = html.escape(b.get("text", f'{b["value"]:g}%'))
            out += (f'<div class="bar cut" id="b{i}_{j}" style="left:{bx}px;width:{bw}px;height:{hgt:.0f}px"></div>'
                    f'<div class="bl" id="bl{i}_{j}" style="left:{bx - 30}px;width:{bw + 60}px;bottom:{hgt + 140:.0f}px;font-size:{52 if bw < 200 else 62}px">{txt}</div>'
                    f'<div class="bx" style="left:{bx - 30}px;width:{bw + 60}px">{html.escape(b.get("label", ""))}</div>')
        hl = (bars[-1]["value"] - lo) / (hi - lo) * 640 if bars else 0
        out += ('<svg class="pen" id="pn{0}" viewBox="0 0 300 160" style="left:{1}px;bottom:{2:.0f}px"><path pathLength="1" d="M150 10 C 260 8, 296 60, 280 100 '
                'C 262 150, 60 158, 22 112 C -6 76, 40 14, 170 16"/></svg>').format(i, 230 + (len(bars) - 1) * gap + bw // 2 - 150, hl + 118)
        if sc.get("note"):
            out += f'<div class="note">{html.escape(sc["note"])}</div>'
        return out + "</div>", len(bars)
    return "", 0


def main():
    wd = Path(sys.argv[1])
    t = json.loads((wd / "assets" / "timing.json").read_text())
    words, scenes, dur = t["words"], t["scenes"], t["duration"]
    AC = t.get("accent", "#233B6E")
    divs, cues = [], []
    PA, PB = torn_polys()
    for i, sc in enumerate(scenes):
        body, n = piece(sc, i, AC)
        sky = sc.get("sky", sc.get("kind") in ("people", "word", "count"))
        extra = ""
        for j, ph in enumerate(sc.get("photos", [])):
            extra += (f'<img class="ph cut" id="p{i}_{j}" src="assets/photos/{i}_{j}.png" style="left:{ph.get("x", 140)}px;top:{ph.get("y", 760)}px;'
                      f'width:{ph.get("w", 800)}px;z-index:{ph.get("z", 1)};--r:{ph.get("rot", 0)}deg">')
        for j, tg in enumerate(sc.get("tags", [])):
            extra += f'<div class="tag" id="tg{i}_{j}" style="left:{tg.get("x", 90)}px;top:{tg.get("y", 690)}px">{html.escape(tg["text"])}</div>'
        if sc.get("stamp") and sc.get("kind") != "paper":
            sx, sy = sc.get("stamp_pos", [520, 1460])
            extra += f'<div class="stamp" id="st{i}" style="left:{sx}px;top:{sy}px;color:{AC};border-color:{AC};z-index:9">{html.escape(sc["stamp"])}</div>'
        body = body + extra
        clouds = (f'<div class="cw" id="cw{i}a" style="left:-40px;top:520px">{CLOUD}</div>'
                  f'<div class="cw" id="cw{i}b" style="left:700px;top:600px;transform:scale(.7)">{CLOUD}</div>') if sky else ""
        divs.append(f'<div class="scene" id="s{i}"><div class="clipA" id="ca{i}" style="clip-path:{PA}"><div class="clipB" id="cb{i}" style="clip-path:{PB}"><div class="cam" id="cam{i}">'
                    + (f'<div class="sky cut"></div>' if sky else "") + clouds
                    + f'<div class="slip" id="sl{i}">{html.escape(sc.get("slip", ""))}</div>'
                    + f'<div class="big" id="bg{i}">{html.escape(sc["big"])}</div>'
                    + (f'<div class="sub" id="sb{i}">{html.escape(sc["sub"])}</div>' if sc.get("sub") else "")
                    + body + '</div></div></div></div>')
        cues.append({"k": "scene", "i": i, "kind": sc.get("kind", "word"), "t0": sc["t0"], "t1": sc["t1"], "at": sc["at_t"], "n": n,
                     "big": sc["big"], "count": sc.get("count"), "from": sc.get("count_from", 0),
                     "bars": [w["s"] for w in [words[b["at"]] for b in sc.get("bars", []) if "at" in b]],
                     "photos": [{"t": words[ph["at"]]["s"] if "at" in ph else sc["t0"] + 0.1, "from": ph.get("from", "below"),
                                 "rot": ph.get("rot", 0), "drift": ph.get("drift", [0, -14]), "in": ph.get("in", "rise")} for ph in sc.get("photos", [])],
                     "tags": [words[tg["at"]]["s"] if "at" in tg else sc["t0"] + 0.1 for tg in sc.get("tags", [])],
                     "stamp": words[sc["stamp_at"]]["s"] if "stamp_at" in sc else None,
                     "trans": sc.get("trans", "up" if i % 2 else "left"),
                     "bh": [max(4, (b["value"] - sc.get("axis", [0, 100])[0]) / (sc.get("axis", [0, 100])[1] - sc.get("axis", [0, 100])[0]) * 640) for b in sc.get("bars", [])],
                     "bv": [b["value"] for b in sc.get("bars", [])],
                     "btext": [b.get("text", f'{b["value"]:g}%') for b in sc.get("bars", [])]})
    MOTION = (Path(__file__).resolve().parent / "motion.js").read_text()
    page = f"""<!doctype html>
<html lang="en"><head><meta charset="UTF-8" />
<meta name="viewport" content="width={W}, height={H}" />
<title>paper story film</title>
<script src="https://cdn.jsdelivr.net/npm/gsap@3.14.2/dist/gsap.min.js"></script>
<style>
@font-face {{ font-family: "Play"; src: url("fonts/Playfair.ttf") format("truetype"); font-weight: 400 900; }}
@font-face {{ font-family: "Inter"; src: url("fonts/Inter.ttf") format("truetype"); font-weight: 100 900; }}
body {{ margin: 0; background: #EAE3D6; }}
#root {{ position: relative; width: 100%; height: 100%; overflow: hidden; background: #EAE3D6; font-family: Inter, sans-serif; color: #26221D; }}
#grain {{ position: absolute; inset: 0; width: 100%; height: 100%; opacity: .5; mix-blend-mode: multiply; pointer-events: none; z-index: 5; }}
#vig {{ position: absolute; inset: 0; z-index: 6; background: radial-gradient(ellipse at 50% 45%, rgba(0,0,0,0) 55%, rgba(80,60,30,.22) 100%); }}
.scene {{ position: absolute; inset: 0; opacity: 0; }}
.cam {{ position: absolute; inset: 0; transform-origin: 50% 40%; }}
.clipA, .clipB {{ position: absolute; inset: 0; background: #EAE3D6; --p: 104; --q: -4; }}
.cut {{ filter: url(#cut); }}
.sky {{ position: absolute; left: 40px; right: 40px; top: 60px; height: 820px; background: linear-gradient(180deg, #A8C1DA 0%, #C9DAE8 70%, #DCE6EC 100%); }}
.cw {{ position: absolute; width: 360px; }}
.cloud {{ width: 360px; filter: url(#cut); }}
.cloud path {{ fill: #F7F7F4; }}
.slip {{ position: absolute; right: 120px; top: 150px; padding: 10px 22px; background: #F7F2E8; font-family: Play; font-size: 40px;
  transform: rotate(-1.5deg); box-shadow: 0 4px 10px rgba(60,40,20,.25); opacity: 0; }}
.big {{ position: absolute; left: 30px; right: 30px; top: 205px; text-align: center; font-family: Play; font-weight: 800; font-size: 250px; line-height: 1;
  letter-spacing: -.02em; color: {AC}; text-shadow: 0 3px 0 rgba(255,255,255,.35), 0 8px 22px rgba(20,30,60,.18); opacity: 0; white-space: nowrap; }}
.sub {{ position: absolute; right: 110px; top: 475px; padding: 8px 20px; background: #F7F2E8; font-family: Play; font-size: 38px; opacity: 0;
  transform: rotate(1deg); box-shadow: 0 4px 10px rgba(60,40,20,.22); }}
.fw {{ position: absolute; width: 74px; height: 120px; opacity: 0; }}
.fig {{ width: 74px; height: 120px; filter: url(#cut); }}
.fig circle, .fig path {{ fill: #6E5A45; }}
.key {{ position: absolute; left: 0; right: 0; text-align: center; font-size: 26px; font-weight: 700; letter-spacing: .14em; color: #5D5144; }}
.news {{ position: absolute; left: 190px; top: 760px; width: 700px; height: 900px; background: #F1ECE2; padding: 46px 44px; box-sizing: border-box;
  transform: rotate(-3deg); opacity: 0; }}
.nh {{ font-family: Play; font-weight: 900; font-size: 74px; line-height: .98; text-align: center; text-transform: uppercase; border-bottom: 3px solid #26221D; padding-bottom: 18px; }}
.ns {{ font-size: 22px; font-weight: 700; letter-spacing: .12em; text-align: center; margin: 14px 0 22px; color: #4A4238; text-transform: uppercase; }}
.cols {{ display: grid; grid-template-columns: repeat(3, 1fr); gap: 22px; height: 520px; }}
.cols i {{ display: block; background: repeating-linear-gradient(180deg, #8C8478 0 5px, transparent 5px 17px); opacity: .75; }}
.stamp {{ position: absolute; left: 520px; top: 1460px; padding: 14px 34px; border: 8px solid; border-radius: 14px; font-family: Inter; font-weight: 900;
  font-size: 80px; letter-spacing: .06em; transform: rotate(-12deg); opacity: 0; mix-blend-mode: multiply; }}
.sheet {{ position: absolute; left: 92px; top: 780px; display: grid; gap: 8px; padding: 30px; background: #F4EFE5; }}
.sheet b {{ width: 44px; height: 44px; background: #D8D0C2; display: block; }}
.chart {{ position: absolute; left: 0; right: 0; top: 800px; height: 900px; }}
.ruler {{ transform-origin: 50% 100%; position: absolute; left: 140px; bottom: 120px; height: 640px; width: 4px; background: #26221D; }}
.tick {{ position: absolute; left: -18px; width: 22px; height: 3px; background: #26221D; }}
.tick span {{ position: absolute; right: 30px; top: -16px; font-size: 26px; white-space: nowrap; font-weight: 700; color: #5D5144; }}
.bar {{ position: absolute; bottom: 120px; width: 220px; background: linear-gradient(90deg, #B9A88E, #D7CAB3 45%, #A89678); transform-origin: 50% 100%; transform: scaleY(0); }}
.bar:last-of-type {{ }}
.bl {{ position: absolute; width: 220px; text-align: center; font-family: Play; font-weight: 800; font-size: 62px; color: {AC}; opacity: 0; }}
.bx {{ position: absolute; bottom: 60px; width: 220px; text-align: center; font-size: 26px; font-weight: 800; letter-spacing: .14em; color: #5D5144; }}
.pen {{ position: absolute; width: 320px; height: 150px; overflow: visible; }}
.pen path {{ fill: none; stroke: {AC}; stroke-width: 7; stroke-linecap: round; stroke-dasharray: 1; stroke-dashoffset: 1; }}
.ph {{ position: absolute; opacity: 0; transform: rotate(var(--r)); }}
.grain-photo {{ }}
.tag {{ position: absolute; padding: 10px 24px; background: {AC}; color: #F7F2E8; font-family: Inter; font-weight: 800; font-size: 30px;
  letter-spacing: .12em; border-radius: 30px; opacity: 0; z-index: 8; box-shadow: 0 4px 10px rgba(20,30,60,.3); }}
.note {{ position: absolute; left: 110px; bottom: 10px; font-size: 22px; color: #7A6E60; font-weight: 600; letter-spacing: .06em; }}
</style></head>
<body>
<div id="root" data-composition-id="main" data-start="0" data-width="{W}" data-height="{H}" data-duration="{dur}">
  <svg width="0" height="0" style="position:absolute"><defs>
    <filter id="cut" x="-15%" y="-15%" width="130%" height="130%">
      <feMorphology in="SourceAlpha" operator="dilate" radius="7" result="d"/>
      <feTurbulence type="fractalNoise" baseFrequency="0.08" numOctaves="2" seed="4" result="n"/>
      <feDisplacementMap in="d" in2="n" scale="10" xChannelSelector="R" yChannelSelector="G" result="t"/>
      <feFlood flood-color="#FCFAF5"/><feComposite in2="t" operator="in" result="w"/>
      <feGaussianBlur in="t" stdDeviation="5" result="b"/><feOffset in="b" dy="6" result="bo"/>
      <feFlood flood-color="#3C2814" flood-opacity=".35"/><feComposite in2="bo" operator="in" result="sh"/>
      <feMerge><feMergeNode in="sh"/><feMergeNode in="w"/><feMergeNode in="SourceGraphic"/></feMerge>
    </filter>
    <filter id="gr"><feTurbulence type="fractalNoise" baseFrequency="0.85" numOctaves="2" seed="9"/><feColorMatrix values="0 0 0 0 .55  0 0 0 0 .48  0 0 0 0 .38  0 0 0 .45 0"/></filter>
  </defs></svg>
  {"".join(divs)}
  <svg id="grain" viewBox="0 0 {W} {H}"><rect width="{W}" height="{H}" filter="url(#gr)"/></svg>
  <div id="vig"></div>
</div>
<script>const CUES = {json.dumps(cues)}; const DUR = {dur}; const AC = "{AC}";</script>
<script>{MOTION}</script>
</body></html>
"""
    (wd / "index.html").write_text(page)
    print("wrote index.html", len(scenes), "scenes", dur, "s")


if __name__ == "__main__":
    main()

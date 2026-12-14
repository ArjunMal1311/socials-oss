"""Write index.html (HyperFrames) for the glass-card edit from assets/timing.json.

    python3 build.py <workdir>

The room is a coloured studio (prep swaps it); every beat has a mode:
  card   you in the studio, a frosted glass phone card behind your head with the hook word, a check badge and a label chip
  trend  a dark scene: a glowing line falls (red) or climbs (gold) behind a glass arrow tile, the beat's words under it
  orb    a warm sand scene: a gold orb, the line above it with the key word in gold script, glass cards fanning out with strong words
  word   you in the studio, a small label and one heavy word landing above your head (use it to close)
Captions run all the way: white, word by word, the key word in gold script.
"""
import html
import json
import re
import sys
from pathlib import Path

W, H = 1080, 1920


def tidy(w):
    return re.sub(r"[^\w?'!$%.,-]", "", w).rstrip(".,")


def chunks(words, groups, mx=3):
    gid = {i: gi for gi, g in enumerate(groups) for i in range(g["span"][0], g["span"][1] + 1)}
    out, cur = [], []
    for i, w in enumerate(words):
        if i not in gid:
            continue
        if cur and (len(cur) == mx or gid.get(i) != gid.get(cur[-1]) or w["s"] - words[cur[-1]]["e"] > 0.2
                    or re.search(r"[.!?,]$", words[cur[-1]]["w"])):
            out.append(cur)
            cur = []
        cur.append(i)
    if cur:
        out.append(cur)
    return out, gid


def main():
    wd = Path(sys.argv[1])
    t = json.loads((wd / "assets" / "timing.json").read_text())
    words, groups, dur = t["words"], t["groups"], t["duration"]
    GOLD = t.get("color", "#E8B85C")
    CAP_Y = t.get("caption_y", 0.76)
    HEAD_MIN = 0.3
    big = {i for g in groups for i in g["big"]}
    say = lambda r: " ".join(tidy(words[i]["w"]) for i in r)
    L = {"behind": [], "front": [], "scene": [], "cap": []}
    cues = []

    for gi, g in enumerate(groups):
        mode = g.get("mode", "card")
        t0, t1 = round(g["t0"], 3), round(g["t1"], 3)
        s0, s1 = g["span"]
        ht = g.get("head_top", t.get("head_top", 0.3))
        shift = max(0.0, HEAD_MIN - ht) if mode in ("card", "word") else 0.0
        cues.append({"k": "mode", "m": mode, "t": t0, "t1": t1, "y": round(shift * H)})
        key = say(g["big"])
        lead = [i for i in range(s0, g["big"][0])][-2:]                # up to two words before the hook
        if mode == "card":
            top = max(0.1, max(ht, HEAD_MIN) - 0.2)
            L["behind"].append(
                f'<div id="cd{gi}" class="pc" style="top:{top * 100:.1f}%"><i class="notch"></i>'
                f'<div class="pre">{html.escape(say(lead))}</div><div class="hook">{html.escape(key)}</div>'
                f'<div class="check">&#10003;</div></div>')
            L["front"].append(f'<div id="ch{gi}" class="chip" style="top:{(max(ht, HEAD_MIN) + 0.17) * 100:.1f}%"><i></i>{html.escape(key.upper())}</div>')
            cues += [{"k": "card", "id": f"cd{gi}", "t": t0, "t1": t1, "hook": round(words[g["big"][0]]["s"], 3)},
                     {"k": "chip", "id": f"ch{gi}", "t": round(min(words[g["big"][-1]]["e"] + 0.1, t1 - 0.35), 3), "t1": t1}]
        elif mode == "trend":
            up = g.get("dir", "down") == "up"
            col = GOLD if g.get("color") == "gold" else "#FF2D55"
            path = ("M -40 1300 L 180 1140 L 300 1190 L 470 980 L 600 1020 L 760 800 L 880 840 L 1120 560" if up else
                    "M -40 620 L 180 760 L 300 700 L 470 900 L 600 860 L 760 1080 L 880 1040 L 1120 1300")
            L["scene"].append(
                f'<div id="tr{gi}" class="scene trend"><svg viewBox="0 0 {W} {H}" class="line"><path pathLength="1" d="{path}" style="stroke:{col};color:{col}"/></svg>'
                f'<div class="tile" style="--c:{col}">{"&#8599;" if up else "&#8600;"}</div><div class="under">{html.escape(key.lower())}</div></div>')
            cues.append({"k": "trend", "id": f"tr{gi}", "t": t0, "t1": t1})
        elif mode == "orb":
            cards = g.get("cards") or []
            pos = [(-330, -230), (330, -190), (-370, 60), (360, 110), (-250, 300), (250, 330)]
            cs = "".join(f'<div class="oc" id="oc{gi}_{k}" data-x="{x}" data-y="{y}">{html.escape(c)}</div>'
                         for k, (c, (x, y)) in enumerate(zip(cards[:6], pos)))
            L["scene"].append(
                f'<div id="ob{gi}" class="scene orb"><div class="line">{html.escape(say(lead))}</div><div class="okey">{html.escape(key)}</div>'
                f'<div class="ball"></div>{cs}</div>')
            cues.append({"k": "orb", "id": f"ob{gi}", "t": t0, "t1": t1, "n": min(6, len(cards)), "g": gi})
        elif mode == "word":
            top = max(0.12, max(ht, HEAD_MIN) - 0.06)
            L["front"].append(f'<div id="wd{gi}" class="hw" style="top:{top * 100:.1f}%"><div class="lab">{html.escape(say(lead))}</div>'
                              f'<div class="heavy">{html.escape(key)}</div></div>')
            cues.append({"k": "word", "id": f"wd{gi}", "t": round(words[g["big"][0]]["s"] - 0.05, 3), "t1": t1, "lab": t0})

    ch, gid = chunks(words, groups)
    plates = []
    for ci, c in enumerate(ch):
        plain = groups[gid[c[0]]].get("mode") in ("card", "word")
        spans = "".join(f'<span id="k{i}" class="cw{" cg" if i in big else ""}">{html.escape(tidy(words[i]["w"]))}</span>' for i in c)
        L["cap"].append(f'<div id="cp{ci}" class="cap{"" if plain else " pill"}" style="top:{CAP_Y * 100:.1f}%">{spans}</div>')
        plates.append({"k": "cp", "id": f"cp{ci}", "t": round(max(0.0, words[c[0]]["s"] - 0.02), 3), "t1": round(words[c[-1]]["e"] + 0.3, 3)})
        cues += [{"k": "cw", "id": f"k{i}", "t": round(words[i]["s"], 3)} for i in c]
    for a, b in zip(plates, plates[1:]):
        a["t1"] = min(a["t1"], b["t"])
    cues += plates

    page = f"""<!doctype html>
<html lang="en"><head><meta charset="UTF-8" />
<meta name="viewport" content="width={W}, height={H}" />
<title>glass card edit</title>
<script src="https://cdn.jsdelivr.net/npm/gsap@3.14.2/dist/gsap.min.js"></script>
<style>
@font-face {{ font-family: "Inter"; src: url("fonts/Inter.ttf") format("truetype"); font-weight: 100 900; }}
@font-face {{ font-family: "Script"; src: url("fonts/GreatVibes.ttf") format("truetype"); }}
body {{ margin: 0; background: #22040c; }}
#root {{ position: relative; width: 100%; height: 100%; overflow: hidden; background: #22040c; font-family: Inter, sans-serif; color: #fff; }}
.vid {{ position: absolute; inset: 0; width: 100%; height: 100%; object-fit: cover; }}
.layer, .mv {{ position: absolute; inset: 0; }}
#stage {{ position: absolute; inset: 0; }}
#pw {{ -webkit-mask-image: linear-gradient(to bottom, transparent 0%, #000 8%); }}
.pc {{ position: absolute; left: 50%; width: 520px; height: 900px; margin-left: -260px; border-radius: 70px; opacity: 0;
  background: linear-gradient(160deg, rgba(255,220,230,.34) 0%, rgba(255,160,185,.16) 40%, rgba(255,255,255,.06) 100%);
  border: 2px solid rgba(255,225,235,.45); box-shadow: inset 0 0 60px rgba(255,200,215,.18), 0 30px 80px rgba(40,0,10,.45);
  backdrop-filter: blur(12px); text-align: center; }}
.pc .notch {{ display: block; width: 120px; height: 20px; border-radius: 12px; background: rgba(255,255,255,.85); margin: 34px auto 34px; }}
.pc .pre {{ font-size: 40px; font-weight: 600; color: rgba(255,240,245,.85); opacity: 0; }}
.pc .hook {{ font-size: 84px; font-weight: 800; letter-spacing: -0.03em; line-height: 1; padding: 0 30px; opacity: 0; }}
.check {{ position: absolute; right: -24px; top: 150px; width: 66px; height: 66px; border-radius: 50%; background: #fff; color: #7a0c26;
  font-size: 40px; font-weight: 900; line-height: 66px; text-align: center; transform: scale(0); box-shadow: 0 6px 20px rgba(0,0,0,.3); }}
.chip {{ position: absolute; left: 70px; opacity: 0; display: flex; align-items: center; gap: 12px; padding: 12px 24px 12px 14px; border-radius: 40px;
  background: rgba(30,8,14,.72); font-size: 30px; font-weight: 700; letter-spacing: .04em; }}
.chip i {{ width: 26px; height: 26px; border-radius: 50%; background: {GOLD}; box-shadow: 0 0 12px {GOLD}; }}
.scene {{ position: absolute; inset: 0; opacity: 0; }}
.trend {{ background: radial-gradient(ellipse at 50% 45%, #1c0408 0%, #050102 70%); }}
.trend .line {{ position: absolute; inset: 0; width: 100%; height: 100%; overflow: visible; }}
.trend path {{ fill: none; stroke-width: 7; stroke-linejoin: round; stroke-dasharray: 1; stroke-dashoffset: 1; filter: drop-shadow(0 0 12px currentColor); }}
.trend .tile {{ position: absolute; left: 50%; top: 42%; width: 230px; height: 230px; margin: -115px 0 0 -115px; border-radius: 48px;
  background: linear-gradient(150deg, rgba(255,255,255,.16), rgba(255,255,255,.04)); border: 2px solid rgba(255,255,255,.25);
  backdrop-filter: blur(10px); font-size: 130px; line-height: 230px; text-align: center; color: var(--c); text-shadow: 0 0 24px var(--c); }}
.trend .under {{ position: absolute; left: 0; right: 0; top: 51%; text-align: center; font-size: 40px; font-weight: 600; color: rgba(255,255,255,.8); }}
.orb {{ background: radial-gradient(ellipse at 50% 40%, #E2C38D 0%, #C29A5C 45%, #7d5a2c 100%); }}
.orb .line {{ position: absolute; left: 0; right: 0; top: 23%; text-align: center; font-size: 40px; font-weight: 600; color: rgba(60,40,15,.8); }}
.orb .okey {{ position: absolute; left: 0; right: 0; top: 26.5%; text-align: center; font-family: Script; font-size: 130px; color: #8a5a12;
  text-shadow: 0 2px 0 rgba(255,240,200,.6); }}
.orb .ball {{ position: absolute; left: 50%; top: 47%; width: 440px; height: 440px; margin: -220px 0 0 -220px; border-radius: 50%;
  background: radial-gradient(circle at 36% 30%, #FFF3CF 0%, #EEC879 22%, #C79443 52%, #8a5a20 78%, #5a3812 100%);
  box-shadow: 0 0 0 26px rgba(255,236,190,.25), 0 30px 90px rgba(80,50,10,.55); }}
.orb .oc {{ position: absolute; left: 50%; top: 47%; margin: -36px 0 0 0; padding: 14px 30px; border-radius: 22px; opacity: 0; transform-origin: center;
  background: rgba(255,252,244,.82); color: #3a2a14; font-size: 34px; font-weight: 700; box-shadow: 0 10px 26px rgba(80,50,10,.25); white-space: nowrap; }}
.hw {{ position: absolute; left: 0; right: 0; text-align: center; opacity: 0; }}
.hw .lab {{ font-size: 40px; font-weight: 600; color: rgba(255,235,240,.85); margin-bottom: 4px; }}
.hw .heavy {{ font-size: 230px; font-weight: 900; letter-spacing: -0.05em; line-height: .95; text-shadow: 0 10px 40px rgba(40,0,10,.5); white-space: nowrap; }}
.cap {{ position: absolute; left: 50%; transform: translate(-50%, -50%); white-space: nowrap; opacity: 0; font-size: 54px; font-weight: 700;
  text-shadow: 0 3px 16px rgba(0,0,0,.55); }}
.cap.pill {{ background: rgba(30,18,10,.62); border-radius: 16px; padding: 8px 26px 12px; }}
.cw {{ display: none; margin: 0 .12em; }}
.cg {{ font-family: Script; font-weight: 400; font-size: 1.5em; color: {GOLD}; line-height: .6; }}
</style></head>
<body>
<div id="root" data-composition-id="main" data-start="0" data-width="{W}" data-height="{H}" data-duration="{dur}">
  <div id="stage">
    <div id="vw" class="mv"><video id="bg" class="vid" src="assets/bg.mp4" data-start="0" data-duration="{dur}" data-track-index="0" muted playsinline></video></div>
    <div class="layer">{"".join(L["behind"])}</div>
    <div id="pw" class="mv"><video id="person" class="vid" src="assets/person.webm" data-start="0" data-duration="{dur}" data-track-index="1" muted playsinline></video></div>
    <div class="layer">{"".join(L["front"])}</div>
  </div>
  <div class="layer">{"".join(L["scene"])}</div>
  <div class="layer">{"".join(L["cap"])}</div>
</div>
<script>
const CUES = {json.dumps(cues)};
function fit() {{
  document.querySelectorAll(".hw .heavy").forEach(el => {{
    const w = el.scrollWidth;
    if (w > 0.92 * {W}) el.style.fontSize = Math.floor(230 * 0.92 * {W} / w) + "px";
  }});
  document.querySelectorAll(".pc .hook").forEach(el => {{
    const w = el.scrollWidth;
    if (w > 470) el.style.fontSize = Math.floor(84 * 470 / w) + "px";
  }});
  document.querySelectorAll(".orb .oc").forEach(el => {{ el.style.marginLeft = -(el.offsetWidth / 2) + "px"; }});
}}
function build() {{
  fit();
  const tl = gsap.timeline({{ paused: true }});
  let prev = null;
  const isPerson = m => m === "card" || m === "word";
  for (const c of CUES) {{
    const el = c.id ? document.getElementById(c.id) : null;
    if (c.k === "mode") {{
      tl.set(["#vw", "#pw"], {{ y: c.y }}, c.t);
      if (prev !== null && (isPerson(c.m) !== isPerson(prev) || !isPerson(c.m)))
        tl.fromTo("#root", {{ filter: "blur(18px)" }}, {{ filter: "blur(0px)", duration: 0.22, ease: "power2.out", immediateRender: false }}, c.t);   // rack focus
      prev = c.m;
    }} else if (c.k === "card") {{
      tl.fromTo(el, {{ opacity: 0, y: 140 }}, {{ opacity: 1, y: 0, duration: 0.35, ease: "power3.out" }}, c.t);
      tl.fromTo(el.querySelector(".pre"), {{ opacity: 0 }}, {{ opacity: 1, duration: 0.15 }}, Math.max(c.t, c.hook - 0.35));
      tl.fromTo(el.querySelector(".hook"), {{ opacity: 0, scale: 0.8 }}, {{ opacity: 1, scale: 1, duration: 0.18, ease: "back.out(2)" }}, c.hook);
      tl.to(el.querySelector(".check"), {{ scale: 1, duration: 0.2, ease: "back.out(3)" }}, c.hook + 0.35);
      tl.set(el, {{ opacity: 0 }}, c.t1);
    }} else if (c.k === "chip") {{
      tl.fromTo(el, {{ opacity: 0, x: -30 }}, {{ opacity: 1, x: 0, duration: 0.18, ease: "power2.out" }}, c.t);
      tl.set(el, {{ opacity: 0 }}, c.t1);
    }} else if (c.k === "trend") {{
      tl.set(el, {{ opacity: 1 }}, c.t);
      tl.to(el.querySelector("path"), {{ strokeDashoffset: 0, duration: Math.min(1.2, c.t1 - c.t), ease: "power1.inOut" }}, c.t);
      tl.fromTo(el.querySelector(".tile"), {{ scale: 0.6, opacity: 0 }}, {{ scale: 1, opacity: 1, duration: 0.25, ease: "back.out(2)" }}, c.t + 0.1);
      tl.fromTo(el.querySelector(".under"), {{ opacity: 0 }}, {{ opacity: 1, duration: 0.2 }}, c.t + 0.3);
      tl.set(el, {{ opacity: 0 }}, c.t1);
    }} else if (c.k === "orb") {{
      tl.set(el, {{ opacity: 1 }}, c.t);
      tl.fromTo(el.querySelector(".ball"), {{ scale: 0.3, rotation: -40 }}, {{ scale: 1, rotation: 0, duration: 0.5, ease: "power3.out" }}, c.t);
      tl.fromTo(el.querySelector(".ball"), {{ rotation: 0 }}, {{ rotation: 25, duration: Math.max(0.1, c.t1 - c.t - 0.5), ease: "none" }}, c.t + 0.5);
      tl.fromTo(el.querySelector(".line"), {{ opacity: 0 }}, {{ opacity: 1, duration: 0.2 }}, c.t + 0.1);
      tl.fromTo(el.querySelector(".okey"), {{ opacity: 0, y: 20 }}, {{ opacity: 1, y: 0, duration: 0.3 }}, c.t + 0.25);
      for (let k = 0; k < c.n; k++) {{
        const oc = document.getElementById("oc" + c.g + "_" + k);
        tl.fromTo(oc, {{ x: 0, y: 0, opacity: 0, scale: 0.5 }}, {{ x: +oc.dataset.x, y: +oc.dataset.y, opacity: 1, scale: 1,
                   duration: 0.35, ease: "back.out(1.6)" }}, c.t + 0.45 + k * 0.09);
      }}
      tl.set(el, {{ opacity: 0 }}, c.t1);
    }} else if (c.k === "word") {{
      tl.set(el, {{ opacity: 1 }}, c.lab);
      tl.fromTo(el.querySelector(".lab"), {{ opacity: 0 }}, {{ opacity: 1, duration: 0.15 }}, c.lab);
      tl.fromTo(el.querySelector(".heavy"), {{ opacity: 0, scale: 1.35, filter: "blur(16px)" }}, {{ opacity: 1, scale: 1, filter: "blur(0px)", duration: 0.2, ease: "power3.out" }}, c.t);
      tl.set(el, {{ opacity: 0 }}, c.t1);
    }} else if (c.k === "cp") {{
      tl.set(el, {{ opacity: 1 }}, c.t);
      tl.set(el, {{ opacity: 0 }}, c.t1);
    }} else if (c.k === "cw") {{
      tl.set(el, {{ display: "inline-block" }}, c.t);
      tl.fromTo(el, {{ opacity: 0, y: 10 }}, {{ opacity: 1, y: 0, duration: 0.1 }}, c.t);
    }}
  }}
  tl.to({{}}, {{ duration: 0.01 }}, {dur} - 0.01);
  window.__timelines["main"] = tl;
}}
document.fonts.load('800 84px Inter').then(() => document.fonts.load('400 80px Script')).then(() => document.fonts.ready).then(build);
</script>
</body></html>
"""
    (wd / "index.html").write_text(page)
    print("wrote index.html", len(cues), "cues", dur, "s")


if __name__ == "__main__":
    main()

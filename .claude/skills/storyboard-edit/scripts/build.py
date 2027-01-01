"""Write index.html (HyperFrames) from assets/timing.json: every row of the storyboard becomes its on-screen pieces.

    python3 build.py <workdir>

Layers, back to front:
  bg.mp4 (graded) -> slider "before" copies -> checkerboard (cutout rows) -> words behind the head / magazine masthead
  -> person.webm (cut-out, only on rows that need it) -> zoom stacks and 3x3 walls -> cards (repo, icons, prompt,
  image, doc, grade panel, pip, magazine lines) -> captions
"""
import html
import json
import re
import subprocess
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from plan import describe  # noqa: E402

W, H = 1080, 1920
esc = html.escape


def chunks(words, rows):
    """Caption chunks of 1-3 words: break after punctuation, on a pause, and at row edges."""
    out = []
    for r in rows:
        if not r.get("captions", True):
            continue
        cur = []
        for i in range(r["from"], r["to"] + 1):
            cur.append(i)
            w = words[i]
            gap = words[i + 1]["s"] - w["e"] if i + 1 < len(words) else 9
            if len(cur) == 3 or re.search(r"[.,!?;:]$", w["w"]) or gap > 0.25 or i == r["to"]:
                out.append((cur, set(r.get("hl", []))))
                cur = []
    return out


def probe(p):
    try:
        return float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(p)],
                                    capture_output=True, text=True, check=True).stdout.strip())
    except Exception:
        return 0.0


def split2(text):
    if "\n" in text:
        return text.split("\n")[:2]
    if len(text) <= 13:
        return [text]
    ws = text.split()
    best = min(range(1, len(ws)), key=lambda k: abs(len(" ".join(ws[:k])) - len(" ".join(ws[k:]))), default=1)
    return [" ".join(ws[:best]), " ".join(ws[best:])]


GH = ('<svg viewBox="0 0 16 16" width="34" height="34"><path fill="#e6edf3" d="M8 0C3.58 0 0 3.58 0 8c0 3.54 2.29 6.53 5.47 7.59.4.07.55-.17.55-.38'
      ' 0-.19-.01-.82-.01-1.49-2.01.37-2.53-.49-2.69-.94-.09-.23-.48-.94-.82-1.13-.28-.15-.68-.52-.01-.53.63-.01 1.08.58 1.23.82.72 1.21 1.87.87'
      ' 2.33.66.07-.52.28-.87.51-1.07-1.78-.2-3.64-.89-3.64-3.95 0-.87.31-1.59.82-2.15-.08-.2-.36-1.02.08-2.12 0 0 .67-.21 2.2.82.64-.18 1.32-.27'
      ' 2-.27.68 0 1.36.09 2 .27 1.53-1.04 2.2-.82 2.2-.82.44 1.1.16 1.92.08 2.12.51.56.82 1.27.82 2.15 0 3.07-1.87 3.75-3.65 3.95.29.25.54.73.54'
      ' 1.48 0 1.07-.01 1.93-.01 2.2 0 .21.15.46.55.38A8.013 8.013 0 0016 8c0-4.42-3.58-8-8-8z"/></svg>')


def main():
    wd = Path(sys.argv[1])
    t = json.loads((wd / "assets" / "timing.json").read_text())
    repos = json.loads((wd / "assets" / "repos.json").read_text()) if (wd / "assets" / "repos.json").exists() else {}
    words, rows, dur = t["words"], t["rows"], t["duration"]
    L = {k: [] for k in ("before", "checker", "behind", "stack", "cards", "caps")}
    cues, vids = [], []
    uid = 0

    def nid(p):
        nonlocal uid
        uid += 1
        return f"{p}{uid}"

    def video(src, start, length, track):
        vid = nid("v")
        vids.append(vid)
        return (f'<video id="{vid}" class="fill" src="{src}" data-start="{start:.3f}" data-duration="{max(0.05, length):.3f}" '
                f'data-track-index="{track}" muted playsinline></video>')

    pip_starts = sorted(r["t0"] for r in rows for e in r["show"] if e["type"] == "pip")
    for r in rows:
        t0r, t1r = r["t0"], r["t1"]
        head = min(0.45, max(0.12, r.get("head_top", 0.22)))       # a bad mask read never puts the title below the face
        for e in r["show"]:
            ty = e["type"]
            t0 = words[e["at"]]["s"] if e.get("at") is not None else t0r
            t1 = min(dur, t0 + e["dur"]) if e.get("dur") else t1r
            i = nid("e")
            if ty == "behind":
                style = e.get("style", "solid")
                lines = split2(e["text"])
                colors = e.get("colors", [])
                spans = "".join(f'<div class="bl" style="color:{colors[k] if k < len(colors) else ""}">{esc(x)}</div>' for k, x in enumerate(lines))
                L["behind"].append(f'<div id="{i}" class="behind {style}" style="top:{(head + 0.05) * H:.0f}px">{spans}</div>')
                cues.append({"k": "behind", "id": i, "t0": t0, "t1": t1})
            elif ty == "cutout":
                L["checker"].append(f'<div id="{i}" class="checker"></div>')
                cues.append({"k": "fade", "id": i, "t0": t0, "t1": t1})
            elif ty == "magazine":
                L["behind"].append(f'<div id="{i}m" class="mast" style="top:{(head + 0.075) * H:.0f}px">{esc(e["masthead"])}</div>')
                issue = e.get("issue") or f'NO. 01 · {date.today().strftime("%B %Y").upper()} · EDITED BY CLAUDE'
                bars = "".join(f'<i style="width:{w}px"></i>' for w in (3, 1, 2, 1, 3, 1, 1, 2, 3, 1, 2, 1, 1, 3, 2, 1, 3, 1, 2, 1))
                L["cards"].append(
                    f'<div id="{i}" class="magfront"><div class="frame"></div>'
                    f'<div class="kicker">{esc(e.get("kicker", "ONE SENTENCE"))}</div><div class="cover">{esc(e.get("cover", ""))}</div>'
                    f'<div class="issue" style="top:{(head + 0.085) * H:.0f}px">{esc(issue)}</div>'
                    f'<div class="barcode"><div class="bars">{bars}</div><div class="bc">{esc(e.get("barcode", "NO. 01"))}</div></div></div>')
                cues.append({"k": "mag", "id": i, "t0": t0, "t1": t1})
            elif ty == "repo":
                d = repos.get(e["repo"], {"name": e["repo"], "desc": "", "stars": "", "forks": ""})
                o, n = d["name"].split("/", 1)
                L["cards"].append(
                    f'<div id="{i}" class="card repo">{GH}<div><div class="rn">{esc(o)} / <b>{esc(n)}</b> <span class="pub">Public</span></div>'
                    f'<div class="rd">{esc(d["desc"])}</div><div class="rs"><span>☆ Star <b>{d["stars"]}</b></span>'
                    f'<span>⑂ Fork <b>{d["forks"]}</b></span></div></div></div>')
                cues.append({"k": "drop", "id": i, "t0": t0, "t1": t1})
            elif ty == "icons":
                imgs = "".join(f'<div class="ic"><img src="{src}" />{"<div class=x></div>" if e.get("cross") else ""}</div>' for src in e["local"])
                lab = f'<div class="iclab">{esc(e["label"])}</div>' if e.get("label") else ""
                L["cards"].append(f'<div id="{i}" class="icons">{imgs}{lab}</div>')
                cues.append({"k": "icons", "id": i, "t0": t0, "t1": t1, "cross": bool(e.get("cross"))})
            elif ty == "prompt":
                L["cards"].append(f'<div id="{i}" class="card prompt"><div class="ptxt" id="{i}t"></div><div class="send" id="{i}s">↑</div></div>')
                cues.append({"k": "prompt", "id": i, "t0": t0, "t1": t1, "text": e["text"]})
            elif ty == "image":
                L["cards"].append(f'<div id="{i}" class="card shot"><img src="{e["local"][0]}" /></div>')
                cues.append({"k": "drop", "id": i, "t0": t0, "t1": t1})
            elif ty == "doc":
                trs = "".join(f'<tr><td>{x["n"]}</td><td>{words[x["from"]]["s"]:.1f}</td><td>{esc(x["says"][:90])}</td>'
                              f'<td>{esc("; ".join(describe(y) for y in x["show"])[:60] or "captions")}</td></tr>' for x in rows)
                L["cards"].append(
                    f'<div id="{i}" class="card doc"><div class="dtop">{esc(t.get("title", "Storyboard"))}</div>'
                    f'<div class="dmeta"><span>Status</span><em>In edit</em></div><h4>Storyboard</h4>'
                    f'<div class="dwin"><table id="{i}t"><tr><th>#</th><th>Time</th><th>Says</th><th>On screen</th></tr>{trs}</table></div></div>')
                cues.append({"k": "doc", "id": i, "t0": t0, "t1": t1})
            elif ty == "pip":
                later = [s for s in pip_starts if s > t0 + 0.01]
                until = later[0] if later else dur
                src = e["local"][0]
                length = min(probe(wd / src) or (until - t0), until - t0)
                L["cards"].append(f'<div id="{i}" class="pip">{video(src, t0, length, 5)}</div>')
                cues.append({"k": "pip", "id": i, "t0": t0, "t1": t1, "until": t0 + length})
            elif ty == "zoom":
                seg = f"assets/seg_{r['n']}.mp4"
                inner = "".join(f'<div id="{i}c{k}" class="zc">{video(seg, t0r, t1r - t0r, 6 + k)}</div>' for k in range(3))
                L["stack"].append(f'<div id="{i}" class="zoomwrap">{inner}</div>')
                cues.append({"k": "zoom", "id": i, "t0": t0r, "t1": t1r})
            elif ty == "wall":
                seg = f"assets/seg_{r['n']}.mp4"
                reels = (e.get("local") or [])[:8]
                tiles = []
                for k in range(9):
                    if k == 4:
                        tiles.append(f'<div class="tile mid" id="{i}t4">{video(seg, t0r, t1r - t0r, 9)}</div>')
                    else:
                        j = k if k < 4 else k - 1
                        inner = video(reels[j], t0r, min(4.0, t1r - t0r), 10 + j) if j < len(reels) else ""
                        tiles.append(f'<div class="tile" id="{i}t{k}">{inner}</div>')
                L["stack"].append(f'<div id="{i}" class="wall">{"".join(tiles)}</div>')
                cues.append({"k": "wall", "id": i, "t0": t0r, "t1": t1r})
        if r.get("grade") and r.get("slider"):
            i = nid("s")
            plain = video(f"assets/plain_{r['n']}.mp4", t0r, t1r - t0r, 4)
            L["before"].append(f'<div id="{i}" class="before">{plain}</div>')
            L["cards"].append(f'<div id="{i}l" class="sline"><div class="knob"></div></div>'
                              f'<div id="{i}a" class="tag tl">BEFORE</div><div id="{i}b" class="tag tr">AFTER</div>')
            cues.append({"k": "slider", "id": i, "t0": t0r, "t1": t1r})
        if r.get("grade") and r.get("panel"):
            i = nid("g")
            sl = "".join(f'<div class="srow"><span>{n}</span><div class="trk"><div class="dot" id="{i}{n[0]}"></div></div><b id="{i}{n[0]}v">0</b></div>'
                         for n in ("Highlights", "Blacks", "Saturation", "Vignette"))
            L["cards"].append(f'<div id="{i}" class="card panel"><div class="tc"><small>TONE CURVE</small>'
                              f'<svg viewBox="0 0 200 140"><path id="{i}p" d="M0 140 L200 0" stroke="#fff" stroke-width="2.5" fill="none"/></svg></div>'
                              f'<div class="sl"><small>BASIC</small>{sl}</div></div>')
            cues.append({"k": "panel", "id": i, "t0": t0r, "t1": t1r})

    for idx, hl in chunks(words, rows):
        i = nid("c")
        spans = " ".join(f'<span class="{"hl" if k in hl else ""}">{esc(words[k]["w"])}</span>' for k in idx)
        L["caps"].append(f'<div id="{i}" class="cap">{spans}</div>')
        nxt = words[idx[-1] + 1]["s"] if idx[-1] + 1 < len(words) else dur
        cues.append({"k": "cap", "id": i, "t0": words[idx[0]]["s"], "t1": min(nxt, words[idx[-1]]["e"] + 0.5)})

    css = f"""
@font-face {{ font-family: Inter; src: url("fonts/Inter.ttf"); font-weight: 100 900; }}
@font-face {{ font-family: Playfair; src: url("fonts/Playfair.ttf"); font-weight: 400 900; }}
@font-face {{ font-family: Serif; src: url("fonts/InstrumentSerif-Italic.ttf"); font-style: italic; }}
body {{ margin: 0; background: #000; }}
#root {{ position: relative; width: {W}px; height: {H}px; overflow: hidden; font-family: Inter, sans-serif; color: #fff; }}
.fill {{ position: absolute; inset: 0; width: 100%; height: 100%; object-fit: cover; }}
.layer {{ position: absolute; inset: 0; }}
.before {{ position: absolute; inset: 0; clip-path: inset(0 0 0 0%); opacity: 0; }}
.checker {{ position: absolute; inset: 0; opacity: 0; background: repeating-conic-gradient(#d9d9d9 0 25%, #fff 0 50%) 0 0 / 64px 64px; }}
.behind {{ position: absolute; left: 0; right: 0; transform: translateY(-100%); text-align: center; opacity: 0; line-height: .98; }}
.behind .bl {{ white-space: nowrap; font-weight: 500; letter-spacing: -0.01em; color: rgba(255,255,255,.94); text-shadow: 0 4px 30px rgba(0,0,0,.25); }}
.behind.outline .bl {{ font-weight: 900; color: transparent !important; -webkit-text-stroke: 3px rgba(255,255,255,.5); letter-spacing: .02em; }}
.behind.serif .bl {{ font-family: Playfair; font-weight: 700; }}
.mast {{ position: absolute; left: 0; right: 0; transform: translateY(-100%); text-align: center; font-family: Playfair; font-weight: 800;
        letter-spacing: -0.02em; line-height: .9; white-space: nowrap; opacity: 0; color: #f3efe6; }}
.magfront {{ position: absolute; inset: 0; opacity: 0; }}
.frame {{ position: absolute; inset: 38px; border: 2px solid rgba(243,239,230,.55); }}
.kicker {{ position: absolute; left: 80px; top: 120px; font-size: 22px; letter-spacing: .28em; color: rgba(243,239,230,.75); }}
.cover {{ position: absolute; left: 80px; top: 160px; width: 640px; font-family: Playfair; font-weight: 700; font-size: 54px; line-height: 1.05; }}
.issue {{ position: absolute; left: 0; right: 0; text-align: center; font-size: 22px; letter-spacing: .3em; color: rgba(243,239,230,.8); }}
.barcode {{ position: absolute; left: 80px; top: {0.66 * H:.0f}px; background: #fff; padding: 10px 12px 6px; border-radius: 4px; }}
.bars {{ display: flex; gap: 3px; height: 70px; }} .bars i {{ background: #111; display: block; }}
.bc {{ color: #111; font-size: 14px; letter-spacing: .2em; margin-top: 4px; }}
.zoomwrap {{ position: absolute; inset: 0; opacity: 0; }}
.zc {{ position: absolute; inset: 0; overflow: hidden; border-radius: 0; box-shadow: 0 30px 80px rgba(0,0,0,.6); }}
.wall {{ position: absolute; inset: 0; background: #0b0b0b; opacity: 0; }}
.tile {{ position: absolute; width: 346px; height: 626px; overflow: hidden; border-radius: 14px; background: #1a1a1a; }}
.card {{ position: absolute; left: 60px; right: 60px; opacity: 0; border-radius: 26px; box-shadow: 0 24px 70px rgba(0,0,0,.45); }}
.repo {{ top: 150px; background: #0d1117; border: 1.5px solid #30363d; padding: 28px 32px; display: flex; gap: 22px; align-items: flex-start; }}
.rn {{ font-size: 34px; color: #e6edf3; }} .rn b {{ font-weight: 700; }}
.pub {{ font-size: 20px; border: 1.5px solid #30363d; border-radius: 30px; padding: 2px 12px; color: #9198a1; vertical-align: middle; }}
.rd {{ font-size: 25px; color: #9198a1; margin: 12px 0 18px; line-height: 1.3; }}
.rs {{ display: flex; gap: 16px; font-size: 22px; color: #e6edf3; }} .rs span {{ border: 1.5px solid #30363d; border-radius: 10px; padding: 6px 14px; background: #21262d; }}
.icons {{ position: absolute; left: 0; right: 0; top: 150px; display: flex; justify-content: center; align-items: center; gap: 26px; opacity: 0; }}
.ic {{ position: relative; width: 150px; height: 150px; }} .ic img {{ width: 100%; height: 100%; object-fit: contain; filter: drop-shadow(0 10px 30px rgba(0,0,0,.4)); }}
.ic .x {{ position: absolute; left: -10px; right: -10px; top: 50%; height: 12px; background: #ff3b30; border-radius: 6px; transform: rotate(-35deg) scaleX(0); }}
.iclab {{ font-size: 96px; font-weight: 700; letter-spacing: -0.02em; text-shadow: 0 6px 30px rgba(0,0,0,.4); }}
.prompt {{ top: 160px; background: #262626; border: 1.5px solid #3a3a3a; padding: 30px 120px 30px 36px; min-height: 60px; }}
.ptxt {{ font-size: 34px; line-height: 1.35; color: #f2f2f2; }}
.send {{ position: absolute; right: 26px; bottom: 24px; width: 66px; height: 66px; border-radius: 18px; background: #d97757; color: #fff;
        font-size: 36px; display: flex; align-items: center; justify-content: center; font-weight: 700; }}
.shot {{ top: 70px; padding: 0; overflow: hidden; background: #111; }} .shot img {{ width: 100%; display: block; }}
.doc {{ top: 60px; background: #fff; color: #191919; padding: 30px 36px; height: 560px; overflow: hidden; }}
.dtop {{ font-size: 40px; font-weight: 700; }} .dmeta {{ font-size: 20px; color: #777; margin: 10px 0; display: flex; gap: 40px; }}
.dmeta em {{ font-style: normal; background: #fdecc8; color: #8a5a00; padding: 2px 10px; border-radius: 6px; }}
.doc h4 {{ font-size: 26px; margin: 18px 0 10px; }} .dwin {{ height: 380px; overflow: hidden; }}
.doc table {{ width: 100%; border-collapse: collapse; font-size: 19px; }}
.doc td, .doc th {{ border-bottom: 1px solid #eee; padding: 8px 6px; text-align: left; vertical-align: top; }} .doc th {{ color: #999; font-weight: 500; }}
.pip {{ position: absolute; left: 30px; top: 30px; width: 560px; height: 996px; border-radius: 34px; overflow: hidden; opacity: 0;
       transform-origin: 0 0; box-shadow: 0 30px 80px rgba(0,0,0,.5); }}
.sline {{ position: absolute; top: 0; bottom: 0; left: 0; width: 4px; background: #fff; opacity: 0; box-shadow: 0 0 20px rgba(0,0,0,.4); }}
.knob {{ position: absolute; top: 46%; left: -22px; width: 48px; height: 48px; border-radius: 50%; background: #fff; }}
.tag {{ position: absolute; top: 90px; font-size: 22px; letter-spacing: .3em; opacity: 0; color: rgba(255,255,255,.85); }}
.tl {{ left: 60px; }} .tr {{ right: 60px; }}
.panel {{ top: 80px; background: rgba(28,28,30,.94); border: 1.5px solid #3a3a3c; padding: 30px; display: flex; gap: 34px; }}
.panel small {{ font-size: 17px; letter-spacing: .2em; color: #8e8e93; display: block; margin-bottom: 12px; }}
.tc svg {{ width: 330px; height: 231px; background: #1c1c1e; border: 1px solid #3a3a3c; }}
.sl {{ flex: 1; }} .srow {{ display: flex; align-items: center; gap: 14px; font-size: 21px; margin: 16px 0; color: #d1d1d6; }}
.srow span {{ width: 130px; }} .srow b {{ width: 50px; text-align: right; font-weight: 500; }}
.trk {{ flex: 1; height: 4px; background: #48484a; border-radius: 2px; position: relative; }}
.dot {{ position: absolute; top: -9px; left: 50%; width: 22px; height: 22px; margin-left: -11px; border-radius: 50%; background: #fff; }}
.cap {{ position: absolute; left: 0; right: 0; top: {0.615 * H:.0f}px; text-align: center; font-size: 58px; font-weight: 700; opacity: 0;
       letter-spacing: -0.01em; text-shadow: 0 3px 14px rgba(0,0,0,.6), 0 1px 3px rgba(0,0,0,.5); }}
.cap .hl {{ background: #e5484d; border-radius: 10px; padding: 0 12px; text-shadow: none; }}
"""
    body = "\n".join([
        f'<video id="bg" class="fill" src="assets/bg.mp4" data-start="0" data-duration="{dur}" data-track-index="0" muted playsinline></video>',
        *L["before"], *L["checker"],
        f'<div class="layer">{"".join(L["behind"])}</div>',
        f'<video id="person" class="fill" src="assets/person.webm" data-start="0" data-duration="{dur}" data-track-index="1" muted playsinline></video>',
        *L["stack"], f'<div class="layer">{"".join(L["cards"])}</div>', f'<div class="layer">{"".join(L["caps"])}</div>'])
    page = f"""<!doctype html>
<html lang="en"><head><meta charset="UTF-8" />
<meta name="viewport" content="width={W}, height={H}" />
<title>storyboard edit</title>
<script src="https://cdn.jsdelivr.net/npm/gsap@3.14.2/dist/gsap.min.js"></script>
<style>{css}</style></head>
<body>
<div id="root" data-composition-id="main" data-start="0" data-width="{W}" data-height="{H}" data-duration="{dur}">
{body}
</div>
<script>
const CUES = {json.dumps(cues)};
const W = {W}, H = {H}, F = 1 / 30;
const $ = id => document.getElementById(id);
function fit(el, target, start) {{
  let fs = start; el.style.fontSize = fs + "px";
  for (const c of el.children.length ? el.children : [el]) {{
    const w = c.getBoundingClientRect().width;
    if (w > target) fs = Math.min(fs, Math.floor(fs * target / w));
  }}
  el.style.fontSize = fs + "px";
}}
function inOut(tl, id, c, from, to, out) {{
  tl.fromTo("#" + id, from, {{ ...to, duration: 0.3, ease: "power3.out" }}, c.t0);
  tl.to("#" + id, {{ ...out, duration: 0.22, ease: "power2.in" }}, Math.max(c.t0 + 0.35, c.t1 - 0.22));
}}
function build() {{
  document.querySelectorAll(".behind").forEach(el => fit(el, W * 0.9, el.classList.contains("outline") ? 330 : 170));
  document.querySelectorAll(".mast").forEach(el => fit(el, W * 0.92, 380));
  const tl = gsap.timeline({{ paused: true }});
  for (const c of CUES) {{
    const id = c.id;
    if (c.k === "cap") {{
      tl.fromTo("#" + id, {{ opacity: 0, scale: 0.94 }}, {{ opacity: 1, scale: 1, duration: 0.08, ease: "power2.out" }}, c.t0);
      tl.set("#" + id, {{ opacity: 0 }}, c.t1);
    }} else if (c.k === "behind") {{
      inOut(tl, id, c, {{ opacity: 0, y: 40, filter: "blur(10px)" }}, {{ opacity: 1, y: 0, filter: "blur(0px)" }}, {{ opacity: 0, filter: "blur(8px)" }});
    }} else if (c.k === "fade") {{
      inOut(tl, id, c, {{ opacity: 0 }}, {{ opacity: 1 }}, {{ opacity: 0 }});
    }} else if (c.k === "mag") {{
      inOut(tl, id + "m", c, {{ opacity: 0, y: 60 }}, {{ opacity: 1, y: 0 }}, {{ opacity: 0 }});
      inOut(tl, id, c, {{ opacity: 0 }}, {{ opacity: 1 }}, {{ opacity: 0 }});
    }} else if (c.k === "drop") {{
      inOut(tl, id, c, {{ opacity: 0, y: -70, scale: 0.96 }}, {{ opacity: 1, y: 0, scale: 1 }}, {{ opacity: 0, y: -40 }});
    }} else if (c.k === "icons") {{
      tl.set("#" + id, {{ opacity: 1 }}, c.t0);
      tl.fromTo("#" + id + " > *", {{ scale: 0, opacity: 0 }}, {{ scale: 1, opacity: 1, duration: 0.28, ease: "back.out(2)", stagger: 0.09 }}, c.t0);
      if (c.cross) tl.to("#" + id + " .x", {{ scaleX: 1, duration: 0.18, ease: "power2.out", stagger: 0.12 }}, c.t0 + 0.45);
      tl.to("#" + id, {{ opacity: 0, scale: 0.9, duration: 0.2 }}, Math.max(c.t0 + 0.6, c.t1 - 0.2));
    }} else if (c.k === "prompt") {{
      const el = $(id + "t"), txt = c.text, p = {{ v: 0 }};
      const typeDur = Math.min(1.6, Math.max(0.6, txt.length * 0.025));
      inOut(tl, id, c, {{ opacity: 0, y: -50 }}, {{ opacity: 1, y: 0 }}, {{ opacity: 0, y: -30 }});
      tl.to(p, {{ v: 1, duration: typeDur, ease: "none", onUpdate: () => {{
        const n = Math.round(p.v * txt.length); el.textContent = txt.slice(0, n) + (p.v < 1 ? "|" : ""); }} }}, c.t0 + 0.25);
      tl.fromTo("#" + id + "s", {{ scale: 1 }}, {{ scale: 0.82, duration: 0.08, yoyo: true, repeat: 1 }}, c.t0 + 0.3 + typeDur);
    }} else if (c.k === "doc") {{
      inOut(tl, id, c, {{ opacity: 0, y: -80 }}, {{ opacity: 1, y: 0 }}, {{ opacity: 0, y: -40 }});
      const tbl = $(id + "t"), over = Math.max(0, tbl.getBoundingClientRect().height - 380);
      tl.to(tbl, {{ y: -over, duration: Math.max(0.5, c.t1 - c.t0 - 0.9), ease: "none" }}, c.t0 + 0.5);
    }} else if (c.k === "pip") {{
      tl.fromTo("#" + id, {{ opacity: 0, scale: 0.9 }}, {{ opacity: 1, scale: 1, duration: 0.3, ease: "power3.out" }}, c.t0);
      tl.to("#" + id, {{ scale: 0.4, x: 0, y: 690, borderRadius: 50, duration: 0.4, ease: "power3.inOut" }}, Math.max(c.t0 + 0.4, c.t1 - 0.4));
      tl.set("#" + id, {{ opacity: 0 }}, c.until);
    }} else if (c.k === "zoom") {{
      const s = [0.62, 0.62 * 0.62, 0.62 * 0.62 * 0.62];
      tl.set("#" + id, {{ opacity: 1 }}, c.t0);
      s.forEach((v, k) => {{
        tl.fromTo("#" + id + "c" + k, {{ scale: k ? s[k - 1] : 1, borderRadius: 0, opacity: 0 }},
          {{ scale: v, borderRadius: 30, opacity: 1, duration: 0.4, ease: "power3.inOut" }}, c.t0 + k * 0.16);
      }});
      const tp = Math.max(c.t0 + 1.0, c.t1 - 0.6);
      tl.to("#" + id, {{ scale: 3.6, rotation: 24, filter: "blur(16px)", duration: 0.55, ease: "power3.in" }}, tp);
      tl.to("#" + id, {{ opacity: 0, duration: 0.12 }}, tp + 0.45);
    }} else if (c.k === "wall") {{
      const gap = 10, tw = 346, th = 626;
      for (let k = 0; k < 9; k++) {{
        const el = $(id + "t" + k);
        el.style.left = (gap + (k % 3) * (tw + gap)) + "px"; el.style.top = (gap + Math.floor(k / 3) * (th + gap)) + "px";
      }}
      tl.set("#" + id, {{ opacity: 1 }}, c.t0);
      tl.fromTo("#" + id + "t4", {{ scale: 3.12, borderRadius: 0 }}, {{ scale: 1, borderRadius: 14, duration: 0.4, ease: "power3.inOut" }}, c.t0);
      [0, 1, 2, 3, 5, 6, 7, 8].forEach((k, j) => tl.fromTo("#" + id + "t" + k, {{ opacity: 0, scale: 1.15 }},
        {{ opacity: 1, scale: 1, duration: 0.12, ease: "power2.out" }}, c.t0 + 0.42 + j * F));
      tl.set("#" + id, {{ opacity: 0 }}, c.t1);
    }} else if (c.k === "slider") {{
      const a = c.t0 + 0.25, d = Math.min(1.4, Math.max(0.6, c.t1 - c.t0 - 0.5));
      tl.set(["#" + id, "#" + id + "l", "#" + id + "a", "#" + id + "b"], {{ opacity: 1 }}, c.t0);
      tl.fromTo("#" + id, {{ clipPath: "inset(0 0 0 0%)" }}, {{ clipPath: "inset(0 0 0 100%)", duration: d, ease: "power2.inOut" }}, a);
      tl.fromTo("#" + id + "l", {{ x: 0 }}, {{ x: W, duration: d, ease: "power2.inOut" }}, a);
      tl.set(["#" + id, "#" + id + "l", "#" + id + "a", "#" + id + "b"], {{ opacity: 0 }}, a + d + 0.15);
    }} else if (c.k === "panel") {{
      inOut(tl, id, c, {{ opacity: 0, y: -60 }}, {{ opacity: 1, y: 0 }}, {{ opacity: 0, y: -30 }});
      const tgt = {{ H: -35, B: 12, S: -15, V: -40 }}, v = {{ H: 0, B: 0, S: 0, V: 0 }};
      const path = $(id + "p"), step = Math.max(0.35, (c.t1 - c.t0 - 0.6) / 4);
      const draw = () => {{
        for (const k in v) {{ $(id + k + "v").textContent = (v[k] > 0 ? "+" : "") + Math.round(v[k]); $(id + k).style.left = (50 + v[k]) + "%"; }}
        const b = 140 - v.B * 1.6, hi = v.H * 0.9;
        path.setAttribute("d", `M0 ${{b}} C 70 ${{b - 40}}, 120 ${{40 - hi * 0.3}}, 200 ${{-hi * 0.9}}`);
      }};
      ["H", "B", "S", "V"].forEach((k, j) => tl.to(v, {{ [k]: tgt[k], duration: step * 0.8, ease: "power2.inOut", onUpdate: draw }}, c.t0 + 0.3 + j * step));
    }}
  }}
  tl.to({{}}, {{ duration: 0.01 }}, {dur} - 0.01);
  window.__timelines["main"] = tl;
}}
Promise.all([document.fonts.load("700 50px Inter"), document.fonts.load("800 50px Playfair")]).then(() => document.fonts.ready).then(build);
</script>
</body></html>
"""
    (wd / "index.html").write_text(page)
    print("wrote index.html:", len(cues), "cues,", len(vids), "extra videos,", f"{dur:.1f} s")


if __name__ == "__main__":
    main()

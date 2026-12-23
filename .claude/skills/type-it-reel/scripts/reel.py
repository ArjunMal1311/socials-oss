#!/usr/bin/env python3
"""Build a "type it, get it" reel from reel.json: a phone types a command, the animation it makes fills the screen, and a
comment card closes it. Voice, effects and music come from ElevenLabs; every tap and cut follows the voice.

    python3 scripts/reel.py reel.json --sheet sheet.jpg            # look first (pays for the voice once, then it is cached)
    python3 scripts/reel.py reel.json --out reel.mp4               # the finished reel, 1080x1920, 60 fps, -14 LUFS
    python3 scripts/reel.py reel.json --out reel.mp4 --html reel.html

reel.json is described in SKILL.md; examples/three-styles.json is a full one. The scenes are the .js files made with the
paper-collage, flat-glow and storybook skills, which must sit next to this skill.
"""
import argparse
import json
import re
import shutil
import sys
import tempfile
from pathlib import Path

import render
import sound

SKILLS = render.SKILL.parent
KIT = {"paper": "paper-collage", "glow": "flat-glow", "paint": "storybook"}


def letters(s):
    return re.sub(r"[^a-z0-9]", "", s.lower())


def timeline(spec):
    """Turn the voice's word times into key taps, cuts and voice lines."""
    lines, segs, t = [], [], 0.0
    for s in spec["segments"]:
        _, w = sound.speak(s["say"], spec.get("voice"))
        first = 0.12
        lines.append({"at": t + first, "say": s["say"]})
        ands = [i for i, x in enumerate(w) if letters(x[0]) == "and"]
        if not ands or ands[-1] == 0:
            sys.exit(f"FAIL: \"{s['say']}\" must end like \"..., and you get this.\"; the typing stops at that \"and\"")
        cut = ands[-1]
        full = f"/{s['command']} {s['topic']}"
        # the command is typed while it is being said: split where the voice starts the topic
        want, got, split = letters(s["command"]), "", None
        for i, x in enumerate(w[:cut]):
            got += letters(x[0])
            if got.endswith(want):
                split = i + 1
                break
        if split is None:
            sys.exit(f"FAIL: the voice line never says the command \"{s['command']}\": \"{s['say']}\"")
        n1, n2 = len(s["command"]) + 1, len(full) - len(s["command"]) - 1
        a0, a1 = t + first + w[0][1] + 0.1, t + first + w[split - 1][2]
        b0, b1 = t + first + w[split][1] - 0.05, t + first + w[cut - 1][2] - 0.04
        keys = [a0 + (a1 - a0) * i / max(1, n1 - 1) for i in range(n1)] + [b0 + (b1 - b0) * i / max(1, n2 - 1) for i in range(n2)]
        send = b1 + 0.13
        grow = max(send + 0.32, t + first + w[-1][1] - 0.22)
        end = grow + s.get("show", 4.8)
        segs.append({**{k: s[k] for k in ("command", "topic", "desc", "label")}, "keys": [round(k, 3) for k in keys], "send": send, "grow": grow, "end": end, "show": s.get("show", 4.8)})
        t = end
    _, w = sound.speak(spec["close"], spec.get("voice"))
    lines.append({"at": t + 0.15, "say": spec["close"]})
    word = next((x for x in w if letters(x[0]) == letters(spec["keyword"])), None)
    if not word:
        sys.exit(f"FAIL: the closing line never says the keyword {spec['keyword']}")
    after = next((x for x in w if x[1] >= word[2]), word)
    end = {"at": t, "word": 0.15 + word[1] - 0.05, "send": 0.15 + after[1]}
    dur = round(t + 0.15 + w[-1][2] + spec.get("hold", 1.6), 2)
    return lines, {"segments": segs, "end": end, "duration": dur, "keyword": spec["keyword"], "handle": spec["handle"], "series": spec.get("series", spec["handle"]),
                   "offer": spec["offer"], "follow": spec.get("follow", "Follow for the next one"), "made": spec.get("made", "with Claude Code")}


def build(spec, base, R, audio=None):
    used, js = [], [(render.SKILL / "assets" / "base.js").read_text()]
    scenes = [(base / s["scene"]).resolve() for s in spec["segments"]]
    for f in scenes:
        if not f.exists():
            sys.exit(f"FAIL: scene not found: {f}")
        m = re.search(r"scene\('(\w+)'", f.read_text())
        if not m or m[1] not in KIT:
            sys.exit(f"FAIL: {f.name} is not a paper-collage, flat-glow or storybook scene")
        if m[1] not in used:
            used.append(m[1])
            js.append((SKILLS / KIT[m[1]] / "assets" / "kit.js").read_text())
    js += ["(()=>{" + f.read_text() + "\n})();" for f in scenes]
    js += [(render.SKILL / "assets" / "reel.js").read_text(), f"start(()=>reel({json.dumps(R)}));"]
    return render.page("reel", render.font_css(render.SKILL, *(SKILLS / KIT[k] for k in used)), "\n".join(js), audio)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("spec")
    ap.add_argument("--out")
    ap.add_argument("--html")
    ap.add_argument("--sheet")
    ap.add_argument("--voice", help="another ElevenLabs voice id (the reel is re-timed to it)")
    ap.add_argument("--fps", type=int, default=60)
    ap.add_argument("--jobs", type=int)
    ap.add_argument("--picture", help="reuse this silent video instead of rendering (only the sound changed)")
    ap.add_argument("--silent", help="write only the silent video here")
    a = ap.parse_args()
    spec, base = json.loads(Path(a.spec).read_text()), Path(a.spec).resolve().parent
    if a.voice:
        spec["voice"] = {**spec.get("voice", {}), "id": a.voice}
    lines, R = timeline(spec)
    print(f"  {len(R['segments'])} scenes, {R['duration']:.1f} s")
    with tempfile.TemporaryDirectory() as tmp:
        html = Path(tmp, "p.html")
        html.write_text(build(spec, base, R), encoding="utf-8")
        if a.sheet:
            ts = []
            for s in R["segments"]:
                ts += [s["keys"][3], s["keys"][-2], s["grow"] + .28, s["grow"] + 1.1, s["grow"] + s["show"] * .6, s["end"] - .05]
            ts += [R["end"]["at"] + x for x in (.2, .5, .9)] + [R["duration"] - .05]
            render.sheet(html, a.sheet, times=ts)
            print("sheet:", a.sheet)
        if a.silent:
            render.video(html, a.silent, a.fps, a.jobs, R["duration"])
            print("silent video:", a.silent)
        if not (a.out or a.html):
            return
        audio = Path(tmp, "a.mp3")
        sound.mix({**spec, "lines": lines}, render.info(html)["cues"], R["duration"], audio, base=base)
        if a.html:
            Path(a.html).write_text(build(spec, base, R, audio), encoding="utf-8")
            print("page:", a.html)
        if a.out:
            v = Path(a.picture) if a.picture else Path(tmp, "v.mp4")
            if not a.picture:
                render.video(html, v, a.fps, a.jobs, R["duration"])
            sound.mux(v, audio, a.out)
            shutil.copy(audio, Path(a.out).with_suffix(".mp3"))
            print(f"video: {a.out} ({R['duration']:.1f} s, 1080x1920, {a.fps} fps)")


if __name__ == "__main__":
    main()

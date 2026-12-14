"""Write index.html (HyperFrames) for a before/after wipe of the matched grade.

    python3 compare.py <workdir> <clip> [duration]

Your original clip and the graded one stacked; a white line sweeps across so the left is before and the right is after, then
it sweeps back; the reference sits pinned in the top corner with a small label.
"""
import json
import subprocess
import sys
from pathlib import Path

W, H = 1080, 1920


def main():
    wd, clip = Path(sys.argv[1]), Path(sys.argv[2])
    dur = float(sys.argv[3]) if len(sys.argv) > 3 else float(subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(clip)], capture_output=True, text=True).stdout)
    dur = round(dur, 3)
    (wd / "assets").mkdir(exist_ok=True)
    subprocess.run(["cp", str(clip), str(wd / "assets" / "before.mp4")], check=True)
    subprocess.run(["cp", str(wd / "graded.mp4"), str(wd / "assets" / "after.mp4")], check=True)
    subprocess.run(["cp", str(wd / "ref.jpg"), str(wd / "assets" / "ref.jpg")], check=True)
    keys = json.dumps([[0.0, 100], [0.6, 100], [1.6, 50], [dur * 0.45, 50], [dur * 0.45 + 0.8, 0], [dur * 0.7, 0], [dur * 0.7 + 0.8, 50], [dur, 50]])
    page = f"""<!doctype html>
<html lang="en"><head><meta charset="UTF-8" />
<meta name="viewport" content="width={W}, height={H}" />
<title>grade match compare</title>
<script src="https://cdn.jsdelivr.net/npm/gsap@3.14.2/dist/gsap.min.js"></script>
<style>
@font-face {{ font-family: "Inter"; src: url("fonts/Inter.ttf") format("truetype"); font-weight: 100 900; }}
body {{ margin: 0; background: #000; }}
#root {{ position: relative; width: 100%; height: 100%; overflow: hidden; background: #000; font-family: Inter, sans-serif; color: #fff; }}
.v {{ position: absolute; inset: 0; width: 100%; height: 100%; object-fit: cover; }}
#after {{ clip-path: inset(0 0 0 100%); }}
#line {{ position: absolute; top: 0; bottom: 0; width: 6px; margin-left: -3px; left: 100%; background: #fff; box-shadow: 0 0 20px rgba(0,0,0,.5); }}
.tag {{ position: absolute; top: 1700px; padding: 10px 22px; border-radius: 30px; background: rgba(0,0,0,.55); font-size: 32px; font-weight: 700; letter-spacing: .08em; }}
#ref {{ position: absolute; left: 50px; top: 90px; width: 250px; height: 444px; border-radius: 18px; overflow: hidden; border: 5px solid #fff;
  box-shadow: 0 20px 40px rgba(0,0,0,.5); transform: rotate(-3deg); }}
#ref img {{ width: 100%; height: 100%; object-fit: cover; }}
#ref b {{ position: absolute; left: 0; right: 0; bottom: 0; padding: 8px; background: #fff; color: #111; font-size: 24px; font-weight: 800; text-align: center; letter-spacing: .1em; }}
</style></head>
<body>
<div id="root" data-composition-id="main" data-start="0" data-width="{W}" data-height="{H}" data-duration="{dur}">
  <video id="before" class="v" src="assets/before.mp4" data-start="0" data-duration="{dur}" data-track-index="0" muted playsinline></video>
  <video id="after" class="v" src="assets/after.mp4" data-start="0" data-duration="{dur}" data-track-index="1" muted playsinline></video>
  <div id="line"></div>
  <div class="tag" style="left:60px">BEFORE</div><div class="tag" style="right:60px">AFTER</div>
  <div id="ref"><img src="assets/ref.jpg" /><b>REFERENCE</b></div>
</div>
<script>
const KEYS = {keys};
function build() {{
  const tl = gsap.timeline({{ paused: true }});
  const st = {{ p: 100 }};
  const draw = () => {{ document.getElementById("after").style.clipPath = `inset(0 0 0 ${{st.p}}%)`; document.getElementById("line").style.left = st.p + "%"; }};
  for (let k = 1; k < KEYS.length; k++)
    tl.fromTo(st, {{ p: KEYS[k - 1][1] }}, {{ p: KEYS[k][1], duration: KEYS[k][0] - KEYS[k - 1][0], ease: "power2.inOut", onUpdate: draw, immediateRender: false }}, KEYS[k - 1][0]);
  tl.fromTo("#ref", {{ opacity: 0, y: -30 }}, {{ opacity: 1, y: 0, duration: 0.3, immediateRender: false }}, 0.2);
  tl.to({{}}, {{ duration: 0.01 }}, {dur} - 0.01);
  window.__timelines["main"] = tl;
  draw();
}}
document.fonts.ready.then(build);
</script>
</body></html>
"""
    (wd / "index.html").write_text(page)
    (wd / "fonts").mkdir(exist_ok=True)
    subprocess.run(f"cp '{Path(__file__).resolve().parent.parent}'/fonts/*.ttf '{wd}/fonts/'", shell=True, check=True)
    print("wrote index.html", dur, "s")


if __name__ == "__main__":
    main()

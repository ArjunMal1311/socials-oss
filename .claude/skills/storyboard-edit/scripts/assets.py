"""Fetch and copy everything the storyboard points at, into <workdir>/assets/.

    python -I assets.py <workdir>

- repo   -> GitHub API (no key needed): description, stars, forks -> assets/repos.json
- wall   -> each reel (a URL or a local file) -> assets/reels/<row>_<k>.mp4, 4 s, 360x640.
            URLs are downloaded with yt-dlp (Instagram, TikTok, YouTube, most sites). Public posts only.
- icons / image / pip -> copied into assets/ so HyperFrames can serve them.
Paths in storyboard.json are rewritten to the copies.
"""
import json
import shutil
import subprocess
import sys
import tempfile
import urllib.request
from pathlib import Path


def short(n):
    return f"{n / 1000:.1f}k".replace(".0k", "k") if n >= 1000 else str(n)


def repo_info(name):
    req = urllib.request.Request(f"https://api.github.com/repos/{name}", headers={"User-Agent": "storyboard-edit"})
    with urllib.request.urlopen(req, timeout=20) as r:
        d = json.load(r)
    return {"name": d["full_name"], "desc": d.get("description") or "", "stars": short(d["stargazers_count"]),
            "forks": short(d["forks_count"])}


def clip_916(src, dst, seconds=4.0, w=360, h=640):
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(src), "-t", str(seconds), "-an",
                    "-vf", f"scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h},fps=30",
                    "-c:v", "libx264", "-crf", "20", "-preset", "fast", "-g", "30", "-pix_fmt", "yuv420p", str(dst)], check=True)


def fetch(url_or_path, tmp):
    p = Path(url_or_path).expanduser()
    if p.exists():
        return p
    out = Path(tmp) / "dl.%(ext)s"
    subprocess.run([sys.executable, "-m", "yt_dlp", "-q", "--no-playlist", "-f", "mp4/best", "-o", str(out), url_or_path], check=True)
    return next(Path(tmp).glob("dl.*"))


def main():
    wd = Path(sys.argv[1])
    a = wd / "assets"
    (a / "reels").mkdir(parents=True, exist_ok=True)
    sb = json.loads((wd / "storyboard.json").read_text())
    repos = {}
    for r in sb["rows"]:
        for k, e in enumerate(r["show"]):
            t = e["type"]
            if t == "repo" and e["repo"] not in repos:
                repos[e["repo"]] = repo_info(e["repo"])
                print("repo", e["repo"], repos[e["repo"]]["stars"], "stars")
            elif t == "wall":
                local = []
                for j, src in enumerate(e.get("reels", [])):
                    dst = a / "reels" / f"{r['n']}_{j}.mp4"
                    if not dst.exists():
                        with tempfile.TemporaryDirectory() as tmp:
                            clip_916(fetch(src, tmp), dst)
                    local.append(f"assets/reels/{dst.name}")
                    print("reel", dst.name)
                e["local"] = local
            elif t in ("icons", "image", "pip"):
                files = e["files"] if t == "icons" else [e["file"]]
                copied = []
                for f in files:
                    p = Path(f).expanduser()
                    if not p.is_absolute():
                        p = (wd / p) if (wd / p).exists() else p.resolve()
                    dst = a / f"{t}_{r['n']}_{k}_{p.name}"
                    if t == "pip":
                        dst = dst.with_suffix(".mp4")
                        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(p), "-an", "-vf", "fps=30", "-c:v", "libx264",
                                        "-crf", "18", "-preset", "fast", "-g", "30", "-pix_fmt", "yuv420p", str(dst)], check=True)
                    elif p.resolve() != dst.resolve():
                        shutil.copy(p, dst)
                    copied.append(f"assets/{dst.name}")
                e["local"] = copied
    (a / "repos.json").write_text(json.dumps(repos, indent=1))
    (wd / "storyboard.json").write_text(json.dumps(sb, indent=1))
    print("assets ready")


if __name__ == "__main__":
    main()

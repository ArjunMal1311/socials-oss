"""Topic format scan: for one topic, find the reels other creators in the niche made about it, then classify how each
one is framed (full face, half face over content, full-screen content, face bubble, motion graphics, b-roll), so the
next video can use a framing the topic's winners use and our recent reels did not.

  python -m socials.pipeline.research.topic_scan --profile <slug> --topic "claude code skills" \
      --query "claude code skills" --query "claude skills instagram" [--top 12] [--min-plays 20000]

Cost: one Apify search per --query (about $0.10 each) and one model vision call per reel. Writes
`reports/reels/<profile>/topic-scan-<slug>-<date>.{md,json}` and the work files under `tmp/topic-scan/<slug>/`.
Public plays only: "worked" means plays over the creator's followers, not retention or follows.
"""
import argparse
import json
import os
import re
import statistics
import subprocess
from collections import defaultdict
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from socials.ai.client import AIRequestBuilder
from socials.apify import apify_runs as ar
from socials.utils.logger_util import _log as log
from socials.utils.paths import get_project_root

SEARCH_ACTOR = "patient_discovery/instagram-search-reels"
SEARCH_PAGES = 2
MAX_AGE_DAYS = 120
FRAMES = 6
LAYOUTS = {
    "full_face": "the face fills the frame the whole time; only captions or small stickers on top",
    "split_face_content": "stacked: content (screen, page, card) on one half, face on the other half",
    "face_bubble": "content fills the frame, the face is a small circle or corner window",
    "full_screen_content": "screen recording, web page, terminal or app fills the frame, no face",
    "motion_graphics": "designed animated scenes, cards, text, 3D objects, no real footage and no face",
    "broll_voiceover": "real footage, stock clips, screenshots or images with a voiceover, no face",
    "mixed": "the layout changes between the shot types above during the reel",
}
PROMPT = f"""This image is a contact sheet of {FRAMES} frames, in time order (left to right, top to bottom), from one Instagram reel.
Classify how the reel is framed. Pick exactly one `layout` from this list:
{json.dumps(LAYOUTS, indent=1)}
Also report: `face_visible_frames` (how many of the {FRAMES} frames show a person's face, 0 to {FRAMES}), `frame0` (what is in the first frame
in 12 words or fewer), `captions` (where they sit and how many words at a time, 12 words or fewer), `visual_per_line` (what the picture is while
the person talks, 15 words or fewer).
Answer with one JSON object and nothing else: {{"layout": "...", "face_visible_frames": 0, "frame0": "...", "captions": "...", "visual_per_line": "..."}}"""


def slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")[:40] or "topic"


def search(query: str) -> List[Dict[str, Any]]:
    """One reel search on Apify. Started as a normal run (not run-sync) so its cost is reported."""
    try:
        run = ar.start_run(SEARCH_ACTOR, {"query": query, "maxPages": SEARCH_PAGES})
        run = ar.wait_for_run(run["id"], 300, poll_s=5)
        if run.get("status") != "SUCCEEDED":
            log(f"[topic_scan] search {query!r} ended {run.get('status')}", True, is_error=True)
            return []
        items = ar._request("GET", f"/datasets/{run['defaultDatasetId']}/items",
                            params={"format": "json", "clean": "true"}, timeout=300, pin_for=run["defaultDatasetId"])
        return items if isinstance(items, list) else []
    except Exception as e:
        log(f"[topic_scan] search {query!r} failed: {e}", True, is_error=True)
        return []


def normalize(item: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    versions = item.get("video_versions") or []
    code = item.get("code")
    if not code or not versions or not versions[0].get("url"):
        return None
    user = item.get("user") or {}
    posted = datetime.fromtimestamp(item["taken_at"], tz=timezone.utc) if item.get("taken_at") else None
    caption = (item.get("caption") or {}).get("text") or ""
    return {
        "code": code, "user": user.get("username"), "followers": user.get("follower_count"),
        "plays": item.get("play_count") or item.get("ig_play_count") or 0, "likes": item.get("like_count"),
        "comments": item.get("comment_count"), "shares": item.get("share_count"),
        "posted": posted.isoformat() if posted else None, "caption": caption[:160].replace("\n", " "),
        "full_caption": caption,
        "video_url": versions[0]["url"],
    }


def build_pool(queries: List[str], min_plays: int) -> List[Dict[str, Any]]:
    pool: Dict[str, Dict[str, Any]] = {}
    now = datetime.now(timezone.utc)
    for q in queries:
        for item in search(q):
            row = normalize(item)
            if not row or row["plays"] < min_plays:
                continue
            if row["posted"] and (now - datetime.fromisoformat(row["posted"])).days > MAX_AGE_DAYS:
                continue
            pool[row["code"]] = row
    return sorted(pool.values(), key=lambda r: -r["plays"])


def contact_sheet(video_url: str, code: str, work: str) -> Optional[str]:
    mp4, sheet = os.path.join(work, f"{code}.mp4"), os.path.join(work, f"{code}.jpg")
    if os.path.exists(sheet):
        return sheet
    subprocess.run(["curl", "-sL", "-o", mp4, video_url], check=False)
    probe = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", mp4],
                           capture_output=True, text=True).stdout.strip()
    try:
        dur = float(probe)
    except ValueError:
        return None
    # ~FRAMES frames spread over the reel, tiled 3x2; first frame is at 0.1 s so frame 0 is what a viewer sees.
    fps = max(FRAMES / max(dur, 1.0), 0.05)
    vf = f"fps={fps:.4f},scale=270:-2,tile=3x2"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", "0.1", "-i", mp4, "-vf", vf, "-frames:v", "1", sheet], check=False)
    return sheet if os.path.exists(sheet) else None


def classify(sheet: str) -> Optional[Dict[str, Any]]:
    text, _ = AIRequestBuilder().with_prompt(PROMPT).with_media(sheet).build()
    match = re.search(r"\{.*\}", text or "", re.S)
    if not match:
        return None
    try:
        out = json.loads(match.group(0))
    except json.JSONDecodeError:
        return None
    return out if out.get("layout") in LAYOUTS else None


# reels.jsonl `style` values (reel_styles.py) in this scan's layout names; unknown values stay as typed.
OUR_STYLE_TO_LAYOUT = {
    "talking_head_plus_screen": "split_face_content", "screen_recording": "full_screen_content",
    "talking_head": "full_face", "motion_graphics": "motion_graphics",
}


def our_recent_styles(profile: str, n: int = 8) -> List[str]:
    path = os.path.join(get_project_root(), "reports", "reels", profile, "reels.jsonl")
    if not os.path.exists(path):
        return []
    styles = []
    for line in open(path, encoding="utf-8"):
        try:
            row = json.loads(line)
        except json.JSONDecodeError:
            continue
        if row.get("layout") or row.get("style"):
            raw = row.get("layout") or row.get("style")
            styles.append(OUR_STYLE_TO_LAYOUT.get(raw, raw))
    return styles[-n:]


def multiple(row: Dict[str, Any]) -> Optional[float]:
    return round(row["plays"] / row["followers"], 1) if row.get("followers") else None


def report(topic: str, rows: List[Dict[str, Any]], ours: List[str]) -> str:
    by_layout: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    for r in rows:
        by_layout[r["layout"]].append(r)
    out = [f"# Topic format scan: {topic} ({datetime.now().date()})",
           f"{len(rows)} reels classified from a search pool; public plays only, plays move daily.", "",
           "## Layout mix", "| layout | reels | median plays | median x followers | best |", "|---|---|---|---|---|"]
    for layout, items in sorted(by_layout.items(), key=lambda kv: -len(kv[1])):
        mults = [m for m in (multiple(i) for i in items) if m is not None]
        best = max(items, key=lambda i: i["plays"])
        out.append(f"| {layout} | {len(items)} | {int(statistics.median(i['plays'] for i in items)):,} | "
                   f"{statistics.median(mults) if mults else '-'} | {best['user']} {best['plays']:,} |")
    out += ["", f"Our recent layouts (reels.jsonl): {', '.join(ours) if ours else 'not recorded'}", "",
            "## Reels", "| code | creator | plays | x fol | layout | frame 0 | captions | visual per line |",
            "|---|---|---|---|---|---|---|---|"]
    for r in rows:
        out.append(f"| {r['code']} | {r['user']} | {r['plays']:,} | {multiple(r) or '-'} | {r['layout']} | "
                   f"{r.get('frame0', '')} | {r.get('captions', '')} | {r.get('visual_per_line', '')} |")
    def median_multiple(layout: str) -> float:
        mults = [m for m in (multiple(i) for i in by_layout[layout]) if m is not None]
        return statistics.median(mults) if mults else 0.0

    unused = sorted((l for l in by_layout if l not in set(ours)), key=lambda l: -median_multiple(l))
    out += ["", "## Pick for the next video",
            "Layouts the topic's reels use that our last reels did not, best median plays-over-followers first: " +
            (", ".join(f"{l} (n={len(by_layout[l])})" for l in unused) or "none: we have used every one seen") +
            ". A layout with n under 3 is a hint. The classifier reads a 6-frame contact sheet, so open the sheets in "
            "`tmp/topic-scan/<topic>/` for any reel you copy."]
    return "\n".join(out) + "\n"


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--profile", required=True)
    ap.add_argument("--topic", required=True)
    ap.add_argument("--query", action="append", required=True, help="search text; repeat for several")
    ap.add_argument("--top", type=int, default=12)
    ap.add_argument("--min-plays", type=int, default=20000)
    a = ap.parse_args()

    root = get_project_root()
    work = os.path.join(root, "tmp", "topic-scan", slug(a.topic))
    os.makedirs(work, exist_ok=True)
    pool = build_pool(a.query, a.min_plays)
    log(f"[topic_scan] {len(pool)} reels in the pool for {a.topic!r}", True)
    rows = []
    for r in pool[: a.top]:
        sheet = contact_sheet(r["video_url"], r["code"], work)
        verdict = classify(sheet) if sheet else None
        if verdict:
            rows.append({**{k: v for k, v in r.items() if k not in ("video_url", "full_caption")}, **verdict})
        else:
            log(f"[topic_scan] {r['code']} not classified", True)
    if not rows:
        raise SystemExit("no reel could be classified (empty search, download failure or model error)")
    base = os.path.join(root, "reports", "reels", a.profile, f"topic-scan-{slug(a.topic)}-{datetime.now().date()}")
    with open(base + ".json", "w", encoding="utf-8") as f:
        json.dump(rows, f, indent=1)
    with open(base + ".md", "w", encoding="utf-8") as f:
        f.write(report(a.topic, rows, our_recent_styles(a.profile)))
    print(base + ".md")


if __name__ == "__main__":
    main()

"""Post finished reels to your own Instagram account through Instagram's official API.

    socials instagram <profile> publish check                    the account, posts left today, and what is waiting
    socials instagram <profile> publish run [--name N] [--yes]   post what is READY (without --yes: only list it)
    socials instagram <profile> publish test <file.mp4>          upload a file to prove the token works; never posted
    socials instagram <profile> publish mark <name> <reel_url>   record a reel you posted by hand
    socials instagram <profile> publish autodm [--activate]      comment-keyword DMs (see autodm.py)

A reel is `reports/publish/<profile>/<name>.mp4` with `<name>.post.json` next to it:

    {"post_as": "trial", "caption": "...", "label": "pasta-swap",
     "idea": "<idea id>", "style": "talking_head", "keyword": "PASTA", "link": "https://..."}

`post_as` is "main" (your followers see it), "trial" (non-followers only, you share it to everyone later) or "trial_auto"
(Instagram shares it by itself if it does well). It is never guessed. <name>.publishing.json and <name>.posted.json stop
a reel from being posted twice. An agent must never use --yes without the user's yes to that exact post.
"""
import argparse
import contextlib
import glob
import os
import sys
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from socials.reels.publish import graph_publish as ig
from socials.reels.publish import quick_tunnel
from socials.utils.json_io import load_json, save_json
from socials.utils.paths import get_project_root

POST = ".post.json"
PUBLISHING = ".publishing.json"
POSTED = ".posted.json"
CAPTION_MAX = 2200
POST_AS = {"main": None, "trial": "MANUAL", "trial_auto": "SS_PERFORMANCE"}   # what Instagram calls each one


def folder(profile: str) -> str:
    """One folder per profile, so one account can never post another account's reel."""
    root = os.environ.get("PUBLISH_DIR") or os.path.join(get_project_root(), "reports", "publish")
    return os.path.join(root, profile)


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _write(path: str, data: Dict[str, Any]) -> None:
    save_json(path + ".tmp", data)
    os.replace(path + ".tmp", path)


def pack_problems(pack: Any) -> List[str]:
    """What stops this .post.json from being posted."""
    if not isinstance(pack, dict):
        return ["its .post.json is not readable"]
    out = []
    caption = str(pack.get("caption") or "").strip()
    if not caption:
        out.append("no caption")
    elif len(caption) > CAPTION_MAX:
        out.append(f"caption is {len(caption)} characters (max {CAPTION_MAX})")
    if not str(pack.get("label") or "").strip():
        out.append("no label")
    if pack.get("post_as") not in POST_AS:
        out.append(f'set "post_as" to one of: {", ".join(POST_AS)}')
    return out


def find_renders(profile: str) -> List[Dict[str, Any]]:
    """Every mp4 in the profile's folder with its pack, state and problems, oldest first."""
    rows = []
    for video in glob.glob(os.path.join(glob.escape(folder(profile)), "*.mp4")):
        base = video[:-4]
        has_pack, posted = os.path.exists(base + POST), os.path.exists(base + POSTED)
        pack = load_json(base + POST) if has_pack else None
        rows.append({"name": os.path.basename(base), "video": video, "base": base, "pack": pack, "has_pack": has_pack,
                     "posted": posted, "publishing": load_json(base + PUBLISHING), "mtime": os.path.getmtime(video),
                     "problems": [] if posted else pack_problems(pack) if has_pack else ["no .post.json"]})
    return sorted(rows, key=lambda r: r["mtime"])


def _log_reel(profile: str, pack: Dict[str, Any], url: str) -> None:
    """Add the posted reel to the tracking log."""
    from socials.reels.tracking import tracking
    argv = [profile, "add", url, "--label", pack["label"], "--posted-on", datetime.now().date().isoformat()]
    if pack.get("idea"):
        argv += ["--idea", str(pack["idea"])]
    if pack.get("style"):
        argv += ["--style", str(pack["style"])]
    try:
        failed = tracking.main(argv)
    except Exception as e:
        failed = f"{type(e).__name__}: {e}"
    if failed:
        print(f"  posted, but not added to the tracking log ({failed}). Add it: socials utils {profile} tracking add {url}")


def _finish(auth: Dict[str, str], profile: str, row: Dict[str, Any], container_id: str, media_id: Optional[str]) -> Dict[str, Any]:
    """Write <name>.posted.json first, then read the link and log the reel. Returns the posted record."""
    pack = row["pack"]
    posted = {"media_id": media_id, "container_id": container_id, "post_as": pack["post_as"], "published_at": _now(),
              "username": auth.get("username"), "label": pack["label"], "idea": pack.get("idea")}
    _write(row["base"] + POSTED, posted)
    if os.path.exists(row["base"] + PUBLISHING):
        os.remove(row["base"] + PUBLISHING)
    if media_id:
        try:
            info = ig.media_info(auth, media_id)
            posted.update(permalink=info.get("permalink"), shortcode=info.get("shortcode"))
            _write(row["base"] + POSTED, posted)
        except ig.GraphError as e:
            print(f"  posted, but its link could not be read: {e}")
    if posted.get("permalink"):
        _log_reel(profile, pack, posted["permalink"])
    return posted


def publish_one(auth: Dict[str, str], profile: str, row: Dict[str, Any], video_url: Optional[str] = None) -> Dict[str, Any]:
    """Publish one reel. An upload left over from an interrupted run is finished or marked, never posted a second time."""
    pack, pending = row["pack"], row["publishing"]
    if pending and pending.get("post_as") == pack["post_as"] and pending.get("caption") == pack["caption"].strip():
        code = ig.container_status(auth, pending["container_id"]).get("status_code")
        if code == "PUBLISHED":
            print(f"  {row['name']}: an earlier run already posted it; marking it, not posting again")
            return _finish(auth, profile, row, pending["container_id"], None)
        if code == "FINISHED":
            print(f"  {row['name']}: finishing the earlier upload")
            return _finish(auth, profile, row, pending["container_id"], ig.publish_container(auth, pending["container_id"]))
        print(f"  {row['name']}: the earlier upload is {code}; starting over")
    elif pending and ig.container_status(auth, pending["container_id"]).get("status_code") == "PUBLISHED":
        raise ig.GraphError("an earlier run already posted this reel, and its .post.json changed since. "
                            "Record it with `publish mark`")
    caption = pack["caption"].strip()
    container = ig.create_reel_container(auth, caption, POST_AS[pack["post_as"]], pack.get("thumb_offset_ms"), video_url)
    _write(row["base"] + PUBLISHING, {"container_id": container["id"], "created_at": _now(), "post_as": pack["post_as"],
                                      "caption": caption})
    if not video_url:
        ig.upload_file(auth, container["uri"], row["video"])
    st = ig.wait_finished(auth, container["id"])
    if st.get("status_code") != "FINISHED":
        raise ig.GraphError(f"Instagram could not process the video: {st.get('status_code')} {st.get('status') or ''}")
    return _finish(auth, profile, row, container["id"], ig.publish_container(auth, container["id"]))


def _describe(row: Dict[str, Any]) -> str:
    where = {"main": "main feed", "trial": "trial reel", "trial_auto": "trial reel, shared by Instagram if it does well"}
    if row["problems"]:
        return f"  {row['name']}  not ready: " + "; ".join(row["problems"])
    caption = " ".join(row["pack"]["caption"].split())
    return f"  {row['name']}  READY as {where[row['pack']['post_as']]}: {caption[:100]}"


def _sign_in(profile: str) -> Dict[str, str]:
    auth = ig.load_token(profile)
    me = ig.whoami(auth)
    left = ig.quota_left(auth)
    print(f"@{me['username']} ({me.get('account_type')}): {left} posts left in 24 h")
    return {**auth, "username": me["username"], "left": left}


def cmd_check(profile: str) -> int:
    _sign_in(profile)
    waiting = [r for r in find_renders(profile) if not r["posted"]]
    print("\n".join(_describe(r) for r in waiting) or f"Nothing waiting in {folder(profile)}")
    return 0


def cmd_run(profile: str, names: Optional[List[str]], limit: int, yes: bool, resumable: bool) -> int:
    """Post up to `limit` ready reels, or only list them without `yes`. Exit 1 if any failed."""
    waiting = [r for r in find_renders(profile) if not r["posted"] and (not names or r["name"] in names)]
    missing = sorted(set(names or []) - {r["name"] for r in waiting})
    if missing:
        print(f"Not waiting to be posted: {', '.join(missing)}")
        return 1
    print("\n".join(_describe(r) for r in waiting) or f"Nothing waiting in {folder(profile)}")
    ready = [r for r in waiting if not r["problems"]][:limit]
    if not ready:
        return 0
    if not yes:
        print(f"Nothing posted. Add --yes to post {len(ready)}: {', '.join(r['name'] for r in ready)}")
        return 0
    auth = _sign_in(profile)
    if auth["left"] < len(ready):
        print(f"Only {auth['left']} posts left in Instagram's 24 h limit; the rest wait.")
        ready = ready[:auth["left"]]
        if not ready:
            return 1
    failed = 0
    with contextlib.nullcontext({}) if resumable else quick_tunnel.serve([r["video"] for r in ready]) as urls:
        for row in ready:
            print(f"Posting {row['name']} as {row['pack']['post_as']}...")
            try:
                posted = publish_one(auth, profile, row, urls.get(row["video"]))
                print(f"  posted: {posted.get('permalink') or posted.get('media_id') or 'see the app for the link'}")
            except ig.GraphError as e:   # a refused trial is never retried as a normal post
                failed += 1
                print(f"  FAILED {row['name']}: {e}")
    return 1 if failed else 0


def cmd_test(profile: str, video: str) -> int:
    """Upload a file as a trial that is never published, to prove the token and the account accept it."""
    auth = _sign_in(profile)
    container = ig.create_reel_container(auth, "upload test, not published", "MANUAL")
    ig.upload_file(auth, container["uri"], video)
    print("Uploaded; waiting for Instagram to process it. It will NOT be posted.")
    st = ig.wait_finished(auth, container["id"])
    ok = st.get("status_code") == "FINISHED"
    print("PASS: this token can post trial reels." if ok else f"FAIL: {st.get('status_code')} {st.get('status') or ''}")
    return 0 if ok else 1


def cmd_mark(profile: str, name: str, url: str) -> int:
    row = next((r for r in find_renders(profile) if r["name"] == name), None)
    if not row:
        print(f"No {name}.mp4 in {folder(profile)}")
        return 1
    pack = row["pack"] if isinstance(row["pack"], dict) else {}
    _write(row["base"] + POSTED, {"media_id": None, "permalink": url.split("?")[0], "post_as": pack.get("post_as"),
                                  "published_at": _now(), "label": pack.get("label") or name, "idea": pack.get("idea"),
                                  "marked_by_hand": True})
    print(f"Marked {name} as posted: {url}")
    _log_reel(profile, {**pack, "label": pack.get("label") or name}, url.split("?")[0])
    return 0


def main(argv: Optional[list] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("profile")
    ap.add_argument("action", nargs="?", default="check", choices=["check", "run", "test", "mark", "autodm"])
    ap.add_argument("rest", nargs="*", help="test: <file.mp4>; mark: <name> <reel_url>")
    ap.add_argument("--name", action="append", help="only this reel (file name without .mp4); repeat for several")
    ap.add_argument("--limit", type=int, default=5)
    ap.add_argument("--yes", action="store_true", help="run: really post; without it the list is only printed")
    ap.add_argument("--resumable", action="store_true", help="upload the file directly instead of through a Cloudflare tunnel")
    ap.add_argument("--dry-run", action="store_true", help="autodm: show the DMs without saving drafts")
    ap.add_argument("--activate", action="store_true", help="autodm: turn the saved drafts on (they send real DMs)")
    args = ap.parse_args(argv)
    try:
        if args.action == "autodm":
            from socials.reels.publish import autodm
            if args.activate:
                return autodm.activate(args.profile, args.name)
            return autodm.make_drafts(args.profile, args.name, args.dry_run)
        if args.action == "test":
            if len(args.rest) != 1:
                ap.error("test needs one video file")
            return cmd_test(args.profile, args.rest[0])
        if args.action == "mark":
            if len(args.rest) != 2:
                ap.error("mark needs <name> <reel_url>")
            return cmd_mark(args.profile, *args.rest)
        if args.action == "run":
            return cmd_run(args.profile, args.name, args.limit, args.yes, args.resumable)
        return cmd_check(args.profile)
    except (ig.GraphError, quick_tunnel.TunnelError, OSError) as e:
        print(f"Stopped: {e}")
        return 1


if __name__ == "__main__":
    sys.exit(main())

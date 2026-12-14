"""The style dimensions of a reel (filming style, hook type, structure, shape, voice), read from the Stage 1
video_context of the creator's own posts, so the summary can compare styles.
"""
import json
import re
from typing import Any, Dict, List

from socials.db.postgres_util import get_postgres_connection
from socials.utils.logger_util import _log as log

STYLE_DIMENSIONS = ["style", "hook_type", "structure", "shape", "voice"]
_SHORTCODE = re.compile(r"/(?:reels?|p|tv)/([A-Za-z0-9_-]+)")
_UNKNOWN = {"", "unclear", "unknown", "n/a", "none", "n/a_no_dialogue"}


def slug(value) -> str:
    text = re.sub(r"[^a-z0-9]+", "_", str(value or "").strip().lower()).strip("_")
    return "" if text in _UNKNOWN else text


def shortcode(url: str) -> str:
    match = _SHORTCODE.search(url or "")
    return match.group(1) if match else ""


def style_of(video_context: Dict[str, Any]) -> Dict[str, str]:
    vc = video_context or {}
    spoken = vc.get("has_spoken_dialogue")
    return {
        "hook_type": slug(vc.get("hook_type")),
        "structure": slug(vc.get("script_structure")),
        "shape": slug(vc.get("content_category")),
        "voice": "" if spoken is None else ("spoken" if spoken else "silent"),
    }


def fetch_post_styles(profile_slug: str, verbose: bool = False) -> Dict[str, Dict[str, str]]:
    """Style values per post (keyed by shortcode) from the creator's stored video contexts."""
    conn = get_postgres_connection(verbose)
    if not conn:
        return {}
    try:
        cur = conn.cursor()
        cur.execute(
            "SELECT post_url, video_context FROM creator_posts WHERE profile_slug = %s AND video_context IS NOT NULL",
            (profile_slug,),
        )
        out = {}
        for post_url, vc in cur.fetchall():
            if isinstance(vc, str):
                try:
                    vc = json.loads(vc)
                except json.JSONDecodeError:
                    continue
            code = shortcode(post_url)
            if code and isinstance(vc, dict):
                out[code] = style_of(vc)
        cur.close()
        return out
    except Exception as e:
        log(f"Could not read own-post styles for {profile_slug}: {e}", verbose, is_warning=True)
        return {}
    finally:
        conn.close()


def apply_styles(rows: List[Dict[str, Any]], post_styles: Dict[str, Dict[str, str]]) -> int:
    """Fill empty style fields of reel rows from those values. Returns how many rows got something."""
    filled = 0
    for row in rows:
        found = post_styles.get(shortcode(str(row.get("post_url") or "")), {})
        got = False
        for dim in STYLE_DIMENSIONS:
            row[dim] = slug(row.get(dim))
            if not row[dim] and found.get(dim):
                row[dim] = found[dim]
                got = True
        filled += got
    return filled

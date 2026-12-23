"""Pulls each reel's Instagram Insights (views, reach, shares, saves, skip rate, watch time) through the Graph
API and writes them into the reel log, so the numbers no longer have to be typed in.
"""
import re
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional

from socials.reels.publish.graph_publish import GraphError, graph_get, load_token
from socials.reels.tracking import reel_log

INSIGHT_METRICS = ["views", "reach", "likes", "comments", "shares", "saved", "total_interactions",
                   "reels_skip_rate", "ig_reels_avg_watch_time"]
MAX_PAGES = 5
_SHORTCODE = re.compile(r"/(?:reel|reels|p|tv)/([A-Za-z0-9_-]+)")


def shortcode(url: str) -> str:
    match = _SHORTCODE.search(url or "")
    return match.group(1) if match else ""


def _parse_ts(stamp: str) -> datetime:
    return datetime.strptime(stamp, "%Y-%m-%dT%H:%M:%S%z")


def fetch_reels(auth: Dict[str, str], oldest: Optional[datetime] = None) -> List[Dict[str, Any]]:
    """Own reels, newest first, from /media. Stops paging once a page is older than `oldest`."""
    reels: List[Dict[str, Any]] = []
    params: Dict[str, Any] = {"fields": "id,permalink,timestamp,media_product_type,caption", "limit": 50}
    path = f"{auth['user_id']}/media"
    for _ in range(MAX_PAGES):
        body = graph_get(auth, path, params)
        page = body.get("data") or []
        reels.extend(m for m in page if m.get("media_product_type") == "REELS")
        nxt = (body.get("paging") or {}).get("next")
        stamp = page[-1].get("timestamp") if page else None
        too_old = bool(oldest and stamp and _parse_ts(stamp) < oldest)
        if not nxt or too_old:
            break
        path, params = nxt, {}
    return reels


def fetch_insights(auth: Dict[str, str], media_id: str) -> Dict[str, float]:
    """One call for the whole metric set; if Meta rejects the set, ask metric by metric and keep what works."""
    try:
        body = graph_get(auth, f"{media_id}/insights", {"metric": ",".join(INSIGHT_METRICS)})
        data = body.get("data") or []
    except GraphError:
        data = []
        for metric in INSIGHT_METRICS:
            try:
                data.extend(graph_get(auth, f"{media_id}/insights", {"metric": metric}).get("data") or [])
            except GraphError:
                continue
    out: Dict[str, float] = {}
    for item in data:
        values = item.get("values") or []
        if values and isinstance(values[0].get("value"), (int, float)):
            out[item["name"]] = values[0]["value"]
    return out


def to_row_fields(insights: Dict[str, float]) -> Dict[str, Any]:
    """Meta's names → reel_log columns. Watch time arrives in milliseconds; skip rate is a percent."""
    fields: Dict[str, Any] = {}
    for src, col in (("views", "views"), ("saved", "saves"), ("shares", "shares"), ("comments", "comments"),
                     ("reach", "reach"), ("likes", "likes"), ("total_interactions", "total_interactions")):
        if src in insights:
            fields[col] = int(insights[src])
    if "reels_skip_rate" in insights:
        skip = round(float(insights["reels_skip_rate"]), 1)
        fields["skip_rate"] = skip
        fields["three_sec_hold_pct"] = round(100 - skip, 1)
    if "ig_reels_avg_watch_time" in insights:
        fields["avg_watch_sec"] = round(float(insights["ig_reels_avg_watch_time"]) / 1000, 1)
    return fields


def sync(profile: str, path: Optional[str] = None, add_days: int = 90) -> Dict[str, int]:
    """Fill the reel log from Instagram Insights. Reels already in the log are refreshed at any age; reels
    not in the log are added only if posted within `add_days`. Fields Meta cannot give are left alone."""
    path = path or reel_log.default_path(profile)
    auth = load_token(profile)
    window_start = datetime.now(timezone.utc) - timedelta(days=add_days)
    known = {shortcode(str(r["post_url"])): str(r["post_url"]) for r in reel_log.read_rows(path) if r["post_url"]}

    updated = added = skipped = 0
    for media in fetch_reels(auth, oldest=None if known else window_start):
        code = shortcode(media.get("permalink", ""))
        if code not in known and _parse_ts(media["timestamp"]) < window_start:
            skipped += 1
            continue
        fields = to_row_fields(fetch_insights(auth, media["id"]))
        if not fields:
            skipped += 1
            continue
        fields["post_url"] = known.get(code) or media["permalink"].split("?")[0]
        fields["posted_on"] = media["timestamp"][:10]
        if code not in known and media.get("caption"):
            # A reel posted by hand has no label; its caption says which one it is.
            fields["caption"] = " ".join(str(media["caption"]).split())[:300]
        status = reel_log.upsert(path, fields)
        updated += status == "updated"
        added += status == "added"
    return {"updated": updated, "added": added, "skipped": skipped}

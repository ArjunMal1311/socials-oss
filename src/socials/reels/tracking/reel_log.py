"""The reel log, reels/<profile>/reels.jsonl: one line per posted reel with its idea and numbers. The reader
is tolerant on purpose: key aliases are accepted, one level of nesting is looked into and unknown keys are
kept.
"""
import json
import os
import re
from typing import Any, Dict, List, Optional, Tuple

from socials.utils.paths import get_project_root

COLUMNS = [
    "post_url", "label", "idea_id", "posted_on", "hook_score", "total_score",
    "views", "likes", "saves", "shares", "comments", "follows",
    "three_sec_hold_pct", "avg_watch_sec",
    "style", "hook_type", "structure", "shape", "voice",
    "notes",
]
METRIC_COLUMNS = ["views", "saves", "shares", "comments", "follows", "three_sec_hold_pct", "avg_watch_sec"]

ALIASES = {
    "post_url": ["post_url", "url", "link", "permalink", "reel_url"],
    "label": ["label", "slug", "name", "title", "reel"],
    "idea_id": ["idea_id", "idea"],
    "posted_on": ["posted_on", "posted_at", "post_date", "date", "published_at"],
    "hook_score": ["hook_score"],
    "total_score": ["total_score"],
    "views": ["views", "plays", "video_views", "play_count", "views_count"],
    "likes": ["likes", "like_count", "likes_count"],
    "saves": ["saves", "saved"],
    "shares": ["shares", "sends", "shared"],
    "comments": ["comments", "comments_count"],
    "follows": ["follows", "follows_gained", "new_followers", "followers_gained"],
    "three_sec_hold_pct": ["three_sec_hold_pct", "hold_3s_pct", "three_second_hold_pct", "hook_rate_pct"],
    "avg_watch_sec": ["avg_watch_sec", "avg_watch_time_sec", "avg_watch_time", "average_watch_time"],
    "style": ["style", "filming_style", "format"],
    "hook_type": ["hook_type"],
    "structure": ["structure", "script_structure"],
    "shape": ["shape", "content_category", "content_shape"],
    "voice": ["voice"],
    "notes": ["notes", "note"],
}
SKIP_RATE_KEYS = ["skip_rate_pct", "skip_rate"]

_UUID = re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}", re.IGNORECASE)
_NUMBER = re.compile(r"^(-?\d+(?:\.\d+)?)\s*([km])?$", re.IGNORECASE)


def default_path(profile: str) -> str:
    return os.path.join(get_project_root(), "reports", "reels", profile, "reels.jsonl")


def _locate(obj: Dict[str, Any], keys: List[str]) -> Optional[Tuple[Dict[str, Any], str]]:
    for container in [obj] + [v for v in obj.values() if isinstance(v, dict)]:
        for key in keys:
            if container.get(key) not in (None, ""):
                return container, key
    return None


def _lookup(obj: Dict[str, Any], keys: List[str]):
    found = _locate(obj, keys)
    return found[0][found[1]] if found else None


def normalize(raw: Dict[str, Any]) -> Dict[str, Any]:
    """Map any accepted spelling of a reel line to the standard columns (a skip rate becomes a 3-second hold
    percentage).
    """
    row = {col: _lookup(raw, ALIASES[col]) for col in COLUMNS}
    if row["three_sec_hold_pct"] is None:
        skip = parse_number(_lookup(raw, SKIP_RATE_KEYS))
        if skip is not None:
            row["three_sec_hold_pct"] = round(100 - skip, 1)
    row = {col: "" if v is None else (v if isinstance(v, (int, float)) else str(v).strip()) for col, v in row.items()}
    row["idea_id"] = extract_uuid(str(row["idea_id"])) or ""
    row["posted_on"] = str(row["posted_on"])[:10]
    row["_keys"] = sorted(raw)
    return row


def _read_raw(path: str) -> List[Dict[str, Any]]:
    """Read the log as raw dicts; a line that is not valid JSON raises with its line number and changes
    nothing.
    """
    if not os.path.exists(path):
        return []
    rows = []
    with open(path, encoding="utf-8") as f:
        for n, line in enumerate(f, 1):
            if not line.strip():
                continue
            try:
                obj = json.loads(line)
            except json.JSONDecodeError as e:
                raise ValueError(f"{path} line {n} is not valid JSON ({e}) — fix that line, nothing was changed") from e
            if isinstance(obj, dict):
                rows.append(obj)
    return rows


def read_rows(path: str) -> List[Dict[str, Any]]:
    return [normalize(r) for r in _read_raw(path)]


def _key(row: Dict[str, Any]) -> str:
    return normalize_post_url(str(row.get("post_url") or "")) or str(row.get("label") or "").lower()


def upsert(path: str, fields: Dict[str, Any]) -> str:
    """Create the reel's line, or merge the new fields into the existing one for the same reel. Returns
    'added' or 'updated'.
    """
    raw_rows = _read_raw(path)
    fields = {k: v for k, v in fields.items() if v not in (None, "")}
    target = _key(fields)
    match = next((r for r in raw_rows if target and _key(normalize(r)) == target), None)
    if match is None:
        raw_rows.append(dict(fields))
        status = "added"
    else:
        for col, value in fields.items():
            if col == "post_url":
                continue
            found = _locate(match, ALIASES.get(col, [col]))
            container, key = found if found else (match, col)
            container[key] = value
        status = "updated"
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        for r in raw_rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    os.replace(tmp, path)
    return status


def normalize_post_url(url: str) -> str:
    url = (url or "").strip().split("?")[0].split("#")[0].rstrip("/")
    return re.sub(r"^https?://(www\.)?", "", url).lower()


def extract_uuid(text: str) -> Optional[str]:
    match = _UUID.search(text or "")
    return match.group(0).lower() if match else None


def parse_number(value) -> Optional[float]:
    """Read a number from text like '1,234', '12%', '1.2k' or '3m'; None if it is not one."""
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        return float(value)
    text = str(value).strip().lower().replace(",", "").rstrip("%").rstrip("s").strip()
    if not text:
        return None
    match = _NUMBER.match(text)
    if not match:
        return None
    number = float(match.group(1))
    return number * {"k": 1_000, "m": 1_000_000}.get((match.group(2) or "").lower(), 1)

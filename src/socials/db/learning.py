"""Storage for learnings (table learning): the AI's explanation of why one target post worked. A learning is
made once per post and shared across creators.
"""
import json
from typing import Dict, List, Any
from datetime import datetime, timezone
from socials.db.base_storage import BaseStorage
from socials.utils.logger_util import _log
from socials.db.postgres_util import get_postgres_connection, select_data, create_table_if_not_exists, update_data
from socials.utils.source_quality import AUTHOR_MEDIAN_JOIN, REACH_SQL, clears
from socials.utils.instagram_download import extract_instagram_cdn_link
from socials.utils.logger_util import _log as log

class InstagramLearningStorage(BaseStorage):
    """One row per learned post, keyed by post_url (globally unique, so a post learned under one profile is
    never learned again under another).
    """
    def _get_table_name(self) -> str:
        return "learning"

    def _get_conflict_column(self) -> str:
        return "post_url"

    def _get_table_schema(self) -> Dict[str, str]:
        """Column definitions of this table; the table is created from them if it does not exist."""
        return {
            "id": "UUID PRIMARY KEY DEFAULT gen_random_uuid()",
            "learned_for": "TEXT REFERENCES creators(slug)",
            "post_url": "TEXT NOT NULL UNIQUE REFERENCES posts(post_url)",
            "post_type": "TEXT",
            "reel_carousel": "TEXT",
            "caption": "TEXT",
            "followers": "BIGINT",
            "score": "DOUBLE PRECISION",
            "views_multiple": "REAL",
            "short_explanation": "TEXT",
            "long_explanation": "TEXT",
            "music_name": "TEXT",
            "media_path": "TEXT",
            "cdn_link": "TEXT",
            "media_available": "BOOLEAN DEFAULT FALSE",
            "raw_data": "JSONB",
            "tool_data": "JSONB",
            "video_breakdown": "JSONB",
            "created_at": "TIMESTAMP DEFAULT NOW()",
            "updated_at": "TIMESTAMP DEFAULT NOW()"
        }

    def push_content(self, content: List[Dict[str, Any]], batch_id: str, verbose: bool = False) -> bool:
        """Map each learning to table columns and store it. The learning stage marks a post done only if this
        returns True.
        """
        mapped_content = []
        for item in content:
            mapped_item = self._map_learning_data(item, batch_id)
            mapped_content.append(mapped_item)

        return super().push_content(mapped_content, batch_id, verbose)

    def _map_learning_data(self, item: Dict[str, Any], batch_id: str) -> Dict[str, Any]:
        """Turn one learning dict into a row: JSON-encode lists and dicts, normalise the CDN link, keep the
        raw scrape payload.
        """
        media_path = item.get("media_path", "")
        if isinstance(media_path, list):
            media_path = json.dumps(media_path)
        elif not isinstance(media_path, str):
            media_path = str(media_path) if media_path else ""

        cdn_link = item.get("cdn_link", "")
        if isinstance(cdn_link, list):
            cdn_link = json.dumps(cdn_link)
        elif not isinstance(cdn_link, str):
            cdn_link = str(cdn_link) if cdn_link else ""

        raw_data = item.get("raw_data")
        if isinstance(raw_data, str):
            try:
                raw_data = json.loads(raw_data)
            except (json.JSONDecodeError, TypeError):
                raw_data = {"value": raw_data}
        elif raw_data is None:
            raw_data = item
        elif not isinstance(raw_data, dict):
            raw_data = {"value": raw_data}
        
        return {
            "learned_for": self.profile_name,
            "post_url": item.get("post_url"),
            "post_type": item.get("post_type", "unknown"),
            "reel_carousel": item.get("reel_carousel"),
            "caption": item.get("caption", ""),
            "followers": item.get("followers", -1),
            "score": item.get("score", -1),
            "views_multiple": item.get("views_multiple"),
            "short_explanation": item.get("short_explanation", ""),
            "long_explanation": item.get("long_explanation", ""),
            "music_name": item.get("music_name", ""),
            "media_path": media_path,
            "cdn_link": cdn_link,
            "media_available": bool(item.get("media_available", False)),
            "tool_data": item.get("tool_data"),
            "video_breakdown": item.get("video_breakdown"),
            "raw_data": raw_data
        }

    def get_all_processed_urls(self, verbose: bool = False) -> List[str]:
        """Urls of every post already learned (all profiles). Reads only post_url because the table is large.
        """
        try:
            conn = get_postgres_connection(verbose)
            if not conn:
                return []
            
            create_table_if_not_exists(conn, self.table_name, self._get_table_schema(), verbose=verbose)

            results = select_data(
                conn, self.table_name,
                verbose=verbose, columns=["post_url"],
            )
            conn.close()
            
            return [r.get('post_url') for r in results if r.get('post_url')]
        except Exception as e:
            _log(f"Failed to fetch processed URLs from DB: {e}", verbose, is_error=True)
            return []

    def get_recent_tool_learnings(self, hours: int = 36, verbose: bool = False) -> List[Dict[str, Any]]:
        """Learnings from the last N hours that name a specific tool, for tool-focused ideas."""
        try:
            conn = get_postgres_connection(verbose)
            if not conn:
                return []
            rows = select_data(
                conn, self.table_name,
                where_clause=f"tool_data IS NOT NULL AND created_at >= NOW() - INTERVAL '{int(hours)} hours'",
                verbose=verbose, columns=["post_url", "caption", "tool_data"],
            )
            conn.close()
            return rows
        except Exception as e:
            _log(f"Failed to fetch recent tool learnings: {e}", verbose, is_error=True)
            return []

    def get_learning_by_id(self, learning_id: str, verbose: bool = False) -> Dict[str, Any] | None:
        """One learning's id, url, caption, explanations, tool data, video breakdown and the raw post (likes, views), or None."""
        try:
            conn = get_postgres_connection(verbose)
            if not conn:
                return None
            create_table_if_not_exists(conn, self.table_name, self._get_table_schema(), verbose=verbose)  # adds video_breakdown on first use
            results = select_data(
                conn, self.table_name, "id = %s", (learning_id,), verbose=verbose,
                columns=["id", "post_url", "caption", "short_explanation", "long_explanation", "tool_data", "video_breakdown", "raw_data"],
            )
            conn.close()
            return results[0] if results else None
        except Exception as e:
            _log(f"Failed to fetch learning {learning_id}: {e}", verbose, is_error=True)
            return None

    @staticmethod
    def _is_missing_cdn(cdn_link: Any) -> bool:
        """True when a stored CDN link is empty, an empty list, or the text 'null'/'none'."""
        if cdn_link is None:
            return True
        if isinstance(cdn_link, list):
            return len(cdn_link) == 0
        if not isinstance(cdn_link, str):
            return False

        normalized = cdn_link.strip().lower()
        return normalized in {"", "[]", "null", "none"}

    @staticmethod
    def _serialize_cdn(cdn_link: Any) -> str:
        """Store a CDN link as text: lists become JSON, strings stay as they are."""
        if isinstance(cdn_link, list):
            return json.dumps(cdn_link)
        if isinstance(cdn_link, str):
            return cdn_link
        return str(cdn_link)

    def _extract_cdn_for_record(self, record: Dict[str, Any], verbose: bool = False) -> str | None:
        """Find a CDN link inside a row's raw scrape payload (raw_data), or None."""
        raw_data = record.get("raw_data")
        if isinstance(raw_data, str):
            try:
                raw_data = json.loads(raw_data)
            except (json.JSONDecodeError, TypeError):
                raw_data = {}
        elif not isinstance(raw_data, dict):
            raw_data = {}

        raw_cdn_link = raw_data.get("cdn_link")
        if not self._is_missing_cdn(raw_cdn_link):
            return self._serialize_cdn(raw_cdn_link)

        image_urls = raw_data.get("image_urls")
        if isinstance(image_urls, list) and image_urls:
            return self._serialize_cdn(image_urls if len(image_urls) > 1 else image_urls[0])

        video_urls = raw_data.get("video_urls")
        if isinstance(video_urls, list) and video_urls:
            return self._serialize_cdn(video_urls if len(video_urls) > 1 else video_urls[0])

        thumbnail_url = raw_data.get("thumbnail_url")
        if isinstance(thumbnail_url, str) and thumbnail_url.strip():
            return thumbnail_url

        post_url = record.get("post_url")
        if isinstance(post_url, str) and post_url.strip():
            extracted = extract_instagram_cdn_link(post_url, verbose)
            if extracted:
                return extracted

        return None

    def backfill_missing_cdn_links(self, verbose: bool = False, limit: int | None = None) -> Dict[str, int]:
        """Repair job: for learnings with no CDN link, pull one from raw_data and save it. Returns counts of
        checked, updated and failed rows.
        """
        stats = {"checked": 0, "updated": 0, "failed": 0}

        try:
            conn = get_postgres_connection(verbose)
            if not conn:
                return stats

            create_table_if_not_exists(conn, self.table_name, self._get_table_schema(), verbose=verbose)

            where_clause = "(cdn_link IS NULL OR btrim(cdn_link) = '' OR btrim(cdn_link) = '[]' OR lower(btrim(cdn_link)) = 'null' OR lower(btrim(cdn_link)) = 'none')"
            records = select_data(conn, self.table_name, where_clause=where_clause, verbose=verbose)
            if limit is not None:
                records = records[:limit]

            for record in records:
                stats["checked"] += 1
                cdn_link = self._extract_cdn_for_record(record, verbose=verbose)
                if not cdn_link:
                    stats["failed"] += 1
                    continue

                updates = {
                    "cdn_link": cdn_link,
                    "updated_at": datetime.now(timezone.utc)
                }
                if update_data(conn, self.table_name, updates, "post_url = %s", (record.get("post_url"),), verbose=verbose):
                    stats["updated"] += 1
                else:
                    stats["failed"] += 1

            conn.close()
            return stats
        except Exception as e:
            _log(f"Failed to backfill missing CDN links: {e}", verbose, is_error=True)
            return stats


# ---- merged from learning_reviews.py ----
# A learning describes a post, so it is made once and shared. What is per creator is whether they have
# already looked at it for ideas: a learning_reviews row. Learnings older than this are not worth ranking
# for a creator who starts tracking an account now (learning.created_at is naive UTC).
MAX_LEARNING_AGE_DAYS = 30

_UNREVIEWED = f"""
SELECT l.id, %(slug)s AS profile_slug, l.post_url, l.caption, l.followers, l.score,
       COALESCE(l.views_multiple, {REACH_SQL}) AS views_multiple, p.num_of_likes AS source_likes, p.num_of_views AS source_views,
       l.short_explanation, l.tool_data
FROM learning l
JOIN posts p ON p.post_url = l.post_url
{AUTHOR_MEDIAN_JOIN}
JOIN creator_targets t ON t.username = p.author_handle AND t.profile_slug = %(slug)s AND t.disabled IS NOT TRUE
WHERE l.created_at >= (now() AT TIME ZONE 'utc') - make_interval(days => %(days)s)
  AND NOT EXISTS (
      SELECT 1 FROM learning_reviews r WHERE r.profile_slug = %(slug)s AND r.learning_id = l.id
  )
"""


def fetch_unreviewed_learnings(
    conn: Any, profile_slug: str, max_age_days: int = MAX_LEARNING_AGE_DAYS, verbose: bool = False, bar: Any = None
) -> List[Dict[str, Any]]:
    """Learnings of posts by accounts this creator tracks, that they have not reviewed yet. With a bar
    (utils.source_quality.Bar) only learnings of top content are returned; the rest are never ranked into ideas.
    """
    with conn.cursor() as cur:
        cur.execute(_UNREVIEWED, {"slug": profile_slug, "days": max_age_days})
        names = [d[0] for d in cur.description]
        rows = [dict(zip(names, r)) for r in cur.fetchall()]
    if bar is not None:
        kept = [r for r in rows if clears(bar, r.get("source_likes"), r.get("views_multiple"), r.get("source_views"))]
        if len(kept) != len(rows):
            _log(f"{len(rows) - len(kept)} of {len(rows)} unreviewed learnings for {profile_slug} are not top content "
                 f"(need {bar.describe()}); left out of ranking.", verbose)
        rows = kept
    for row in rows:
        row["approved"] = False
    return rows


def record_reviews(conn: Any, profile_slug: str, learning_ids: List[str], verbose: bool = False) -> int:
    """Mark these learnings as reviewed for this creator, whether or not they produced an idea."""
    if not learning_ids:
        return 0
    try:
        inserted = 0
        with conn.cursor() as cur:
            for learning_id in dict.fromkeys(str(i) for i in learning_ids):
                cur.execute(
                    "INSERT INTO learning_reviews (profile_slug, learning_id) VALUES (%s, %s) ON CONFLICT DO NOTHING",
                    (profile_slug, learning_id),
                )
                inserted += max(cur.rowcount, 0)
        conn.commit()
        return inserted
    except Exception as e:
        conn.rollback()
        log(f"Failed to record reviews for {profile_slug}: {e}", verbose, is_error=True)
        return 0


def default_post_age_days(profile_slug: str, verbose: bool = False) -> int:
    """How far back refresh and learning look when not told: FIRST_RUN_MAX_POST_AGE_DAYS while the profile has no
    learnings yet (a first run), DEFAULT_MAX_POST_AGE_DAYS after that, and the default too when the check fails."""
    from socials.db.postgres_util import get_postgres_connection
    from socials.utils.instagram_shortcode import DEFAULT_MAX_POST_AGE_DAYS, FIRST_RUN_MAX_POST_AGE_DAYS
    conn = get_postgres_connection(verbose)
    if not conn:
        return DEFAULT_MAX_POST_AGE_DAYS
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT 1 FROM learning WHERE learned_for = %s LIMIT 1", (profile_slug,))
            return DEFAULT_MAX_POST_AGE_DAYS if cur.fetchone() else FIRST_RUN_MAX_POST_AGE_DAYS
    except Exception:
        return DEFAULT_MAX_POST_AGE_DAYS
    finally:
        conn.close()

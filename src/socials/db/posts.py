"""Storage for scraped target posts (table posts): what other creators posted, before it is learned from."""
import json

from datetime import datetime
from typing import Dict, List, Any

from socials.db.base_storage import BaseStorage
from socials.utils.instagram_shortcode import post_url_to_posted_at
from socials.utils.source_quality import AUTHOR_MEDIAN_JOIN, REACH_SQL

_TRACKED = "author_handle IN (SELECT username FROM creator_targets WHERE profile_slug = %s)"


class InstagramPostsStorage(BaseStorage):
    """Target accounts' posts, keyed by post_url. Which posts belong to a profile is decided by
    creator_targets (the accounts that profile tracks).
    """
    def _get_table_name(self) -> str:
        return "posts"

    def _get_conflict_column(self) -> str:
        return "post_url"

    def _get_table_schema(self) -> Dict[str, str]:
        """Column definitions of this table; the table is created from them if it does not exist."""
        return {
            "post_url": "TEXT PRIMARY KEY",
            "author_handle": "TEXT REFERENCES accounts(username)",
            "caption": "TEXT",
            "num_of_likes": "INTEGER",
            "num_of_comments": "INTEGER",
            "num_of_reposts": "INTEGER",
            "num_of_followers": "BIGINT",
            "num_of_views": "BIGINT",
            "views_multiple": "REAL",
            "music_name": "TEXT",
            "image_urls": "JSONB",
            "video_urls": "JSONB",
            "local_path": "TEXT",
            "cdn_link": "TEXT",
            "comments_data": "JSONB",
            "scraped_at": "TIMESTAMP DEFAULT NOW()",
            "posted_at": "TIMESTAMP",
            "video_context": "JSONB",
            "context_extracted_at": "TIMESTAMP"
        }

    def push_content(self, content: List[Dict[str, Any]], batch_id: str, verbose: bool = False) -> bool:
        """Make sure each post's author exists in accounts, then store the posts. Returns True only if all
        were stored.
        """
        mapped_content = []
        for item in content:
            mapped_item = self._map_post_data(item, batch_id)
            mapped_content.append(mapped_item)

        self._ensure_authors(mapped_content, verbose)
        return super().push_content(mapped_content, batch_id, verbose)

    @staticmethod
    def _ensure_authors(rows: List[Dict[str, Any]], verbose: bool = False) -> None:
        """Insert any missing author handles into accounts so the foreign key on posts holds."""
        from socials.db.postgres_util import get_postgres_connection
        authors = sorted({r["author_handle"] for r in rows if r.get("author_handle")})
        if not authors:
            return
        conn = get_postgres_connection(verbose)
        if not conn:
            return
        try:
            with conn.cursor() as cur:
                cur.executemany("INSERT INTO accounts (username) VALUES (%s) ON CONFLICT DO NOTHING", [(a,) for a in authors])
            conn.commit()
        finally:
            conn.close()

    def _map_post_data(self, item: Dict[str, Any], batch_id: str) -> Dict[str, Any]:
        """Turn one scraped post into a row (JSON-encode lists and dicts, map field names)."""
        def _to_json(val):
            if isinstance(val, (list, dict)):
                return json.dumps(val)
            elif val is None:
                return json.dumps([])
            elif isinstance(val, str):
                try:
                    json.loads(val)
                    return val
                except json.JSONDecodeError:
                    pass
            return json.dumps([val]) if val else json.dumps([])

        post_url = item.get("post_url")
        posted_at = item.get("posted_at") or post_url_to_posted_at(post_url)

        return {
            "post_url": post_url,
            "author_handle": (item.get("author_name") or item.get("author") or item.get("profile_name") or "").strip().lstrip("@").lower() or None,
            "caption": item.get("caption", ""),
            "num_of_likes": int(item.get("num_of_likes", -1)),
            "num_of_comments": int(item.get("num_of_comments", -1)),
            "num_of_reposts": int(item.get("num_of_reposts", -1)),
            "num_of_followers": int(item.get("num_of_followers", -1)),
            "num_of_views": int(item.get("num_of_views", -1)),
            "views_multiple": item.get("views_multiple"),
            "music_name": item.get("music_name", ""),
            "image_urls": _to_json(item.get("image_urls", [])),
            "video_urls": _to_json(item.get("video_urls", [])),
            "local_path": item.get("local_path", ""),
            "cdn_link": item.get("cdn_link", ""),
            "comments_data": _to_json(item.get("comments_data", [])),
            "scraped_at": datetime.now().isoformat(),
            "posted_at": posted_at
        }
        
    def get_posts(self, verbose: bool = False) -> List[Dict[str, Any]]:
        """All stored posts by the accounts this profile tracks."""
        try:
            from socials.db.postgres_util import get_postgres_connection, create_table_if_not_exists, select_data
            conn = get_postgres_connection(verbose)
            if not conn:
                return []

            create_table_if_not_exists(conn, self.table_name, self._get_table_schema(), verbose=verbose)
            results = select_data(conn, self.table_name, _TRACKED, (self.profile_name,), verbose=verbose)
            conn.close()

            return results
        except Exception as e:
            from socials.utils.logger_util import _log
            _log(f"Failed to fetch posts from DB: {e}", verbose, is_error=True)
            return []

    def get_pending_posts(self, cutoff: Any = None, verbose: bool = False) -> List[Dict[str, Any]]:
        """Posts not learned yet (anti-join against learning), optionally newer than a cutoff. A superset on
        purpose: rows with no date are always returned and the caller applies the precise age check.
        """
        try:
            from socials.db.postgres_util import get_postgres_connection, create_table_if_not_exists
            from psycopg2 import sql as pgsql

            conn = get_postgres_connection(verbose)
            if not conn:
                return []

            create_table_if_not_exists(conn, self.table_name, self._get_table_schema(), verbose=verbose)

            cols = [
                "post_url", "author_handle", "caption", "num_of_followers",
                "num_of_likes", "num_of_comments", "num_of_reposts", "num_of_views",
                "views_multiple", "music_name", "image_urls", "video_urls", "local_path", "cdn_link", "posted_at",
            ]
            where = [pgsql.SQL("p.author_handle IN (SELECT username FROM creator_targets WHERE profile_slug = %s)")]
            params: List[Any] = [self.profile_name]
            where.append(pgsql.SQL(
                "NOT EXISTS (SELECT 1 FROM learning l WHERE l.post_url = p.post_url)"
            ))
            if cutoff is not None:
                where.append(pgsql.SQL("(p.posted_at IS NULL OR p.posted_at >= %s)"))
                params.append(cutoff)

            # views_multiple falls back to views over the author's median across stored posts (utils/source_quality.py)
            select_cols = [pgsql.SQL(REACH_SQL + " AS views_multiple") if c == "views_multiple" else pgsql.Identifier("p", c) for c in cols]
            query = pgsql.SQL("SELECT {cols} FROM {table} AS p " + AUTHOR_MEDIAN_JOIN + " WHERE {where}").format(
                cols=pgsql.SQL(", ").join(select_cols),
                table=pgsql.Identifier(self.table_name),
                where=pgsql.SQL(" AND ").join(where),
            )

            cursor = conn.cursor()
            cursor.execute(query, tuple(params))
            names = [d[0] for d in cursor.description]
            rows = [dict(zip(names, r)) for r in cursor.fetchall()]
            cursor.close()
            conn.close()

            from socials.utils.logger_util import _log
            _log(f"{len(rows)} posts pending a learning row for '{self.profile_name}'.", verbose)
            return rows
        except Exception as e:
            from socials.utils.logger_util import _log
            _log(f"Failed to fetch pending posts from DB: {e}", verbose, is_error=True)
            return []

    def get_all_scouted_urls(self, verbose: bool = False) -> List[str]:
        """Urls of every stored post (all profiles), used to skip posts we already have."""
        try:
            from socials.db.postgres_util import get_postgres_connection, create_table_if_not_exists, select_data
            conn = get_postgres_connection(verbose)
            if not conn:
                return []
            
            create_table_if_not_exists(conn, self.table_name, self._get_table_schema(), verbose=verbose)
            results = select_data(conn, self.table_name, verbose=verbose, columns=["post_url"])
            conn.close()
            
            return [r.get('post_url') for r in results if r.get('post_url')]
        except Exception as e:
            from socials.utils.logger_util import _log
            _log(f"Failed to fetch scouted URLs from DB: {e}", verbose, is_error=True)
            return []

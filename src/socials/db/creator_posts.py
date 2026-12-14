"""The creator's OWN posts (not the target accounts' posts): the same posts table, filtered to the profile's
own Instagram handle.
"""
from datetime import datetime
from typing import Dict, List, Any

from socials.db.posts import InstagramPostsStorage
from socials.utils.logger_util import _log as log
from socials.db.postgres_util import get_postgres_connection, create_table_if_not_exists, select_data, update_data

_OWN = "author_handle = (SELECT handle FROM creators WHERE slug = %s)"


class InstagramCreatorPostsStorage(InstagramPostsStorage):
    """The creator's own posts: the rows of `posts` whose author is the handle on their creators row."""

    def own_handle(self, verbose: bool = False) -> str | None:
        """The profile's own Instagram handle (lower-case) from the creators table, or None."""
        conn = get_postgres_connection(verbose)
        if not conn:
            return None
        try:
            with conn.cursor() as cur:
                cur.execute("SELECT handle FROM creators WHERE slug = %s", (self.profile_name,))
                row = cur.fetchone()
            return (row[0] or "").strip().lower() or None if row else None
        finally:
            conn.close()

    def push_content(self, content: List[Dict[str, Any]], batch_id: str, verbose: bool = False) -> bool:
        """Fill in the author name from the profile's own handle when a row has none, then store as usual."""
        handle = self.own_handle(verbose)
        rows = [{**item, "author_name": item.get("author_name") or item.get("author") or item.get("profile_name") or handle}
                for item in content]
        return super().push_content(rows, batch_id, verbose)

    def _own(self, where_extra: str = "", verbose: bool = False) -> List[Dict[str, Any]]:
        """Rows of the profile's own posts, optionally narrowed by extra SQL (where_extra)."""
        conn = get_postgres_connection(verbose)
        if not conn:
            return []
        try:
            create_table_if_not_exists(conn, self.table_name, self._get_table_schema(), verbose=verbose)
            return select_data(conn, self.table_name, _OWN + where_extra, (self.profile_name,), verbose=verbose)
        finally:
            conn.close()

    def get_all_scraped_urls(self, verbose: bool = False) -> List[str]:
        """Urls of all the creator's own posts we have stored."""
        try:
            return [r["post_url"] for r in self._own(verbose=verbose) if r.get("post_url")]
        except Exception as e:
            log(f"Failed to fetch scraped URLs from DB: {e}", verbose, is_error=True)
            return []

    def get_posts_without_context(self, verbose: bool = False) -> List[Dict[str, Any]]:
        """Own posts that have no Stage 1 video_context yet. NULL means 'not processed', so a failed Stage 1
        must leave it NULL to be retried.
        """
        try:
            return self._own(" AND video_context IS NULL", verbose)
        except Exception as e:
            log(f"Failed to fetch posts without context: {e}", verbose, is_error=True)
            return []

    def get_posts_with_context(self, verbose: bool = False) -> List[Dict[str, Any]]:
        """Own posts that already have a Stage 1 video_context."""
        try:
            return self._own(" AND video_context IS NOT NULL", verbose)
        except Exception as e:
            log(f"Failed to fetch posts with context: {e}", verbose, is_error=True)
            return []

    def update_video_context(self, post_url: str, context_json: Dict[str, Any], verbose: bool = False) -> bool:
        """Save the Stage 1 video_context (what the video shows and says) for one post."""
        try:
            conn = get_postgres_connection(verbose)
            if not conn:
                return False

            updates = {
                "video_context": context_json,
                "context_extracted_at": datetime.now().isoformat()
            }
            success = update_data(conn, self.table_name, updates, "post_url = %s", (post_url,), verbose=verbose)
            conn.close()
            return success
        except Exception as e:
            log(f"Failed to update video context for {post_url}: {e}", verbose, is_error=True)
            return False

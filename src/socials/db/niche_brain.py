"""Storage for the niche brain (table instagram_niche_brain): a versioned, append-only summary of what is
trending in the creator's niche, rebuilt from each batch of ideas.
"""
import json
from typing import Any, Dict, Optional

from socials.db.base_storage import BaseStorage
from socials.utils.logger_util import _log as log
from socials.db.postgres_util import (
    get_postgres_connection,
    create_table_if_not_exists,
    select_data,
    insert_data,
)


class InstagramNicheBrainStorage(BaseStorage):

    """Append-only: each run adds a new version that merges with the previous one, so trends accumulate
    instead of resetting.
    """
    def _get_table_name(self) -> str:
        return "instagram_niche_brain"

    def _get_conflict_column(self) -> str:
        return "id"

    def _get_table_schema(self) -> Dict[str, str]:
        return {
            "id": "UUID PRIMARY KEY DEFAULT gen_random_uuid()",
            "profile_slug": "TEXT NOT NULL REFERENCES creators(slug) ON DELETE CASCADE",
            "version": "INTEGER NOT NULL",
            "niche_prompt": "JSONB",
            "trends": "JSONB",
            "source_idea_count": "INTEGER",
            "model_used": "TEXT",
            "created_at": "TIMESTAMP DEFAULT NOW()",
        }

    def push_version(
        self,
        niche_prompt: Dict[str, Any],
        trends: Any,
        source_idea_count: int,
        model_used: str,
        verbose: bool = False,
    ) -> bool:
        """Add a new version (prompt, trends, how many ideas it came from, which model wrote it)."""
        try:
            conn = get_postgres_connection(verbose)
            if not conn:
                return False

            create_table_if_not_exists(conn, self.table_name, self._get_table_schema(), verbose=verbose)

            existing = select_data(conn, self.table_name, "profile_slug = %s", (self.profile_name,), verbose=verbose)
            next_version = 1 + max((r.get("version") or 0) for r in existing) if existing else 1

            record = {
                "profile_slug": self.profile_name,
                "version": next_version,
                "niche_prompt": json.dumps(niche_prompt) if isinstance(niche_prompt, (dict, list)) else niche_prompt,
                "trends": json.dumps(trends) if isinstance(trends, (dict, list)) else trends,
                "source_idea_count": source_idea_count,
                "model_used": model_used,
            }

            success = insert_data(conn, self.table_name, record, verbose=verbose, conflict_column=None)
            conn.close()

            if success:
                log(f"Pushed niche brain version {next_version} for {self.profile_name}", verbose)
            return success
        except Exception as e:
            log(f"Failed to push niche brain version: {e}", verbose, is_error=True)
            return False

    def get_latest(self, verbose: bool = False) -> Optional[Dict[str, Any]]:
        """The highest-numbered version for this profile, or None."""
        try:
            conn = get_postgres_connection(verbose)
            if not conn:
                return None

            create_table_if_not_exists(conn, self.table_name, self._get_table_schema(), verbose=verbose)
            results = select_data(conn, self.table_name, "profile_slug = %s", (self.profile_name,), verbose=verbose)
            conn.close()

            if not results:
                return None

            results.sort(key=lambda r: r.get("version") or 0, reverse=True)
            return results[0]
        except Exception as e:
            log(f"Failed to fetch latest niche brain: {e}", verbose, is_error=True)
            return None

"""Storage for the creator's own profile analysis (table creator_profile_analyses): the Stage 2 result of
`instagram <profile> analyze`.
"""
import json
from datetime import datetime
from typing import Dict, Any, Optional

from socials.db.base_storage import BaseStorage
from socials.utils.logger_util import _log as log
from socials.db.postgres_util import get_postgres_connection, create_table_if_not_exists, select_data, insert_data

class InstagramCreatorAnalysesStorage(BaseStorage):
    """One analysis row per run of the profile analyzer (per-video scores, patterns, top improvements). The
    newest row is the creator's current analysis.
    """
    def _get_table_name(self) -> str:
        return "creator_profile_analyses"

    def _get_conflict_column(self) -> str:
        return "id"

    def _get_table_schema(self) -> Dict[str, str]:
        """Column definitions of this table; the table is created from them if it does not exist."""
        return {
            "id": "UUID PRIMARY KEY DEFAULT gen_random_uuid()",
            "profile_slug": "TEXT NOT NULL REFERENCES creators(slug) ON DELETE CASCADE",
            "posts_analyzed": "INTEGER",
            "per_video": "JSONB",
            "profile_patterns": "JSONB",
            "top_3_improvements": "JSONB",
            "profile_verdict": "TEXT",
            "avg_kb_alignment": "DOUBLE PRECISION",
            "model_used": "TEXT",
            "analyzed_at": "TIMESTAMP DEFAULT NOW()"
        }

    def push_analysis(self, analysis_data: Dict[str, Any], verbose: bool = False) -> bool:
        """Store one analysis. Only keys that match the table's columns are written."""
        try:
            conn = get_postgres_connection(verbose)
            if not conn:
                return False

            create_table_if_not_exists(conn, self.table_name, self._get_table_schema(), verbose=verbose)

            record = {}
            for col, col_type in self._get_table_schema().items():
                if col == "id":
                    continue
                val = analysis_data.get(col)
                if val is not None:
                    if col_type == "JSONB" and isinstance(val, (list, dict)):
                        record[col] = json.dumps(val)
                    else:
                        record[col] = val

            record["profile_slug"] = self.profile_name
            record["analyzed_at"] = datetime.now().isoformat()

            success = insert_data(conn, self.table_name, record, verbose=verbose, conflict_column=None)
            conn.close()
            return success
        except Exception as e:
            log(f"Failed to push analysis to DB: {e}", verbose, is_error=True)
            return False

    def get_latest_analysis(self, verbose: bool = False) -> Optional[Dict[str, Any]]:
        """The most recent analysis for this profile (by analyzed_at), or None."""
        try:
            conn = get_postgres_connection(verbose)
            if not conn:
                return None

            create_table_if_not_exists(conn, self.table_name, self._get_table_schema(), verbose=verbose)
            results = select_data(conn, self.table_name, "profile_slug = %s", (self.profile_name,), verbose=verbose)
            conn.close()

            if not results:
                return None

            results.sort(key=lambda x: str(x.get("analyzed_at", "")), reverse=True)
            return results[0]
        except Exception as e:
            log(f"Failed to fetch latest analysis: {e}", verbose, is_error=True)
            return None

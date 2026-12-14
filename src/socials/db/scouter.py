"""Storage for creator profiles (table creators): each profile's properties and prompts, including
creator_context.
"""
from typing import Dict, Any, Optional
from socials.db.base_storage import BaseStorage
from socials.db.postgres_util import get_postgres_connection, select_data, create_table_if_not_exists, upsert_data

class InstagramScouterStorage(BaseStorage):
    """One row per profile slug. `properties` holds settings, `prompts` holds creator_context, learning_prompt
    and the like.
    """
    def __init__(self, profile_name: str = None):
        super().__init__(profile_name or "global")
        
    def _get_table_name(self) -> str:
        return "creators"

    def _get_conflict_column(self) -> str:
        return "slug"

    def _get_table_schema(self) -> Dict[str, str]:
        return {
            "slug": "TEXT PRIMARY KEY",
            "properties": "JSONB",
            "prompts": "JSONB",
            "created_at": "TIMESTAMP DEFAULT NOW()",
            "handle": "TEXT REFERENCES accounts(username)"
        }

    def get_profile_config(self, slug: str, verbose: bool = False, read_only: bool = False) -> Optional[Dict[str, Any]]:
        """A profile's config (name, properties, prompts) by slug, or None if it does not exist. `read_only` never
        touches the table's shape (for reading another installation's database, e.g. `profile export`)."""
        try:
            conn = get_postgres_connection(verbose)
            if not conn:
                return None
            if not read_only:
                create_table_if_not_exists(conn, self.table_name, self._get_table_schema(), verbose=verbose)

            results = select_data(conn, self.table_name, "slug = %s", (slug,), verbose=verbose)
            conn.close()
            
            if results:
                res = results[0]
                return {
                    "name": res.get("slug"),
                    "handle": res.get("handle"),
                    "properties": res.get("properties", {}),
                    "prompts": res.get("prompts", {})
                }
            return None
        except Exception as e:
            from socials.utils.logger_util import _log
            _log(f"Failed to fetch scouter profile '{slug}' from DB: {e}", verbose, is_error=True)
            return None

    def upsert_profile(self, slug: str, properties: Optional[Dict[str, Any]] = None, prompts: Optional[Dict[str, Any]] = None, verbose: bool = False) -> bool:
        """Create or update a profile's properties and/or prompts. Returns True on success."""
        try:
            conn = get_postgres_connection(verbose)
            if not conn:
                return False

            create_table_if_not_exists(conn, self.table_name, self._get_table_schema(), verbose=verbose)

            record: Dict[str, Any] = {"slug": slug}
            if properties is not None:
                record["properties"] = properties
            if prompts is not None:
                record["prompts"] = prompts

            ok = upsert_data(conn, self.table_name, record, verbose=verbose, conflict_column=self._get_conflict_column())
            conn.close()
            return ok
        except Exception as e:
            from socials.utils.logger_util import _log
            _log(f"Failed to upsert scouter profile '{slug}' into DB: {e}", verbose, is_error=True)
            return False

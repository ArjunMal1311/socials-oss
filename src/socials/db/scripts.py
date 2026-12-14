"""Storage for scripts (table scripts): the full content brief generated from one idea."""
import json
from typing import Dict, List, Any, Optional

from socials.db.base_storage import BaseStorage
from socials.utils.logger_util import _log as log
from socials.db.postgres_util import (
    get_postgres_connection,
    insert_data,
    select_data,
    update_data,
    create_table_if_not_exists
)

class InstagramScriptsStorage(BaseStorage):
    """One script per idea (idea_id). script_beats holds spoken beats for talking-head, or a shot list for
    silent videos.
    """
    def __init__(self, profile_name: str = None):
        super().__init__(profile_name or "global")
        
    def _get_table_name(self) -> str:
        return "scripts"

    def _get_conflict_column(self) -> str:
        return "id"
        
    def _get_table_schema(self) -> Dict[str, str]:
        """Column definitions of this table; the table is created from them if it does not exist."""
        return {
            "id": "UUID PRIMARY KEY DEFAULT gen_random_uuid()",
            "idea_id": "UUID NOT NULL REFERENCES ideas(id)",
            "profile_slug": "TEXT NOT NULL REFERENCES creators(slug)",
            "target_eov": "TEXT",
            "viral_archetype": "TEXT",
            "content_layer": "TEXT",
            "verbal_hook": "TEXT",
            "written_hook": "TEXT",
            "visual_hook": "TEXT",
            "swap_hook": "TEXT",
            "script_beats": "JSONB",
            "caption": "TEXT",
            "hashtags": "JSONB",
            "hidden_keywords": "TEXT",
            "manychat_trigger": "TEXT",
            "manychat_dm": "TEXT",
            "quality_checklist": "JSONB",
            "status": "TEXT NOT NULL DEFAULT 'draft'",
            "generated_at": "TIMESTAMPTZ DEFAULT NOW()",
            "deleted_at": "TIMESTAMPTZ DEFAULT NULL"
        }

    def insert_script(self, script: Dict[str, Any], verbose: bool = False) -> str:
        """Insert a script row (JSON fields serialised). Returns the new id, or '' on failure."""
        try:
            conn = get_postgres_connection(verbose)
            if not conn:
                return ""

            create_table_if_not_exists(conn, self.table_name, self._get_table_schema(), verbose)

            for field in ["script_beats", "hashtags", "quality_checklist"]:
                if field in script and isinstance(script[field], (list, dict)):
                    script[field] = json.dumps(script[field])
            
            record = {**script}
            
            success = insert_data(conn, self.table_name, record, verbose, conflict_column=None)
            conn.close()
            
            if success:
                log(f"Inserted script for idea {script.get('idea_id')} into {self.table_name}", verbose)
                return script.get("id", "new_script")
            return ""
        except Exception as e:
            log(f"Failed to insert script: {e}", verbose, is_error=True)
            return ""

    def get_scripts(self, profile_slug: str, status: Optional[str] = None, verbose: bool = False) -> List[Dict[str, Any]]:
        """A creator's scripts that are not deleted, optionally only one status."""
        try:
            conn = get_postgres_connection(verbose)
            if not conn: return []
            create_table_if_not_exists(conn, self.table_name, self._get_table_schema(), verbose)
            
            where_clause = "profile_slug = %s AND deleted_at IS NULL"
            params = [profile_slug]
            if status:
                where_clause += " AND status = %s"
                params.append(status)
            
            results = select_data(conn, self.table_name, where_clause=where_clause, params=tuple(params), verbose=verbose)
            conn.close()
            return results
        except Exception as e:
            log(f"Failed to get scripts: {e}", verbose, is_error=True)
            return []

    def get_script_by_idea(self, idea_id: str, verbose: bool = False) -> Optional[Dict[str, Any]]:
        """The script made from this idea, or None."""
        try:
            conn = get_postgres_connection(verbose)
            if not conn: return None
            create_table_if_not_exists(conn, self.table_name, self._get_table_schema(), verbose)
            
            results = select_data(conn, self.table_name, "idea_id = %s AND deleted_at IS NULL", (idea_id,), verbose)
            conn.close()
            return results[0] if results else None
        except Exception as e:
            log(f"Failed to get script by idea: {e}", verbose, is_error=True)
            return None

    def get_dm_fields_by_idea_prefix(self, idea_prefix: str, verbose: bool = False) -> Optional[Dict[str, Any]]:
        """The ManyChat trigger and DM text of the script whose idea id starts with this short id (min 6 hex
        chars), or None.
        """
        prefix = (idea_prefix or "").strip().lower()
        if len(prefix) < 6 or not all(c in "0123456789abcdef-" for c in prefix):
            return None
        try:
            conn = get_postgres_connection(verbose)
            if not conn: return None
            create_table_if_not_exists(conn, self.table_name, self._get_table_schema(), verbose)
            rows = select_data(conn, self.table_name, "idea_id::text LIKE %s AND deleted_at IS NULL", (prefix + "%",),
                               verbose, columns=["manychat_trigger", "manychat_dm"])
            conn.close()
            return rows[0] if len(rows) == 1 else None
        except Exception as e:
            log(f"Failed to get script DM fields by idea prefix: {e}", verbose, is_error=True)
            return None

    def update_script_content(self, script_id: str, updates: Dict[str, Any], verbose: bool = False) -> bool:
        """Update fields of one script (for example after the creator edits it). Returns True on success."""
        try:
            conn = get_postgres_connection(verbose)
            if not conn:
                return False
            record = dict(updates)
            for field in ["script_beats", "hashtags", "quality_checklist"]:
                if isinstance(record.get(field), (list, dict)):
                    record[field] = json.dumps(record[field])
            success = update_data(conn, self.table_name, record, "id = %s", (script_id,), verbose)
            conn.close()
            return bool(success)
        except Exception as e:
            log(f"Failed to update script {script_id}: {e}", verbose, is_error=True)
            return False


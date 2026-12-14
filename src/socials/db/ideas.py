"""Storage for ranked content ideas (table ideas). Each idea points at the learning it came from."""
import json
from typing import Dict, List, Any, Optional

from socials.db.base_storage import BaseStorage
from socials.utils.logger_util import _log as log
from socials.db.postgres_util import get_postgres_connection, insert_data, select_data, update_data, create_table_if_not_exists

class InstagramIdeasStorage(BaseStorage):
    """Ideas produced by the idea stage. Its status becomes "scripted" once a script is made;
    deleted_at hides an idea the creator threw away.
    """
    def __init__(self, profile_name: str = None):
        super().__init__(profile_name or "global")
        
    def _get_table_name(self) -> str:
        return "ideas"

    def _get_conflict_column(self) -> str:
        return "id"
        
    def _get_table_schema(self) -> Dict[str, str]:
        """Column definitions of this table; the table is created from them if it does not exist."""
        return {
            "id": "UUID PRIMARY KEY DEFAULT gen_random_uuid()",
            "profile_slug": "TEXT NOT NULL REFERENCES creators(slug)",
            "learning_id": "UUID REFERENCES learning(id)",
            "core_topic": "TEXT",
            "reframed": "TEXT",
            "hook_draft": "TEXT",
            "description": "TEXT",
            "cta_offer": "TEXT",
            "quantified_outcome": "TEXT",
            "warning_flags": "JSONB",
            "share": "JSONB",
            "rank": "INTEGER",
            "total_score": "INTEGER",
            "scores": "JSONB",
            "status": "TEXT NOT NULL DEFAULT 'new'",
            "generated_at": "TIMESTAMPTZ DEFAULT NOW()",
            "deleted_at": "TIMESTAMPTZ DEFAULT NULL"
        }

    def insert_ideas(self, ideas: List[Dict[str, Any]], verbose: bool = False) -> int:
        """Insert ranked ideas (JSON fields such as share, scores and warning_flags are serialised). Returns
        how many were stored.
        """
        inserted_count = 0
        try:
            conn = get_postgres_connection(verbose)
            if not conn:
                return 0

            create_table_if_not_exists(conn, self.table_name, self._get_table_schema(), verbose)

            for item in ideas:
                record = dict(item)
                for key in ('warning_flags', 'share', 'scores'):
                    if isinstance(record.get(key), (list, dict)):
                        record[key] = json.dumps(record[key])

                if insert_data(conn, self.table_name, record, verbose, conflict_column=None):
                    inserted_count += 1

            conn.close()
            log(f"Inserted {inserted_count}/{len(ideas)} ideas into {self.table_name}", verbose)
            return inserted_count
        except Exception as e:
            log(f"Failed to insert ideas into {self.table_name}: {e}", verbose, is_error=True)
            return inserted_count

    def get_ideas(self, profile_slug: str, status: Optional[str] = None, verbose: bool = False) -> List[Dict[str, Any]]:
        """A creator's ideas that are not deleted, optionally only one status."""
        try:
            conn = get_postgres_connection(verbose)
            if not conn:
                return []
                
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
            log(f"Failed to get ideas from {self.table_name}: {e}", verbose, is_error=True)
            return []

    _SELF_REFERENTIAL_RE = (r"(socials cli|my (content |automation |agentic )?pipeline|content pipeline"
                            r"|content ops|my (ai )?system|automat\w* (my )?content)")

    USEFUL_STATUSES = ("accepted", "scripted", "posted")
    SKIPPED_STATUSES = ("rejected",)

    def get_feedback_examples(self, statuses: tuple, limit: int = 10, verbose: bool = False) -> List[Dict[str, Any]]:
        """Topic, angle and hook of the creator's most recent ideas with one of these statuses: the ones they
        marked useful (USEFUL_STATUSES) or skipped (SKIPPED_STATUSES), as examples for the idea prompt.
        """
        conn = None
        try:
            conn = get_postgres_connection(verbose)
            if not conn:
                return []
            cur = conn.cursor()
            cur.execute(
                """
                SELECT core_topic, reframed, hook_draft
                  FROM ideas
                 WHERE profile_slug = %s AND deleted_at IS NULL AND status = ANY(%s)
                   AND NOT (coalesce(reframed,'') || ' ' || coalesce(core_topic,'')) ~* %s
                 ORDER BY generated_at DESC NULLS LAST
                 LIMIT %s
                """,
                (self.profile_name, list(statuses), self._SELF_REFERENTIAL_RE, limit),
            )
            rows = cur.fetchall()
            cur.close()
            return [{"core_topic": r[0], "reframed": r[1], "hook_draft": r[2]} for r in rows]
        except Exception as e:
            log(f"Failed to fetch idea examples: {e}", verbose, is_warning=True)
            return []
        finally:
            if conn:
                conn.close()

    def count_by_status(self, verbose: bool = False) -> Dict[str, int]:
        """{status: number of ideas} for the creator's ideas that are not deleted."""
        counts: Dict[str, int] = {}
        for idea in self.get_ideas(self.profile_name, verbose=verbose):
            status = idea.get("status") or "new"
            counts[status] = counts.get(status, 0) + 1
        return counts

    def count_stale_scripted(self, days: int, verbose: bool = False) -> int:
        """How many 'scripted' ideas have no script newer than `days` days. Ideas are never marked 'posted' when a
        reel goes up by hand, so old scripted ideas would fill the stock for ever (2026-11-29: 72 of 77 were from
        June to mid-November)."""
        conn = None
        try:
            conn = get_postgres_connection(verbose)
            if not conn:
                return 0
            cur = conn.cursor()
            cur.execute(
                "SELECT COUNT(*) FROM ideas i WHERE i.profile_slug = %s AND i.deleted_at IS NULL AND i.status = 'scripted' "
                "AND NOT EXISTS (SELECT 1 FROM scripts s WHERE s.idea_id = i.id AND s.generated_at > NOW() - make_interval(days => %s))",
                (self.profile_name, days),
            )
            n = cur.fetchone()[0]
            cur.close()
            return int(n or 0)
        except Exception as e:
            print(f"count_stale_scripted failed: {e}")
            return 0
        finally:
            if conn:
                conn.close()

    def get_open_ideas(self, verbose: bool = False, limit: int = 100) -> List[Dict[str, Any]]:
        """Topic and hook of the creator's ideas that are not deleted, newest first: what a new idea must not repeat."""
        conn = None
        try:
            conn = get_postgres_connection(verbose)
            if not conn:
                return []
            cur = conn.cursor()
            cur.execute(
                "SELECT core_topic, hook_draft FROM ideas WHERE profile_slug = %s AND deleted_at IS NULL "
                "ORDER BY generated_at DESC NULLS LAST LIMIT %s",
                (self.profile_name, limit),
            )
            rows = cur.fetchall()
            cur.close()
            return [{"core_topic": r[0], "hook_draft": r[1]} for r in rows]
        except Exception as e:
            log(f"Failed to fetch open ideas: {e}", verbose, is_warning=True)
            return []
        finally:
            if conn:
                conn.close()

    def update_idea_status(self, idea_id: str, status: str, verbose: bool = False) -> None:
        """Set an idea's status (for example 'scripted')."""
        try:
            conn = get_postgres_connection(verbose)
            if not conn:
                return
                
            updates = {"status": status}
            where_clause = "id = %s"
            params = (idea_id,)
            
            success = update_data(conn, self.table_name, updates, where_clause, params, verbose)
            conn.close()
            
            if success:
                log(f"Updated idea {idea_id} status to {status}", verbose)
        except Exception as e:
            log(f"Failed to update idea status: {e}", verbose, is_error=True)

    def resolve_idea_id(self, profile_slug: str, prefix: str, verbose: bool = False) -> str:
        """A full idea id from a full id or a unique prefix (what `tracking ideas` prints). Raises ValueError when
        the prefix matches no idea of the profile or more than one."""
        prefix = (prefix or "").strip().lower()
        if not prefix or not all(c in "0123456789abcdef-" for c in prefix):
            raise ValueError(f"'{prefix}' is not an idea id")
        conn = get_postgres_connection(verbose)
        if not conn:
            raise ValueError("no database connection")
        try:
            cur = conn.cursor()
            cur.execute("SELECT id::text FROM ideas WHERE profile_slug = %s AND deleted_at IS NULL AND id::text LIKE %s",
                        (profile_slug, prefix + "%"))
            ids = [r[0] for r in cur.fetchall()]
        finally:
            conn.close()
        if len(ids) != 1:
            raise ValueError(f"idea id '{prefix}' matches {len(ids)} ideas of {profile_slug}" + ("" if ids else "; check `tracking ideas`"))
        return ids[0]

    def get_idea_by_id(self, idea_id: str, verbose: bool = False) -> Optional[Dict[str, Any]]:
        """One idea by id, or None."""
        try:
            conn = get_postgres_connection(verbose)
            if not conn: return None
            create_table_if_not_exists(conn, self.table_name, self._get_table_schema(), verbose)
            
            results = select_data(conn, self.table_name, "id = %s AND deleted_at IS NULL", (idea_id,), verbose)
            conn.close()
            return results[0] if results else None
        except Exception as e:
            log(f"Failed to get idea by id: {e}", verbose, is_error=True)
            return None


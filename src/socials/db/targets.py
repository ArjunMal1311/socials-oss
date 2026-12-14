"""Storage for the accounts a profile tracks. Two tables: `accounts` holds facts about an Instagram account
(bio, posting rate, next fetch due), shared by everyone; `creator_targets` is one creator's view of it
(added when, disabled or not).
"""
from datetime import datetime
from typing import Dict, List, Any
from socials.db.base_storage import BaseStorage
from socials.db.postgres_util import get_postgres_connection, create_table_if_not_exists

ACCOUNTS_TABLE = "accounts"
ACCOUNT_SCHEMA = {
    "username": "TEXT PRIMARY KEY CHECK (username = lower(btrim(username)))",
    "bio": "TEXT",
    "last_scouted_at": "TIMESTAMP",
    "unavailable_at": "TIMESTAMP",
    "unavailable_reason": "TEXT",
}

# One creator's view of one account (added when, disabled or not). The account's own facts (bio, when it was last
# fetched) live in accounts and are shared by every profile that tracks it.
_ROW = (
    "SELECT a.*, t.profile_slug, t.created_at, t.disabled, t.disabled_reason, t.disabled_at "
    "FROM creator_targets t JOIN accounts a ON a.username = t.username WHERE t.profile_slug = %s"
)
_ENABLED = " AND t.disabled IS NOT TRUE"


def normalize_handle(username: Any) -> str:
    """Lower-case a handle and strip spaces and a leading @, so 'Foo' and '@foo' are the same account."""
    return (username or "").strip().lstrip("@").lower()


class InstagramTargetsStorage(BaseStorage):
    """A profile's tracked accounts. get_fetch_list decides who is worth paying to fetch.
    """
    BULK_CHUNK_SIZE = 500

    def _get_table_name(self) -> str:
        return "creator_targets"

    def _get_conflict_column(self) -> str:
        return "username"

    def _get_table_schema(self) -> Dict[str, str]:
        """Column definitions of this table; the table is created from them if it does not exist."""
        return {
            "profile_slug": "TEXT NOT NULL REFERENCES creators(slug) ON DELETE CASCADE",
            "username": "TEXT NOT NULL REFERENCES accounts(username) ON DELETE RESTRICT",
            "created_at": "TIMESTAMP NOT NULL DEFAULT NOW()",
            "disabled": "BOOLEAN DEFAULT FALSE",
            "disabled_reason": "TEXT",
            "disabled_at": "TIMESTAMP",
        }

    def _ensure(self, conn: Any, verbose: bool = False) -> None:
        """Create the accounts table, this table and any missing columns."""
        create_table_if_not_exists(conn, ACCOUNTS_TABLE, ACCOUNT_SCHEMA, verbose=verbose)
        columns = ", ".join(f'"{c}" {t}' for c, t in self._get_table_schema().items())
        with conn.cursor() as cur:
            cur.execute(f"CREATE TABLE IF NOT EXISTS creator_targets ({columns}, PRIMARY KEY (profile_slug, username))")
        conn.commit()

    def _query(self, where_extra: str, params: tuple, verbose: bool = False,
               read_only: bool = False) -> List[Dict[str, Any]]:
        """Run the shared target SELECT with extra WHERE conditions and return dict rows."""
        conn = get_postgres_connection(verbose)
        if not conn:
            return []
        try:
            if not read_only:
                self._ensure(conn, verbose)
            with conn.cursor() as cur:
                cur.execute(_ROW + where_extra, (self.profile_name, *params))
                names = [d[0] for d in cur.description]
                return [dict(zip(names, r)) for r in cur.fetchall()]
        finally:
            conn.close()

    def push_content(self, content: List[Dict[str, Any]], batch_id: str, verbose: bool = False) -> bool:
        """Add or update tracked accounts (and their account rows) from dicts with a username."""
        from socials.utils.logger_util import _log
        conn = get_postgres_connection(verbose)
        if not conn:
            return False
        try:
            self._ensure(conn, verbose)
            with conn.cursor() as cur:
                for item in content:
                    username = normalize_handle(item.get("username"))
                    if not username:
                        continue
                    facts = {
                        "bio": item.get("bio", ""),
                        "last_scouted_at": item.get("last_scouted_at") or datetime.now().isoformat(),
                    }
                    cols = ["username", *facts]
                    cur.execute(
                        f"INSERT INTO accounts ({', '.join(cols)}) VALUES ({', '.join(['%s'] * len(cols))}) "
                        "ON CONFLICT (username) DO NOTHING",
                        [username, *facts.values()],
                    )
                    cur.execute(
                        "INSERT INTO creator_targets (profile_slug, username) VALUES (%s, %s) ON CONFLICT DO NOTHING",
                        (self.profile_name, username),
                    )
            conn.commit()
            _log(f"Pushed {len(content)} targets for {self.profile_name}", verbose, log_caller_file="targets.py")
            return True
        except Exception as e:
            conn.rollback()
            _log(f"Failed to push targets: {e}", verbose, is_error=True)
            return False
        finally:
            conn.close()

    def get_active_targets(self, verbose: bool = False, read_only: bool = False) -> List[str]:
        """Usernames of this profile's accounts that are not disabled."""
        try:
            return [r["username"] for r in self._query(_ENABLED, (), verbose, read_only) if r.get("username")]
        except Exception as e:
            from socials.utils.logger_util import _log
            _log(f"Failed to fetch target accounts from DB: {e}", verbose, is_error=True)
            return []

    def get_fetch_list(self, limit: int = 100, trial_days: int = 30, idea_days: int = 90,
                       verbose: bool = False) -> List[str]:
        """The accounts worth fetching for this profile, best first, at most `limit`:
        accounts whose posts led to ideas in the last `idea_days` days that the creator did not skip, plus accounts
        added in the last `trial_days` days (their trial). Accounts behind ideas marked useful come first; ties go to
        the account fetched longest ago. Nothing is deleted: an account that stops producing just stops being fetched.
        """
        sql = """
            WITH produced AS (
                SELECT lower(p.author_handle) AS username,
                       count(*) FILTER (WHERE i.status IN ('accepted', 'scripted', 'posted')) AS useful,
                       count(*) AS ideas
                  FROM ideas i
                  JOIN learning l ON l.id = i.learning_id
                  JOIN posts p ON p.post_url = l.post_url
                 WHERE i.profile_slug = %(slug)s AND i.deleted_at IS NULL AND i.status <> 'rejected'
                   AND i.generated_at >= now() - make_interval(days => %(idea_days)s)
                 GROUP BY 1)
            SELECT t.username
              FROM creator_targets t
              JOIN accounts a ON a.username = t.username
              LEFT JOIN produced pr ON pr.username = t.username
             WHERE t.profile_slug = %(slug)s AND t.disabled IS NOT TRUE
               AND (pr.ideas > 0 OR t.created_at >= now() - make_interval(days => %(trial_days)s))
             ORDER BY coalesce(pr.useful, 0) DESC, coalesce(pr.ideas, 0) DESC, a.last_scouted_at ASC NULLS FIRST
             LIMIT %(limit)s
        """
        conn = get_postgres_connection(verbose)
        if not conn:
            return []
        try:
            self._ensure(conn, verbose)
            with conn.cursor() as cur:
                cur.execute(sql, {"slug": self.profile_name, "limit": limit, "trial_days": trial_days,
                                  "idea_days": idea_days})
                return [r[0] for r in cur.fetchall()]
        except Exception as e:
            from socials.utils.logger_util import _log
            _log(f"Failed to build the fetch list: {e}", verbose, is_error=True)
            return []
        finally:
            conn.close()

    def enable_targets(self, usernames: List[str], verbose: bool = False) -> int:
        """Track these accounts again (or for the first time) and restart their trial: disabled off, created_at
        now. They must already have rows (push_content first). Returns rows updated."""
        names = [n for n in dict.fromkeys(normalize_handle(u) for u in usernames) if n]
        if not names:
            return 0
        conn = get_postgres_connection(verbose)
        if not conn:
            return 0
        try:
            with conn.cursor() as cur:
                cur.execute("UPDATE creator_targets SET disabled = FALSE, disabled_reason = NULL, disabled_at = NULL, "
                            "created_at = NOW() WHERE profile_slug = %s AND username = ANY(%s)",
                            (self.profile_name, names))
                updated = cur.rowcount
            conn.commit()
            return updated
        except Exception as e:
            conn.rollback()
            from socials.utils.logger_util import _log
            _log(f"Failed to enable targets: {e}", verbose, is_error=True)
            return 0
        finally:
            conn.close()

    def bulk_update_last_scouted(self, usernames: List[str], verbose: bool = False, conn: Any = None) -> int:
        """Mark several accounts as visited now, in one go. Returns rows updated."""
        if not usernames:
            return 0

        owns_conn = conn is None
        try:
            if owns_conn:
                conn = get_postgres_connection(verbose)
            if not conn:
                return 0

            self._ensure(conn, verbose)

            now = datetime.now()
            usernames = list(dict.fromkeys(u for u in usernames if u))

            # one UPDATE per chunk, row counts summed (execute_values + rowcount undercounts)
            cursor = conn.cursor()
            updated = 0
            for start in range(0, len(usernames), self.BULK_CHUNK_SIZE):
                chunk = usernames[start:start + self.BULK_CHUNK_SIZE]
                cursor.execute(
                    f"UPDATE {ACCOUNTS_TABLE} SET last_scouted_at = %s WHERE username = ANY(%s)",
                    (now, chunk),
                )
                updated += max(cursor.rowcount, 0)
            conn.commit()
            cursor.close()
            if owns_conn:
                conn.close()
            return updated
        except Exception as e:
            from socials.utils.logger_util import _log
            _log(f"Failed to bulk-update last_scouted_at: {e}", verbose, is_error=True)
            return 0


    def disable_target(self, username: str, reason: str = "", verbose: bool = False) -> bool:
        """Stop fetching an account for this profile and record why. Re-enable with UPDATE creator_targets SET
        disabled = FALSE.
        """
        try:
            conn = get_postgres_connection(verbose)
            if not conn:
                return False

            self._ensure(conn, verbose)

            now = datetime.now().isoformat()
            username = normalize_handle(username)

            cursor = conn.cursor()
            cursor.execute("INSERT INTO accounts (username) VALUES (%s) ON CONFLICT DO NOTHING", (username,))
            cursor.execute(
                """
                INSERT INTO creator_targets (profile_slug, username, disabled, disabled_reason, disabled_at)
                VALUES (%s, %s, TRUE, %s, %s)
                ON CONFLICT (profile_slug, username) DO UPDATE
                    SET disabled = TRUE,
                        disabled_reason = EXCLUDED.disabled_reason,
                        disabled_at = EXCLUDED.disabled_at
                """,
                (self.profile_name, username, reason, now),
            )
            conn.commit()
            cursor.close()
            conn.close()

            from socials.utils.logger_util import _log
            _log(f"Disabled target '{username}' in DB (reason: {reason}).", verbose, log_caller_file="targets.py")
            return True
        except Exception as e:
            from socials.utils.logger_util import _log
            _log(f"Failed to disable target '{username}' in DB: {e}", verbose, is_error=True)
            return False



"""Per-idea numbers for tracking, read from the database (read-only): hook score, whether the idea was kept,
scripted or deleted, edit rate and timing. See tracking.py.
"""
import json
from datetime import datetime, timezone
from typing import Any, Dict, Iterable, List, Optional

from socials.db.postgres_util import get_postgres_connection
from socials.db.sqlite_compat import table_columns, table_exists
from socials.utils.logger_util import _log as log
import difflib
import re

_SCRIPT_COLUMNS = ("verbal_hook", "written_hook", "visual_hook", "swap_hook", "script_beats", "caption")


def _decode(value):
    if isinstance(value, str):
        try:
            return json.loads(value)
        except (json.JSONDecodeError, TypeError):
            return None
    return value


def _aware(value):
    if isinstance(value, datetime) and value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value


def _parse_ts(value) -> Optional[datetime]:
    try:
        return _aware(datetime.fromisoformat(value)) if isinstance(value, str) else None
    except ValueError:
        return None


def _hours(start: Optional[datetime], end: Optional[datetime]) -> Optional[float]:
    if not start or not end:
        return None
    return round((end - start).total_seconds() / 3600, 1)


def outcome_of(idea: Dict[str, Any]) -> str:
    if idea.get("deleted_at") or idea.get("status") == "deleted":
        return "deleted"
    if idea.get("script_id") or idea.get("status") == "scripted":
        return "scripted"
    return "undecided"


def compute_metrics(idea: Dict[str, Any]) -> Dict[str, Any]:
    """Turn one idea row (with its script, research and chat facts) into the metrics dict: ids, scores,
    outcome, edit percentage and hours between steps.
    """
    idea = {**idea, **{k: _aware(idea.get(k)) for k in ("generated_at", "script_generated_at", "research_at", "last_edit_at")}}
    scores = _decode(idea.get("scores")) or {}
    checklist = _decode(idea.get("quality_checklist")) or {}
    snapshot = checklist.get("draftSnapshot") if isinstance(checklist, dict) else None
    has_script = bool(idea.get("script_id"))
    saved_at = _parse_ts(checklist.get("savedAt")) if isinstance(checklist, dict) else None
    final_at = max(filter(None, [idea.get("script_generated_at"), idea.get("last_edit_at"), saved_at]), default=None)
    return {
        "idea_id": str(idea["id"]),
        "short_id": str(idea["id"])[:8],
        "core_topic": idea.get("core_topic") or "",
        "hook_score": scores.get("hookPotential") if isinstance(scores, dict) else None,
        "total_score": idea.get("total_score"),
        "outcome": outcome_of(idea),
        "scripted": has_script,
        "edit_pct": edit_pct(snapshot, idea) if has_script else None,
        "edit_turns": idea.get("edit_turns") or 0,
        "idea_generated_at": idea.get("generated_at"),
        "research_saved_at": idea.get("research_at"),
        "script_generated_at": idea.get("script_generated_at"),
        "hours_idea_to_script": _hours(idea.get("generated_at"), idea.get("script_generated_at")),
        "hours_research_to_script": _hours(idea.get("research_at"), idea.get("script_generated_at")),
        "hours_idea_to_final": _hours(idea.get("generated_at"), final_at) if has_script else None,
        "planned_style": (checklist.get("style") or None) if isinstance(checklist, dict) else None,
    }


def _table_exists(cur, table: str) -> bool:
    return table_exists(cur, table)


def _has_column(cur, table: str, column: str) -> bool:
    return column in table_columns(cur, table)


def fetch_ideas(profile_slug: str, since: datetime, extra_ids: Iterable[str] = (),
                verbose: bool = False) -> List[Dict[str, Any]]:
    """Read a creator's ideas since a date, plus any extra ids, with their latest script and research/chat
    timings. Returns [] if the database is unreachable.
    """
    conn = get_postgres_connection(verbose)
    if not conn:
        log("No database connection — cannot read ideas.", verbose, is_error=True)
        return []
    try:
        cur = conn.cursor()
        scores_sql = "i.scores" if _has_column(cur, "ideas", "scores") else "NULL::jsonb"
        cur.execute(
            f"""
            SELECT i.id, i.core_topic, i.total_score, {scores_sql} AS scores, i.status,
                   i.generated_at, i.deleted_at,
                   s.id AS script_id, s.generated_at AS script_generated_at, s.quality_checklist,
                   {", ".join(f"s.{c}" for c in _SCRIPT_COLUMNS)}
              FROM ideas i
              LEFT JOIN scripts s ON s.id = (
                    SELECT s2.id FROM scripts s2
                     WHERE s2.idea_id = i.id AND s2.deleted_at IS NULL
                     ORDER BY s2.generated_at DESC NULLS LAST
                     LIMIT 1
              )
             WHERE i.profile_slug = %s
               AND (i.generated_at >= %s OR i.id = ANY(%s::uuid[]))
             ORDER BY i.generated_at
            """,
            (profile_slug, since, list(extra_ids)),
        )
        names = [d[0] for d in cur.description]
        rows = [dict(zip(names, r)) for r in cur.fetchall()]
        if not rows:
            return []

        idea_ids = [str(r["id"]) for r in rows]
        script_ids = [str(r["script_id"]) for r in rows if r.get("script_id")]

        research = {}
        if _table_exists(cur, "idea_research"):
            cur.execute(
                "SELECT idea_id, created_at FROM idea_research WHERE profile_slug = %s AND idea_id = ANY(%s::uuid[])",
                (profile_slug, idea_ids),
            )
            research = {str(i): at for i, at in cur.fetchall()}

        edits = {}
        if script_ids and _table_exists(cur, "script_chats"):
            cur.execute(
                """
                SELECT script_id, count(*), max(created_at) FROM script_chats
                 WHERE profile_slug = %s AND script_id = ANY(%s::uuid[]) AND jsonb_typeof(updates) = 'object'
                 GROUP BY script_id
                """,
                (profile_slug, script_ids),
            )
            edits = {str(sid): (n, at) for sid, n, at in cur.fetchall()}
        cur.close()

        for r in rows:
            r["research_at"] = research.get(str(r["id"]))
            n, at = edits.get(str(r.get("script_id")), (0, None))
            r["edit_turns"], r["last_edit_at"] = n, at
        return rows
    except Exception as e:
        log(f"Failed to read idea metrics for {profile_slug}: {e}", verbose, is_error=True)
        return []
    finally:
        conn.close()


# ---- merged from edit_rate.py ----
SNAPSHOT_COLUMNS = {
    "targetEov": "target_eov",
    "viralArchetype": "viral_archetype",
    "contentLayer": "content_layer",
    "verbalHook": "verbal_hook",
    "writtenHook": "written_hook",
    "visualHook": "visual_hook",
    "swapHook": "swap_hook",
    "scriptBeats": "script_beats",
    "caption": "caption",
    "hashtags": "hashtags",
    "hiddenKeywords": "hidden_keywords",
    "manychatTrigger": "manychat_trigger",
    "manychatDm": "manychat_dm",
}

MEASURED_FIELDS = ("verbalHook", "writtenHook", "visualHook", "swapHook", "scriptBeats", "caption")

_TOKEN = re.compile(r"\w+|[^\w\s]")


def _decode(value):
    if isinstance(value, str) and value[:1] in "[{":
        try:
            return json.loads(value)
        except (json.JSONDecodeError, TypeError):
            return value
    return value


def draft_snapshot(record: Dict[str, Any]) -> Dict[str, Any]:
    return {key: _decode(record.get(column)) for key, column in SNAPSHOT_COLUMNS.items()}


def _flatten(value) -> str:
    value = _decode(value)
    if value is None:
        return ""
    if isinstance(value, dict):
        return " ".join(_flatten(value[k]) for k in sorted(value))
    if isinstance(value, list):
        return " ".join(_flatten(v) for v in value)
    return str(value)


def _tokens(fields: Dict[str, Any]) -> list:
    return _TOKEN.findall(" ".join(_flatten(fields.get(f)) for f in MEASURED_FIELDS).lower())


def edit_pct(snapshot: Optional[Dict[str, Any]], current: Dict[str, Any]) -> Optional[int]:
    if not isinstance(snapshot, dict):
        return None
    before = _tokens(snapshot)
    after = _tokens({key: current.get(column) for key, column in SNAPSHOT_COLUMNS.items()})
    if not before and not after:
        return None
    ratio = difflib.SequenceMatcher(None, before, after, autojunk=False).ratio()
    return round((1 - ratio) * 100)

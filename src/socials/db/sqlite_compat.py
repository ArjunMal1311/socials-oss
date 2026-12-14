"""The local database: one SQLite file used when POSTGRES_DB is unset (the default).

The storage classes write Postgres SQL. `connect()` returns a connection that looks enough like a psycopg2 one to run
that SQL on SQLite: each statement is translated on the way in (placeholders, casts, NOW(), intervals, `= ANY(list)`,
the median aggregate, column defaults), JSON and dates are converted both ways, and psycopg2 `sql.SQL` objects are
rendered to text. SQLite has one writer at a time, which is fine for one person running the pipeline; for parallel
jobs set POSTGRES_DB.
"""
import json
import os
import re
import sqlite3
import statistics
from datetime import date, datetime, timezone
from typing import Any, Iterable, List, Optional, Tuple

from psycopg2 import sql as pgsql
from psycopg2.extras import Json

# Text form every timestamp is stored in (UTC), so comparing strings orders them correctly.
TS_FORMAT = "%Y-%m-%dT%H:%M:%f"
NOW_SQL = f"strftime('{TS_FORMAT}', 'now')"
UUID_SQL = ("(lower(hex(randomblob(4))) || '-' || lower(hex(randomblob(2))) || '-4' || substr(lower(hex(randomblob(2))), 2)"
            " || '-' || substr('89ab', 1 + (abs(random()) % 4), 1) || substr(lower(hex(randomblob(2))), 2)"
            " || '-' || lower(hex(randomblob(6))))")


def default_path() -> str:
    from socials.utils.paths import get_project_root
    return os.getenv("SOCIALS_DB_PATH") or os.path.join(get_project_root(), "data", "socials.db")


# ── values in and out ──────────────────────────────────────────────────────────────────────────────────────────

def _store_datetime(value: datetime) -> str:
    if value.tzinfo is not None:
        value = value.astimezone(timezone.utc).replace(tzinfo=None)
    return value.isoformat(timespec="microseconds")


def _load_datetime(raw: bytes, aware: bool) -> Any:
    text = raw.decode()
    try:
        value = datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError:
        return text
    if value.tzinfo is not None:
        value = value.astimezone(timezone.utc).replace(tzinfo=None)
    return value.replace(tzinfo=timezone.utc) if aware else value


def _load_json(raw: bytes) -> Any:
    text = raw.decode()
    try:
        return json.loads(text)
    except ValueError:
        return text


sqlite3.register_adapter(dict, lambda v: json.dumps(v, default=str))
sqlite3.register_adapter(list, lambda v: json.dumps(v, default=str))
sqlite3.register_adapter(Json, lambda v: json.dumps(v.adapted, default=str))
sqlite3.register_adapter(datetime, _store_datetime)
sqlite3.register_adapter(date, lambda v: v.isoformat())
sqlite3.register_converter("JSONB", _load_json)
sqlite3.register_converter("JSON", _load_json)
sqlite3.register_converter("TIMESTAMP", lambda raw: _load_datetime(raw, aware=False))
sqlite3.register_converter("TIMESTAMPTZ", lambda raw: _load_datetime(raw, aware=True))
sqlite3.register_converter("BOOLEAN", lambda raw: raw not in (b"0", b"", b"false", b"FALSE"))
sqlite3.register_converter("UUID", lambda raw: raw.decode())


def _regexp(pattern: Any, value: Any) -> bool:
    """`value REGEXP pattern`, case-insensitive like Postgres `~*` (the only regex match the SQL uses)."""
    return value is not None and re.search(str(pattern), str(value), re.IGNORECASE) is not None


class _Median:
    def __init__(self) -> None:
        self.values: List[float] = []

    def step(self, value: Any) -> None:
        if value is not None:
            self.values.append(float(value))

    def finalize(self) -> Optional[float]:
        return statistics.median(self.values) if self.values else None


# ── SQL text ───────────────────────────────────────────────────────────────────────────────────────────────────

def render(query: Any) -> str:
    """psycopg2 sql.Composable -> plain SQL text (identifiers double-quoted, placeholders as %s)."""
    if isinstance(query, str):
        return query
    if isinstance(query, pgsql.Composed):
        return "".join(render(part) for part in query.seq)
    if isinstance(query, pgsql.SQL):
        return query.string
    if isinstance(query, pgsql.Identifier):
        return ".".join('"' + s.replace('"', '""') + '"' for s in query.strings)
    if isinstance(query, pgsql.Placeholder):
        return f"%({query.name})s" if query.name else "%s"
    if isinstance(query, pgsql.Literal):
        value = query.wrapped
        if value is None:
            return "NULL"
        if isinstance(value, bool):
            return "1" if value else "0"
        if isinstance(value, (int, float)):
            return str(value)
        return "'" + str(value).replace("'", "''") + "'"
    raise TypeError(f"cannot render {type(query).__name__} for SQLite")


_INTERVAL = re.compile(
    r"(?:\(\s*now\(\)\s+AT\s+TIME\s+ZONE\s+'utc'\s*\)|now\(\)(?:\s+AT\s+TIME\s+ZONE\s+'utc')?)\s*-\s*(?:make_interval\(\s*days\s*=>\s*(%\(\w+\)s|%s)\s*\)"
    r"|INTERVAL\s+'(\d+)\s+(hours?|days?|minutes?)')",
    re.IGNORECASE,
)
_REWRITES: List[Tuple[re.Pattern, str]] = [
    (re.compile(r"DEFAULT\s+now\(\)", re.IGNORECASE), f"DEFAULT ({NOW_SQL})"),
    (re.compile(r"DEFAULT\s+gen_random_uuid\(\)", re.IGNORECASE), f"DEFAULT {UUID_SQL}"),
    (re.compile(r"percentile_cont\(\s*0?\.5\s*\)\s+WITHIN\s+GROUP\s*\(\s*ORDER\s+BY\s+([\w.]+)\s*\)", re.IGNORECASE),
     r"median(\1)"),
    (re.compile(r"::\w+(\[\])?"), ""),
    (re.compile(r"\bjsonb_typeof\(", re.IGNORECASE), "json_type("),
    (re.compile(r"\bbtrim\(", re.IGNORECASE), "trim("),
    (re.compile(r"\s~\*\s"), " REGEXP "),
    (re.compile(r"\bnow\(\)", re.IGNORECASE), NOW_SQL),
]
_PLACEHOLDER = re.compile(r"%\((\w+)\)s|%s|%%")
_ANY_OPEN = re.compile(r"=\s*ANY\(\s*$", re.IGNORECASE)
_CLOSE = re.compile(r"\s*\)")


def _interval(match: re.Match) -> str:
    param, amount, unit = match.group(1), match.group(2), match.group(3)
    if param:
        return f"strftime('{TS_FORMAT}', 'now', '-' || {param} || ' days')"
    unit = unit.lower().rstrip("s") + "s"
    return f"strftime('{TS_FORMAT}', 'now', '-{int(amount)} {unit}')"


def translate(query: str, params: Any = None) -> Tuple[str, Any]:
    """Postgres SQL + psycopg2 params -> SQLite SQL + sqlite3 params. `col = ANY(%s)` with a list becomes
    `col IN (?, ?, ...)`."""
    text = _INTERVAL.sub(_interval, query)
    for pattern, repl in _REWRITES:
        text = pattern.sub(repl, text)
    if params is None:
        return text, ()

    named = isinstance(params, dict)
    values = None if named else list(params)
    out: List[str] = []
    flat: List[Any] = []
    pos = index = 0
    for m in _PLACEHOLDER.finditer(text):
        if m.start() < pos:
            continue
        chunk = text[pos:m.start()]
        pos = m.end()
        if m.group(0) == "%%":
            out.append(chunk + "%")
        elif m.group(1):
            out.append(chunk + ":" + m.group(1))
        else:
            value = values[index]
            index += 1
            opened = _ANY_OPEN.search(chunk)
            if opened and isinstance(value, (list, tuple, set)):
                items = [v if isinstance(v, (int, float, str)) else str(v) for v in value]
                out.append(chunk[:opened.start()] + ("IN (" + ", ".join("?" for _ in items) + ")" if items else "IN (NULL)"))
                closing = _CLOSE.match(text, pos)
                if closing:
                    pos = closing.end()
                flat.extend(items)
            else:
                out.append(chunk + "?")
                flat.append(value)
    out.append(text[pos:])
    return "".join(out), (params if named else tuple(flat))


# ── connection and cursor ──────────────────────────────────────────────────────────────────────────────────────

class Cursor:
    def __init__(self, raw: sqlite3.Cursor) -> None:
        self._raw = raw
        self._summed: Optional[int] = None

    def execute(self, query: Any, params: Any = None) -> "Cursor":
        text, values = translate(render(query), params)
        self._summed = None
        self._raw.execute(text, values)
        return self

    def executemany(self, query: Any, seq: Iterable[Any]) -> "Cursor":
        total = 0
        for params in seq:
            self.execute(query, params)
            total += max(self._raw.rowcount, 0)
        self._summed = total
        return self

    @property
    def rowcount(self) -> int:
        return self._summed if self._summed is not None else self._raw.rowcount

    @property
    def description(self) -> Any:
        return self._raw.description

    def fetchone(self) -> Any:
        return self._raw.fetchone()

    def fetchall(self) -> List[Any]:
        return self._raw.fetchall()

    def fetchmany(self, size: int = 1) -> List[Any]:
        return self._raw.fetchmany(size)

    def __iter__(self):
        return iter(self._raw)

    def close(self) -> None:
        self._raw.close()

    def __enter__(self) -> "Cursor":
        return self

    def __exit__(self, *exc: Any) -> None:
        self.close()


class Connection:
    """The part of a psycopg2 connection the storage classes use."""

    def __init__(self, path: str) -> None:
        if path != ":memory:":
            os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
        self.path = path
        self._raw = sqlite3.connect(path, timeout=60, detect_types=sqlite3.PARSE_DECLTYPES)
        self._raw.create_aggregate("median", 1, _Median)
        self._raw.create_function("regexp", 2, _regexp, deterministic=True)
        self._raw.execute("PRAGMA journal_mode=WAL")
        self.closed = 0

    def cursor(self) -> Cursor:
        return Cursor(self._raw.cursor())

    def commit(self) -> None:
        self._raw.commit()

    def rollback(self) -> None:
        self._raw.rollback()

    def close(self) -> None:
        if not self.closed:
            self._raw.close()
            self.closed = 1

    def __enter__(self) -> "Connection":
        return self

    def __exit__(self, exc_type: Any, *exc: Any) -> None:
        if exc_type is None:
            self.commit()
        else:
            self.rollback()


def connect(path: Optional[str] = None) -> Connection:
    return Connection(path or default_path())


def is_sqlite(conn_or_cursor: Any) -> bool:
    return isinstance(conn_or_cursor, (Connection, Cursor))


def table_columns(cur: Any, table: str) -> List[str]:
    """Column names of a table on either database (empty when the table does not exist)."""
    if is_sqlite(cur):
        cur.execute(f'PRAGMA table_info("{table}")')
        return [row[1] for row in cur.fetchall()]
    cur.execute("SELECT column_name FROM information_schema.columns WHERE table_name = %s", (table,))
    return [row[0] for row in cur.fetchall()]


def table_exists(cur: Any, table: str) -> bool:
    if is_sqlite(cur):
        cur.execute("SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = %s", (table,))
        return cur.fetchone() is not None
    cur.execute("SELECT to_regclass(%s) IS NOT NULL", (f"public.{table}",))
    return bool(cur.fetchone()[0])

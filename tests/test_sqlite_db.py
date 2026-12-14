"""The local SQLite database: the Postgres SQL the storage classes write is translated correctly, and the whole
demo loop (tables, profile, refresh, learning, ideas, script) runs on a fresh SQLite file."""
import os
import subprocess
import sys
from datetime import datetime, timedelta, timezone

import pytest
from psycopg2 import sql as pgsql

from socials.db import sqlite_compat as sc

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def test_placeholders_casts_and_lists():
    text, params = sc.translate("SELECT id::text FROM ideas WHERE slug = %s AND status = ANY(%s) AND x LIKE %s",
                                ("a", ["new", "accepted"], "ab%"))
    assert text == "SELECT id FROM ideas WHERE slug = ? AND status IN (?, ?) AND x LIKE ?"
    assert params == ("a", "new", "accepted", "ab%")


def test_empty_list_matches_nothing():
    text, params = sc.translate("SELECT 1 WHERE id = ANY(%s::uuid[]) AND a = %s", ([], 1))
    assert "IN (NULL)" in text and params == (1,)


def test_named_params_and_intervals():
    text, params = sc.translate(
        "WHERE l.created_at >= (now() AT TIME ZONE 'utc') - make_interval(days => %(days)s) AND s = %(slug)s",
        {"days": 7, "slug": "x"})
    assert ":days" in text and ":slug" in text and "AT TIME ZONE" not in text and "make_interval" not in text
    assert params == {"days": 7, "slug": "x"}
    text, _ = sc.translate("created_at >= NOW() - INTERVAL '24 hours'")
    assert "'-24 hours'" in text


def test_defaults_median_and_regex():
    text, _ = sc.translate('"id" UUID PRIMARY KEY DEFAULT gen_random_uuid(), "at" TIMESTAMPTZ DEFAULT NOW()')
    assert "gen_random_uuid" not in text and "NOW()" not in text
    text, _ = sc.translate("percentile_cont(0.5) WITHIN GROUP (ORDER BY num_of_views) AS med")
    assert text == "median(num_of_views) AS med"
    text, _ = sc.translate("AND NOT (a || b) ~* %s", ("x",))
    assert "REGEXP ?" in text


def test_composed_sql_renders():
    q = pgsql.SQL("INSERT INTO {} ({}) VALUES ({})").format(
        pgsql.Identifier("posts"), pgsql.SQL(", ").join(map(pgsql.Identifier, ["a", "b"])),
        pgsql.SQL(", ").join(pgsql.Placeholder() for _ in range(2)))
    assert sc.render(q) == 'INSERT INTO "posts" ("a", "b") VALUES (%s, %s)'


def test_values_round_trip(tmp_path):
    conn = sc.connect(str(tmp_path / "t.db"))
    cur = conn.cursor()
    cur.execute('CREATE TABLE t (id UUID PRIMARY KEY DEFAULT gen_random_uuid(), data JSONB, ok BOOLEAN DEFAULT FALSE,'
                ' at TIMESTAMPTZ DEFAULT NOW(), local TIMESTAMP, n INTEGER)')
    aware = datetime(2026, 1, 2, 3, 4, 5, tzinfo=timezone.utc)
    cur.execute("INSERT INTO t (data, ok, local, n) VALUES (%s, %s, %s, %s)", ({"a": [1, 2]}, True, aware, 5))
    cur.execute("INSERT INTO t (n) VALUES (%s)", (6,))
    conn.commit()
    cur.execute("SELECT id, data, ok, at, local FROM t ORDER BY n")
    first, second = cur.fetchall()
    assert len(first[0]) == 36 and first[0] != second[0]
    assert first[1] == {"a": [1, 2]} and first[2] is True and second[2] is False
    assert first[3].tzinfo is not None and abs(first[3] - datetime.now(timezone.utc)) < timedelta(minutes=1)
    assert first[4] == aware.replace(tzinfo=None)
    cur.execute("SELECT count(*) FROM t WHERE at >= now() - make_interval(days => %s)", (1,))
    assert cur.fetchone()[0] == 2
    conn.close()


def test_demo_runs_twice_on_a_fresh_sqlite_file(tmp_path):
    env = {**os.environ, "POSTGRES_DB": "", "SOCIALS_DB_PATH": str(tmp_path / "socials.db"),
           "PYTHONPATH": os.path.join(ROOT, "src")}
    for _ in range(2):
        out = subprocess.run([sys.executable, "-m", "socials.cli", "demo"], cwd=ROOT, env=env,
                             capture_output=True, text=True, timeout=300)
        logs = out.stdout + out.stderr
        assert out.returncode == 0, logs[-4000:]
        assert "socials demo ok" in out.stdout
        assert "syntax error" not in logs and "no such" not in logs
    assert (tmp_path / "socials.db").exists()


@pytest.mark.parametrize("unset", ["", "  "])
def test_blank_postgres_url_means_sqlite(unset, tmp_path, monkeypatch):
    from socials.db.postgres_util import get_postgres_connection, using_postgres
    monkeypatch.setenv("POSTGRES_DB", unset)
    monkeypatch.setenv("SOCIALS_DB_PATH", str(tmp_path / "x.db"))
    assert not using_postgres()
    conn = get_postgres_connection()
    assert sc.is_sqlite(conn)
    conn.close()

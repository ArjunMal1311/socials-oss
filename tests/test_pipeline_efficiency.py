import json
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import MagicMock, patch


from socials.db.learning import InstagramLearningStorage
from socials.db.posts import InstagramPostsStorage
from socials.db.targets import InstagramTargetsStorage
from socials.pipeline.refresh.apify_ingest_utils import run_apify_refresh


def _capture_select(storage_cls, method, profile="p"):
    seen = {}

    def _fake_select(conn, table, where_clause="", params=(), verbose=False, columns=None):
        seen.update(table=table, where_clause=where_clause, params=params, columns=columns)
        return [{"post_url": "https://www.instagram.com/p/AAA/"}]

    with patch("socials.db.postgres_util.get_postgres_connection", return_value=MagicMock()), \
         patch("socials.db.postgres_util.create_table_if_not_exists", return_value=True), \
         patch("socials.db.postgres_util.select_data", side_effect=_fake_select), \
         patch(f"{storage_cls.__module__}.get_postgres_connection", return_value=MagicMock(), create=True), \
         patch(f"{storage_cls.__module__}.create_table_if_not_exists", return_value=True, create=True), \
         patch(f"{storage_cls.__module__}.select_data", side_effect=_fake_select, create=True):
        result = getattr(storage_cls(profile), method)(False)

    return seen, result


def test_processed_urls_projects_one_column_and_stays_cross_profile():
    seen, result = _capture_select(InstagramLearningStorage, "get_all_processed_urls")

    assert seen["columns"] == ["post_url"], "must not SELECT * a 32 MB table for one column"
    assert seen["where_clause"] == "", "dedup set must stay cross-profile"
    assert result == ["https://www.instagram.com/p/AAA/"]


def test_scouted_urls_projects_one_column_and_is_global():
    seen, _ = _capture_select(InstagramPostsStorage, "get_all_scouted_urls")

    assert seen["columns"] == ["post_url"]
    assert not seen["where_clause"], "post_url is the key of posts, so dedup must see every creator's posts"


def test_learning_fetcher_never_ships_raw_data():
    from socials.db.learning import _UNREVIEWED

    selected = _UNREVIEWED.split("FROM learning l")[0]
    assert "raw_data" not in selected
    assert "long_explanation" not in selected
    for required in ("l.id", "l.post_url", "l.caption", "l.score", "l.short_explanation", "l.tool_data"):
        assert required in selected, f"{required} is read but not selected"


def test_select_data_projection_is_identifier_quoted():
    from socials.db import postgres_util

    cursor = MagicMock()
    cursor.description = [("post_url",)]
    cursor.fetchall.return_value = [("u",)]
    conn = MagicMock()
    conn.cursor.return_value = cursor

    postgres_util.select_data(conn, "tbl", "a = %s", ("x",), columns=["post_url", "caption"])

    rendered = repr(cursor.execute.call_args[0][0])
    assert "Identifier('post_url')" in rendered
    assert "Identifier('caption')" in rendered
    assert "SQL('*')" not in rendered, "must not fall back to SELECT * when columns are given"


def test_bulk_update_last_scouted_dedupes_usernames():
    conn = MagicMock()
    cursor = conn.cursor.return_value
    cursor.rowcount = 2

    with patch("socials.db.targets.get_postgres_connection", return_value=conn), \
         patch("socials.db.targets.create_table_if_not_exists", return_value=True):
        updated = InstagramTargetsStorage("p").bulk_update_last_scouted(["a", "b", "a", None, ""], verbose=False)

    updates = [c[0] for c in cursor.execute.call_args_list if c[0][0].startswith("UPDATE accounts")]
    assert len(updates) == 1 and updated == 2
    assert updates[0][1][1] == ["a", "b"], "a repeated username makes the UPDATE non-deterministic"


def test_bulk_update_last_scouted_noop_on_empty():
    with patch("socials.db.targets.get_postgres_connection") as conn:
        assert InstagramTargetsStorage("p").bulk_update_last_scouted([], verbose=False) == 0
        conn.assert_not_called(), "must not open a connection for an empty list"


def _dataset(tmp_path):
    def stamp(days_ago):
        return (datetime.now(timezone.utc) - timedelta(days=days_ago)).isoformat().replace("+00:00", "Z")

    def post(slug, days_ago, likes=5000):
        return {
            "url": f"https://www.instagram.com/p/{slug}/",
            "caption": "c", "timestamp": stamp(days_ago), "type": "Video",
            "videoUrl": "https://cdn.example/v.mp4", "likesCount": likes, "commentsCount": 1,
        }

    dataset = [
        {"username": "due_a", "followersCount": 1000, "latestPosts": [
            post("FRESH1", 0.5),
            post("FRESH2", 3),
            post("OLD1", 9),
            post("SEEN1", 1),
        ]},
        {"username": "due_b", "followersCount": 2000, "latestPosts": [post("FRESH3", 2), post("WEAK1", 1, likes=3)]},  # WEAK1 is not top content
        {"username": "not_due", "followersCount": 3000, "latestPosts": [post("FRESH4", 1)]},
    ]
    path = tmp_path / "dataset.json"
    path.write_text(json.dumps(dataset), encoding="utf-8")
    return path


def _run(tmp_path, **extra):
    targets_storage = MagicMock()
    targets_storage.get_active_targets.return_value = ["due_a", "due_b"]   # not_due is not a target

    posts_storage = MagicMock()
    posts_storage.get_all_scouted_urls.return_value = ["https://www.instagram.com/p/SEEN1/"]
    posts_storage.push_content.return_value = True

    def _get_storage(platform, profile, kind, verbose=False):
        return targets_storage if kind == "targets" else posts_storage

    args = SimpleNamespace(
        profile="p", verbose=False, from_file=str(_dataset(tmp_path)), max_post_age_days=4,
        **extra,
    )

    with patch("socials.pipeline.refresh.apify_ingest_utils.get_storage", side_effect=_get_storage):
        run_apify_refresh(args, {})

    return targets_storage, posts_storage


def test_dry_run_writes_absolutely_nothing(tmp_path):
    targets_storage, posts_storage = _run(tmp_path, dry_run=True)

    posts_storage.push_content.assert_not_called()
    targets_storage.bulk_update_last_scouted.assert_not_called()


def test_real_run_pushes_exactly_the_fresh_unseen_posts(tmp_path):
    targets_storage, posts_storage = _run(tmp_path, dry_run=False)

    pushed = posts_storage.push_content.call_args[0][0]
    urls = sorted(p["post_url"].rsplit("/", 2)[-2] for p in pushed)
    assert urls == ["FRESH1", "FRESH2", "FRESH3"], (
        "not_due's post must be filtered out, OLD1 by the age filter, SEEN1 by dedup, WEAK1 by the bar"
    )
    targets_storage.bulk_update_last_scouted.assert_called_once_with(["due_a", "due_b"], verbose=False)


def test_pending_posts_query_is_permissive_about_unknown_dates():
    captured = {}
    cursor = MagicMock()
    cursor.description = [("post_url",)]
    cursor.fetchall.return_value = []
    conn = MagicMock()
    conn.cursor.return_value = cursor

    def _record(query, params):
        captured["sql"] = repr(query)
        captured["params"] = params

    cursor.execute.side_effect = _record

    with patch("socials.db.postgres_util.get_postgres_connection", return_value=conn), \
         patch("socials.db.postgres_util.create_table_if_not_exists", return_value=True):
        InstagramPostsStorage("p").get_pending_posts(cutoff=datetime.now(timezone.utc), verbose=False)

    sql_text = captured["sql"]
    assert "posted_at IS NULL OR" in sql_text
    assert "NOT EXISTS" in sql_text
    assert "l.profile_slug" not in sql_text
    assert "raw_data" not in sql_text

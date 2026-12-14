from unittest.mock import MagicMock

from socials.db import learning as learning_reviews
from socials.db.learning import InstagramLearningStorage
from socials.db.posts import InstagramPostsStorage
from socials.db.targets import InstagramTargetsStorage, normalize_handle


def _conn(rows=None, description=("id", "profile_slug")):
    cur = MagicMock()
    cur.description = [(c,) for c in description]
    cur.fetchall.return_value = rows or []
    cur.rowcount = len(rows or [])
    conn = MagicMock()
    conn.cursor.return_value.__enter__.return_value = cur
    return conn, cur


def test_unreviewed_query_is_scoped_to_the_creators_tracked_accounts_and_own_reviews():
    sql = learning_reviews._UNREVIEWED
    assert "JOIN creator_targets t ON t.username = p.author_handle AND t.profile_slug = %(slug)s" in sql
    assert "t.disabled IS NOT TRUE" in sql
    assert "learning_reviews r WHERE r.profile_slug = %(slug)s AND r.learning_id = l.id" in sql


def test_fetch_unreviewed_passes_slug_and_age_and_marks_rows_unapproved():
    conn, cur = _conn([("L1", "a"), ("L2", "a")])

    rows = learning_reviews.fetch_unreviewed_learnings(conn, "a", max_age_days=7)

    params = cur.execute.call_args[0][1]
    assert params == {"slug": "a", "days": 7}
    assert [r["id"] for r in rows] == ["L1", "L2"]
    assert all(r["approved"] is False for r in rows)


def test_record_reviews_inserts_one_row_per_learning_for_that_creator():
    conn, cur = _conn()

    learning_reviews.record_reviews(conn, "a", ["L1", "L2", "L1"])

    calls = [c[0] for c in cur.execute.call_args_list]
    assert all("INSERT INTO learning_reviews" in sql and "ON CONFLICT DO NOTHING" in sql for sql, _ in calls)
    assert [params for _, params in calls] == [("a", "L1"), ("a", "L2")]
    conn.commit.assert_called_once()


def test_record_reviews_with_nothing_to_record_does_not_touch_the_database():
    conn, cur = _conn()

    assert learning_reviews.record_reviews(conn, "a", []) == 0
    cur.execute.assert_not_called()


def test_record_reviews_rolls_back_and_reports_zero_on_failure():
    conn, cur = _conn()
    cur.execute.side_effect = RuntimeError("boom")

    assert learning_reviews.record_reviews(conn, "a", ["L1"]) == 0
    conn.rollback.assert_called_once()


def test_a_learning_has_no_owner_and_no_approved_flag():
    schema = InstagramLearningStorage("a")._get_table_schema()

    assert "profile_slug" not in schema and "approved" not in schema
    assert "learned_for" in schema
    assert "UNIQUE" in schema["post_url"], "one learning per post, whoever tracks the account"


def test_handles_are_normalised_so_accounts_are_shared_across_creators():
    assert normalize_handle("  @Some_Account ") == "some_account"
    assert normalize_handle(None) == ""


def test_posts_belong_to_an_account_not_to_a_creator():
    schema = InstagramPostsStorage("a")._get_table_schema()
    mapped = InstagramPostsStorage("a")._map_post_data({"post_url": "https://www.instagram.com/reel/x/", "author_name": "@Some_Account"}, "b")

    assert "profile_slug" not in schema and "profile_slug" not in mapped
    assert mapped["author_handle"] == "some_account"


def test_targets_are_per_creator_and_account_facts_are_shared():
    schema = InstagramTargetsStorage("a")._get_table_schema()

    for per_creator in ("profile_slug", "created_at", "disabled", "disabled_reason"):
        assert per_creator in schema
    for shared in ("bio", "last_scouted_at"):
        assert shared not in schema, f"{shared} belongs on accounts"

from datetime import datetime, timedelta

from socials.pipeline.learn import instagram_learning as il
from socials.utils.source_quality import Bar


def _post(code, author="t", likes=5000, multiple=None):
    return {"post_url": f"https://www.instagram.com/reel/{code}/", "profile_name": author,
            "num_of_likes": likes, "views_multiple": multiple, "num_of_views": 50_000}


def test_select_keeps_new_strong_posts_by_targets_strongest_first(monkeypatch):
    monkeypatch.setattr(il, "post_url_to_posted_at", lambda url: datetime.utcnow() - timedelta(days=1))
    posts = [_post("done"), _post("stranger", author="x"), _post("weak", likes=3),
             _post("good", multiple=2.0), _post("best", multiple=5.0)]
    chosen = il.select_posts(posts, {"https://www.instagram.com/reel/done/"}, {"t"}, 4, Bar(), None)
    assert [p["post_url"].split("/")[-2] for p in chosen] == ["best", "good"]


def test_select_drops_old_posts_and_applies_the_limit(monkeypatch):
    ages = {"old": 10, "a": 1, "b": 1}
    monkeypatch.setattr(il, "post_url_to_posted_at",
                        lambda url: datetime.utcnow() - timedelta(days=ages[url.split("/")[-2]]))
    chosen = il.select_posts([_post("old"), _post("a"), _post("b")], set(), {"t"}, 4, None, 1)
    assert len(chosen) == 1 and chosen[0]["post_url"].split("/")[-2] in {"a", "b"}


class _Storage:
    def __init__(self, push_ok=True):
        self.pushed, self.push_ok = [], push_ok

    def get_all_processed_urls(self, verbose=False):
        return []

    def push_content(self, items, batch_id, verbose=False):
        self.pushed += items
        return self.push_ok


def _ctx(post, **over):
    return {"post": post, "post_url": post["post_url"], "prompt": "p", "parts": None, "video_path": None,
            "media_path": None, "media_urls": ["https://cdn/x.mp4"], "cdn_link": None, "caption": "",
            "media_available": True, **over}


def _run(monkeypatch, answers, storage, posts=None):
    posts = posts or [_post("a"), _post("b")]
    monkeypatch.setattr(il, "load_posts_from_db", lambda *a, **k: posts)
    monkeypatch.setattr(il, "post_url_to_posted_at", lambda url: datetime.utcnow())
    monkeypatch.setattr(il, "_prepare_post", lambda post, *a: _ctx(post))
    monkeypatch.setattr(il, "_explain", lambda ctx, model: answers.get(ctx["post_url"].split("/")[-2]))
    monkeypatch.setattr(il, "_redownload_media", lambda ctx, *a: None)
    return il.process_instagram_learning("p", ["t"], "prompt", "m", storage, posts_storage=object())


def test_only_answered_posts_are_stored_and_counted(monkeypatch):
    storage = _Storage()
    assert _run(monkeypatch, {"a": '{"short_explanation": "s"}', "b": None}, storage) == (2, 1)
    assert [i["post_url"].split("/")[-2] for i in storage.pushed] == ["a"]


def test_a_failed_db_push_is_not_counted_as_done(monkeypatch):
    assert _run(monkeypatch, {"a": "{}", "b": "{}"}, _Storage(push_ok=False)) == (2, 0)


def test_failed_remote_media_call_is_retried_once_with_a_local_download(monkeypatch):
    storage = _Storage()
    post = _post("a")
    monkeypatch.setattr(il, "load_posts_from_db", lambda *a, **k: [post])
    monkeypatch.setattr(il, "post_url_to_posted_at", lambda url: datetime.utcnow())
    monkeypatch.setattr(il, "_prepare_post", lambda *a: _ctx(post, media_urls=["https://cdn/expired.mp4"]))
    monkeypatch.setattr(il, "_redownload_media", lambda c, *a: _ctx(post, media_urls=None, video_path="/tmp/a.mp4"))
    monkeypatch.setattr(il, "_explain", lambda c, m: "{}" if c.get("video_path") else None)
    assert il.process_instagram_learning("p", ["t"], "prompt", "m", storage, posts_storage=object()) == (1, 1)

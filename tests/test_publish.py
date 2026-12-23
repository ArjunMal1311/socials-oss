"""Posting: nothing goes out without --yes, never twice, never to another account, and trial or main is never guessed."""
import json

import pytest

from socials.reels.publish import graph_publish as ig
from socials.reels.publish import publish_reels as pr
from socials.reels.publish import quick_tunnel

AUTH = {"token": "t", "user_id": "1", "username": "me", "left": 5}


@pytest.fixture
def api(monkeypatch, tmp_path):
    """A stand-in for Instagram: records what is sent, posts nothing."""
    calls = []
    monkeypatch.setenv("PUBLISH_DIR", str(tmp_path / "publish"))
    monkeypatch.setattr(pr, "_sign_in", lambda profile: dict(AUTH))
    monkeypatch.setattr(pr, "_log_reel", lambda *a: calls.append(("log", a[2])))
    monkeypatch.setattr(ig, "create_reel_container", lambda a, caption, trial, *r: calls.append(("create", trial)) or {"id": "C", "uri": "u"})
    monkeypatch.setattr(ig, "upload_file", lambda *a: None)
    monkeypatch.setattr(ig, "wait_finished", lambda *a: {"status_code": "FINISHED"})
    monkeypatch.setattr(ig, "container_status", lambda *a: {"status_code": "FINISHED"})
    monkeypatch.setattr(ig, "publish_container", lambda a, c: calls.append(("publish", c)) or "M")
    monkeypatch.setattr(ig, "media_info", lambda *a: {"permalink": "https://www.instagram.com/reel/X/"})
    return calls


def _reel(tmp_path, name="a", profile="p", **pack):
    out = tmp_path / "publish" / profile
    out.mkdir(parents=True, exist_ok=True)
    (out / f"{name}.mp4").touch()
    (out / f"{name}.post.json").write_text(json.dumps({"caption": "c", "label": "l", "post_as": "trial", **pack}))
    return out / name


def test_without_yes_nothing_is_posted(api, tmp_path, capsys):
    _reel(tmp_path)
    assert pr.main(["p", "run"]) == 0 and api == [] and "Nothing posted" in capsys.readouterr().out


@pytest.mark.parametrize("post_as,sent", [("main", None), ("trial", "MANUAL"), ("trial_auto", "SS_PERFORMANCE")])
def test_a_reel_is_posted_once_where_its_pack_says(api, tmp_path, post_as, sent):
    base = _reel(tmp_path, post_as=post_as)
    for _ in range(2):
        assert pr.main(["p", "run", "--yes", "--resumable"]) == 0
    assert api == [("create", sent), ("publish", "C"), ("log", "https://www.instagram.com/reel/X/")]
    posted = json.loads((base.parent / "a.posted.json").read_text())
    assert posted["media_id"] == "M" and posted["username"] == "me" and not (base.parent / "a.publishing.json").exists()


@pytest.mark.parametrize("pack,why", [({"post_as": None}, "post_as"), ({"caption": " "}, "no caption"), ({"label": ""}, "no label"),
                                      ({"caption": "x" * 2201}, "2201 characters")])
def test_an_incomplete_pack_is_held(api, tmp_path, capsys, pack, why):
    _reel(tmp_path, **pack)
    assert pr.main(["p", "run", "--yes", "--resumable"]) == 0
    assert api == [] and why in capsys.readouterr().out


def test_an_interrupted_run_is_finished_not_posted_again(api, tmp_path, monkeypatch):
    base = _reel(tmp_path)
    (base.parent / "a.publishing.json").write_text(json.dumps({"container_id": "OLD", "post_as": "trial", "caption": "c"}))
    pr.main(["p", "run", "--yes", "--resumable"])
    assert api[0] == ("publish", "OLD")
    (base.parent / "a.posted.json").unlink()
    (base.parent / "a.publishing.json").write_text(json.dumps({"container_id": "OLD", "post_as": "trial", "caption": "c"}))
    api.clear()
    monkeypatch.setattr(ig, "container_status", lambda *a: {"status_code": "PUBLISHED"})
    pr.main(["p", "run", "--yes", "--resumable"])
    assert api == [] and (base.parent / "a.posted.json").exists()


def test_an_unfinished_upload_is_not_reused_after_the_pack_changed(api, tmp_path):
    base = _reel(tmp_path, post_as="trial")
    (base.parent / "a.publishing.json").write_text(json.dumps({"container_id": "OLD", "post_as": "main", "caption": "c"}))
    pr.main(["p", "run", "--yes", "--resumable"])
    assert api[:2] == [("create", "MANUAL"), ("publish", "C")]


def test_a_refused_trial_fails_and_is_not_posted_normally(api, tmp_path, monkeypatch):
    def refuse(*a):
        raise ig.GraphError("trial reels are not available")
    monkeypatch.setattr(ig, "create_reel_container", refuse)
    base = _reel(tmp_path)
    assert pr.main(["p", "run", "--yes", "--resumable"]) == 1
    assert api == [] and not (base.parent / "a.posted.json").exists()


def test_each_account_only_sees_its_own_reels_and_token(tmp_path, monkeypatch):
    monkeypatch.setenv("PUBLISH_DIR", str(tmp_path / "publish"))
    _reel(tmp_path, "mine", "one")
    _reel(tmp_path, "theirs", "two")
    assert [r["name"] for r in pr.find_renders("one")] == ["mine"]
    assert ig.env_names("my-niche") == {"token": "IG_ACCESS_TOKEN_MY_NICHE", "user": "IG_USER_ID_MY_NICHE"}
    monkeypatch.setattr(ig, "get_project_root", lambda: str(tmp_path))
    monkeypatch.setenv("INSTAGRAM_AUTH_DIR", str(tmp_path / "auth"))
    monkeypatch.setenv("IG_ACCESS_TOKEN_ONE", "secret")
    monkeypatch.setenv("IG_USER_ID_ONE", "9")
    assert ig.configured("one") and not ig.configured("two")
    assert ig.load_token("one") == {"token": "secret", "user_id": "9"}
    assert (tmp_path / "auth" / "one.token.json").stat().st_mode & 0o077 == 0
    with pytest.raises(ig.GraphError, match="IG_ACCESS_TOKEN_TWO"):
        ig.load_token("two")


def test_a_reel_posted_by_hand_is_marked(api, tmp_path):
    base = _reel(tmp_path)
    assert pr.main(["p", "mark", "a", "https://www.instagram.com/reel/Y/?x=1"]) == 0
    assert json.loads((base.parent / "a.posted.json").read_text())["permalink"] == "https://www.instagram.com/reel/Y/"
    logged = [("log", "https://www.instagram.com/reel/Y/")]
    assert api == logged
    assert pr.main(["p", "run", "--yes"]) == 0 and api == logged   # marked and logged once, never posted again


def test_the_tunnel_url_is_read_from_cloudflareds_log_and_a_missing_tool_is_named(monkeypatch):
    assert quick_tunnel.find_url("INF |  https://brave-otter-lamp.trycloudflare.com   |") == "https://brave-otter-lamp.trycloudflare.com"
    assert quick_tunnel.find_url("INF Requesting new quick Tunnel on trycloudflare.com...") is None
    monkeypatch.setattr(quick_tunnel.shutil, "which", lambda name: None)
    with pytest.raises(quick_tunnel.TunnelError, match="--resumable"):
        quick_tunnel._start(1)

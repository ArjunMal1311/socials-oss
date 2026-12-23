import json
import subprocess

from socials.reels.publish import autodm

AID = "6ad273bf0767140013ad5b8b"


def _reel(root, name, posted=None, post=None, marker=None):
    out = root / "p"
    out.mkdir(parents=True, exist_ok=True)
    (out / f"{name}.posted.json").write_text(json.dumps(posted if posted is not None else
                                                         {"media_id": "1811", "published_at": "2026-10-16T17:17:00+00:00",
                                                          "permalink": "https://www.instagram.com/reel/x/"}))
    if post is not None:
        (out / f"{name}.post.json").write_text(json.dumps(post))
    if marker is not None:
        (out / f"{name}.autodm.json").write_text(json.dumps(marker))
    return out / name


def _no_db(monkeypatch, script=None):
    monkeypatch.setattr(autodm, "_script_for", lambda idea: script or {})


def test_the_dm_text_is_the_link_the_dm_field_or_the_scripts_url():
    assert autodm.dm_text({"link": "https://github.com/a/b"}, {}) == "Here's the link: https://github.com/a/b"
    assert autodm.dm_text({"dm": " hi there https://x.io "}, {"manychat_dm": "https://other.io"}) == "hi there https://x.io"
    assert autodm.dm_text({}, {"manychat_dm": "ok here: https://github.com/c/d."}) == "Here's the link: https://github.com/c/d"
    assert autodm.dm_text({}, {"manychat_dm": "no url in this one"}) is None


def test_a_reel_without_a_link_is_reported_never_guessed(tmp_path, monkeypatch):
    monkeypatch.setenv("PUBLISH_DIR", str(tmp_path))
    _no_db(monkeypatch)
    _reel(tmp_path, "a", post={"keyword": "FRAMES", "idea": "c18d33c3"})
    (row,) = autodm.collect("p")
    assert row["contentId"] == "1811" and row["keyword"] == "FRAMES"
    assert row["problem"] and "needs link" in row["problem"]


def test_keyword_and_link_fall_back_to_the_saved_script(tmp_path, monkeypatch):
    monkeypatch.setenv("PUBLISH_DIR", str(tmp_path))
    _no_db(monkeypatch, {"manychat_trigger": "MEMORY", "manychat_dm": "get it https://github.com/x/mem"})
    _reel(tmp_path, "a", post={"idea": "828676e8"})
    (row,) = autodm.collect("p")
    assert row["problem"] is None and row["keyword"] == "MEMORY" and row["text"] == "Here's the link: https://github.com/x/mem"


def test_deleted_marked_and_already_set_up_reels_are_skipped_or_flagged(tmp_path, monkeypatch):
    monkeypatch.setenv("PUBLISH_DIR", str(tmp_path))
    _no_db(monkeypatch)
    _reel(tmp_path, "gone", posted={"media_id": "1", "deleted_on": "2026-10-16"}, post={"keyword": "K", "link": "https://a.b/c"})
    _reel(tmp_path, "done", post={"keyword": "K", "link": "https://a.b/c"}, marker={"state": "draft", "automationId": AID})
    _reel(tmp_path, "hand", posted={"media_id": None, "permalink": "https://www.instagram.com/reel/y/", "published_at": ""},
          post={"keyword": "K", "link": "https://a.b/c"})
    rows = autodm.collect("p")
    assert [r["name"] for r in rows] == ["hand"]
    assert "by hand" in rows[0]["problem"]


def test_drafts_are_recorded_so_a_reel_is_never_set_up_twice(tmp_path, monkeypatch):
    monkeypatch.setenv("PUBLISH_DIR", str(tmp_path))
    _no_db(monkeypatch)
    base = _reel(tmp_path, "a", post={"keyword": "RESEARCH", "link": "https://github.com/m/l"})
    seen = {}

    def fake_claude(prompt, tools):
        seen["prompt"], seen["tools"] = prompt, tools
        line = 'AUTODM: ' + json.dumps({"name": "a", "state": "draft", "automationId": AID, "note": ""})
        return subprocess.CompletedProcess([], 0, "thinking...\n" + line + "\n", "")
    monkeypatch.setattr(autodm, "_run_claude", fake_claude)
    assert autodm.make_drafts("p") == 0
    marker = json.loads((base.parent / "a.autodm.json").read_text())
    assert marker["state"] == "draft" and marker["automationId"] == AID and marker["keyword"] == "RESEARCH"
    assert '"contentId": "1811"' in seen["prompt"] and "Here's the link: https://github.com/m/l" in seen["prompt"]
    assert "mcp__superprofile__activate_automation" not in seen["tools"]
    assert autodm.collect("p") == []


def test_a_reply_without_a_valid_id_writes_no_marker(tmp_path, monkeypatch):
    monkeypatch.setenv("PUBLISH_DIR", str(tmp_path))
    _no_db(monkeypatch)
    base = _reel(tmp_path, "a", post={"keyword": "K", "link": "https://a.b/c"})
    reply = 'AUTODM: {"name": "a", "state": "draft", "automationId": "not-an-id", "note": ""}'
    monkeypatch.setattr(autodm, "_run_claude", lambda p, t: subprocess.CompletedProcess([], 0, reply, ""))
    assert autodm.make_drafts("p") == 1
    assert not (base.parent / "a.autodm.json").exists()


def test_only_drafts_are_activated_and_only_the_activate_tools_are_allowed(tmp_path, monkeypatch):
    monkeypatch.setenv("PUBLISH_DIR", str(tmp_path))
    d = _reel(tmp_path, "d", marker={"state": "draft", "automationId": AID, "keyword": "K"})
    live = _reel(tmp_path, "l", marker={"state": "active", "automationId": "a" * 24, "keyword": "K"})
    seen = {}

    def fake_claude(prompt, tools):
        seen.update(prompt=prompt, tools=tools)
        return subprocess.CompletedProcess([], 0, 'AUTODM: {"name": "d", "state": "active", "automationId": "%s"}' % AID, "")
    monkeypatch.setattr(autodm, "_run_claude", fake_claude)
    assert autodm.activate("p") == 0
    assert json.loads((d.parent / "d.autodm.json").read_text())["state"] == "active"
    assert json.loads((live.parent / "l.autodm.json").read_text())["automationId"] == "a" * 24
    assert AID in seen["prompt"] and "a" * 24 not in seen["prompt"]
    assert "mcp__superprofile__save_auto_dm_automation" not in seen["tools"]


def test_another_profiles_reels_are_never_touched(tmp_path, monkeypatch):
    monkeypatch.setenv("PUBLISH_DIR", str(tmp_path))
    _no_db(monkeypatch)
    _reel(tmp_path, "a", post={"keyword": "K", "link": "https://a.b/c"}, marker=None)
    assert len(autodm.collect("p")) == 1 and autodm.collect("someone-else") == []

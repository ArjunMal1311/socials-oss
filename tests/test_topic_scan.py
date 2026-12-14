from socials.pipeline.research import topic_scan as t


def _row(code, layout, plays, followers):
    return {"code": code, "user": code, "plays": plays, "followers": followers, "layout": layout}


def test_normalize_needs_video_and_code():
    assert t.normalize({"code": "a", "video_versions": []}) is None
    row = t.normalize({"code": "a", "user": {"username": "u", "follower_count": 10}, "play_count": 50,
                       "video_versions": [{"url": "http://v"}]})
    assert row["plays"] == 50 and t.multiple(row) == 5.0


def test_report_picks_layouts_we_have_not_used_best_multiple_first():
    rows = [_row("a", "split_face_content", 1000, 100), _row("b", "full_screen_content", 900, 10),
            _row("c", "mixed", 800, 400)]
    text = t.report("topic", rows, ["split_face_content"])
    pick = text.split("## Pick")[1]
    assert pick.index("full_screen_content") < pick.index("mixed") and "split_face_content (" not in pick


def test_our_styles_use_scan_names(tmp_path, monkeypatch):
    d = tmp_path / "reports" / "reels" / "p"
    d.mkdir(parents=True)
    (d / "reels.jsonl").write_text('{"style": "talking_head_plus_screen"}\n{"style": "screen_recording"}\n{}\n')
    monkeypatch.setattr(t, "get_project_root", lambda: str(tmp_path))
    assert t.our_recent_styles("p") == ["split_face_content", "full_screen_content"]

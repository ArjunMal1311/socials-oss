from socials.pipeline.research import topic_voices as tv
from socials.pipeline.script import originality

ROW = {"code": "A", "user": "u", "plays": 9000, "video_url": "v", "full_caption": "cap"}
REEL = {"code": "A", "user": "u", "plays": 9000, "url": "https://www.instagram.com/reel/A/", "transcript": "t", "caption": "c"}


def _speech(monkeypatch, tmp_path, language, words):
    mp4 = tmp_path / "A.mp4"
    mp4.touch()
    monkeypatch.setattr(tv.reel_digest, "speech", lambda path: {"language": language, "lines": [[0, 1, "word " * words]]})
    return str(mp4)


def test_language_filter_is_optional(monkeypatch, tmp_path):
    mp4 = _speech(monkeypatch, tmp_path, "hi", 40)
    assert tv.voice(ROW, mp4)["language"] == "hi"
    assert tv.voice(ROW, mp4, "en") is None and tv.voice(ROW, mp4, "hi")


def test_a_reel_with_no_speech_needs_a_caption_that_says_something(monkeypatch, tmp_path):
    mp4 = _speech(monkeypatch, tmp_path, "en", 3)
    assert tv.voice(ROW, mp4) is None
    assert tv.voice({**ROW, "full_caption": "said " * 40}, str(tmp_path / "missing.mp4"))["transcript"] == ""


def test_without_yes_nothing_is_spent(monkeypatch, capsys):
    monkeypatch.setattr(tv.topic_scan, "build_pool", lambda *a: 1 / 0)
    assert tv.main(["p", "--topic", "t", "--query", "a", "--query", "b"]) == 0
    assert "$0.22" in capsys.readouterr().out


def test_analysis_drops_reels_the_model_made_up(monkeypatch):
    monkeypatch.setattr(tv.sg, "_generate", lambda p, v: ({"reels": [{"code": "A", "claim": "x"}, {"code": "FAKE"}]}, ""))
    said = tv.analyse("topic", [REEL])
    assert [r["code"] for r in said["reels"]] == ["A"] and "Nobody says" in tv.report("topic", [REEL], said)


def test_viral_reels_about_something_else_are_dropped(monkeypatch):
    monkeypatch.setattr(tv.sg, "_generate", lambda p, v: ({"on_topic": ["A", "MADE_UP"]}, ""))
    assert [r["code"] for r in tv.on_topic("topic", [ROW, {**ROW, "code": "VIRAL"}])] == ["A"]
    monkeypatch.setattr(tv.sg, "_generate", lambda p, v: (None, None))
    assert tv.on_topic("topic", [ROW]) is None and tv.on_topic("topic", []) == []


def test_borrowed_ideas_ignores_lines_that_are_not_in_our_script():
    def ask(line):
        return lambda p, v: ({"borrowed": [{"ours": line, "theirs": "x", "creator": "@u"}]}, "")
    ours = {"hook": "our own hook"}
    assert originality.borrowed_ideas(ours, [REEL], ask("not ours at all")) == ("keep", [])
    assert originality.borrowed_ideas(ours, [REEL], ask("Our own hook"))[0] == "revise"
    assert originality.borrowed_ideas(ours, [REEL], lambda p, v: (None, None)) == ("unreadable", [])
    assert originality.borrowed_ideas(ours, [], None) == ("no_voices", [])


def test_the_comment_line_is_not_a_copied_line_but_the_rest_is():
    reel = {**REEL, "transcript": "Comment Rattle and I'll send you the link. It proves every single byte of the program."}
    ours = {"hook": "h", "close": "Comment RATTLE and I'll send you the link.", "cta_keyword": "RATTLE"}
    assert originality.copied_lines(ours, [reel]) == []
    assert len(originality.copied_lines({**ours, "beats": ["And it proves every single byte of the program."]}, [reel])) == 1


def test_copied_lines_work_in_hindi_too():
    line = "यह तरीका हर सुबह आपका एक घंटा बचाता है"
    assert originality._words("तरीका, सुबह!") == ["तरीका", "सुबह"]
    assert originality.copied_lines({"hook": line}, [{**REEL, "transcript": line + "।"}])

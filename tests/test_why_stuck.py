"""The why-stuck skill's script: which reels it picks, what it refuses to spend, and what it refuses to report."""
import importlib.util
import json
from datetime import date
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / ".claude/skills/why-stuck/scripts/why_stuck.py"
spec = importlib.util.spec_from_file_location("why_stuck", SCRIPT)
ws = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ws)

SAME = "the same long caption used for every version"


def reel(code, views, caption=None, posted="2026-01-10", **k):
    return {"code": code, "views": views, "caption": caption or f"a caption about topic number {code}", "posted": posted, **k}


def test_insights_from_jsonl_and_csv_read_the_same(tmp_path):
    row = {"post_url": "https://www.instagram.com/reel/Ab_-1/", "views": 1200, "posted_on": "2026-01-10", "caption": "c", "skip_rate": 51.5}
    (tmp_path / "a.jsonl").write_text(json.dumps(row) + "\n" + json.dumps({"post_url": "x", "views": 5}) + "\n")
    (tmp_path / "a.csv").write_text('post_url,views,posted_on,caption,skip_rate\nhttps://www.instagram.com/reel/Ab_-1/,"1,200",2026-01-10,c,51.5%\n')
    a, b = ws.read_insights(tmp_path / "a.jsonl"), ws.read_insights(tmp_path / "a.csv")
    assert a == b and a[0]["code"] == "Ab_-1" and a[0]["views"] == 1200 and a[0]["skip"] == 51.5 and a[0]["watch"] is None


def test_only_settled_recent_reels_count():
    rows = [reel("new", 1, posted="2026-01-29"), reel("ok", 1, posted="2026-01-20"), reel("old", 1, posted="2025-10-01"), reel("undated", 1, posted="")]
    assert [r["code"] for r in ws.settled(rows, 60, date(2026, 1, 30))] == ["ok"]


def test_versions_of_one_reel_fill_one_pick_and_become_a_pair():
    rows = [reel(f"r{i}", 1000 + i) for i in range(10)] + [reel("hi", 9000, SAME), reel("mid", 8000, SAME), reel("lo", 100, SAME)]
    p = ws.pick(rows)
    assert p["best"][0] == "hi" and "mid" not in p["best"] and "lo" not in p["weak"]
    assert p["repeats"] == [["hi", "lo"]] and not set(p["best"]) & set(p["weak"])


def test_close_results_are_not_a_pair():
    assert ws.repeats([reel("a", 150, SAME), reel("b", 100, SAME)]) == []


def test_bands_need_enough_reels():
    rows = [reel(str(i), 100 * i, skip=45 + 3 * i) for i in range(1, 13)]
    got = ws.bands(rows)
    assert sum(b["reels"] for b in got) == 12 and got[0]["skip"] == "0-50%"
    assert ws.bands(rows[:11]) == []


@pytest.mark.parametrize("cmd", [["own", "--handle", "someone"], ["top", "--query", "a"]])
def test_nothing_is_spent_without_yes(tmp_path, monkeypatch, cmd):
    from socials.apify import apify_runs
    monkeypatch.setattr(apify_runs, "_call", lambda *a, **k: pytest.fail("called Apify"))
    ws.save(tmp_path / "own.json", {"reels": {}})
    with pytest.raises(SystemExit, match="Nothing spent"):
        ws.main([cmd[0], str(tmp_path), *cmd[1:]])


def test_yes_still_obeys_the_credit_guard(tmp_path, monkeypatch):
    from socials.apify import apify_runs
    monkeypatch.setattr(apify_runs, "get_token", lambda: None)
    monkeypatch.setattr(apify_runs, "start_run", lambda *a, **k: pytest.fail("started a run"))
    with pytest.raises(SystemExit, match="credit"):
        ws.main(["own", str(tmp_path), "--handle", "someone", "--yes"])


def test_look_refuses_a_reel_that_was_not_found(tmp_path):
    ws.save(tmp_path / "own.json", {"reels": {}, "best": [], "weak": [], "repeats": []})
    ws.save(tmp_path / "top.json", [{"code": "AAA"}])
    with pytest.raises(SystemExit, match="not in it: ZZZ"):
        ws.main(["look", str(tmp_path), "--keep", "AAA", "ZZZ"])


def test_a_failed_download_is_reported_and_the_rest_goes_on(tmp_path, monkeypatch, capsys):
    ws.save(tmp_path / "own.json", {"reels": {"MINE": {"views": 5, "video_url": None}}, "best": ["MINE"], "weak": [], "repeats": []})
    ws.save(tmp_path / "top.json", [{"code": "AAA", "plays": 9, "video_url": "https://example.test/a.mp4"}])
    monkeypatch.setattr(ws, "confirm", lambda *a: None)
    monkeypatch.setattr(ws, "scrape", lambda *a: [])
    monkeypatch.setattr(ws.subprocess, "run", lambda cmd, **k: ws.subprocess.CompletedProcess(cmd, 28))
    monkeypatch.setattr(ws, "hear", lambda files: {})
    ws.main(["look", str(tmp_path), "--keep", "AAA", "--yes"])
    assert "could not get: MINE, AAA" in capsys.readouterr().out
    assert ws.load(tmp_path / "look.json")["views"] == {}


LINK = "[1,234 views](https://www.instagram.com/reel/AAA/)"
GOOD = f"""## Where you're stuck
x
## The 3 biggest gaps
### 1. a
{LINK}
### 2. b
{LINK}
### 3. c
{LINK}
## What isn't the problem
x
## How sure is this
x
"""
LOOK = {"views": {"AAA": 1234}}


def test_a_good_report_passes():
    assert ws.problems(GOOD, {"has_skip": False}, LOOK) == []


@pytest.mark.parametrize("old,new,why", [
    ("## How sure is this", "## Notes", "section missing"),
    ("1,234 views", "9,999 views", "has 1,234 views"),
    ("reel/AAA/", "reel/ZZZ/", "not looked at"),
    ("### 3. c", "c", "2 gaps"),
    ("## What isn't the problem\nx", "## What isn't the problem\n70% swiped away", "no Insights numbers"),
])
def test_a_bad_report_is_refused(old, new, why):
    assert any(why in p for p in ws.problems(GOOD.replace(old, new), {"has_skip": False}, LOOK))


def test_swipe_numbers_are_fine_when_given():
    assert ws.problems(GOOD + "70% swiped away", {"has_skip": True}, LOOK) == []

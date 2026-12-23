import json

from socials.apify import reels as apify_reels
from socials.pipeline.research import hook_study


def _rows(*plays):
    return [{"code": f"R{p}", "plays": p, "video_url": "v"} for p in plays]


def test_pick_marks_hits_and_flops_against_the_median_without_overlap():
    got = hook_study.pick(_rows(100, 1000, 300), top=2, bottom=2)
    assert [(r["code"], r["group"], r["x_median"]) for r in got] == [("R1000", "hit", 3.3), ("R300", "hit", 1.0), ("R100", "flop", 0.3)]
    assert hook_study.pick([], 2, 2) == []


def test_scraped_items_without_plays_or_code_are_dropped():
    assert apify_reels.row({"shortCode": "A"}) is None and apify_reels.row({"videoPlayCount": 5}) is None
    assert apify_reels.row({"shortCode": "A", "videoViewCount": 5})["plays"] == 5


def test_without_yes_nothing_is_spent(monkeypatch, capsys):
    monkeypatch.setattr(apify_reels, "scrape", lambda *a: 1 / 0)
    assert hook_study.main(["p", "@someone"]) == 0 and "Nothing spent" in capsys.readouterr().out


def test_with_yes_but_no_credit_it_stops(monkeypatch):
    monkeypatch.setattr(apify_reels.ar, "get_token", lambda: None)
    monkeypatch.setattr(apify_reels, "scrape", lambda *a: 1 / 0)
    assert hook_study.main(["p", "someone", "--yes"]) == 2


def test_one_failed_download_or_account_does_not_lose_the_rest(monkeypatch, tmp_path):
    def scrape(handle, limit):
        if handle == "broken":
            raise RuntimeError("the Apify run ended FAILED")
        return _rows(10, 20)
    monkeypatch.setattr(hook_study, "get_project_root", lambda: str(tmp_path))
    monkeypatch.setattr(apify_reels.ar, "get_token", lambda: "t")
    monkeypatch.setattr(apify_reels, "scrape", scrape)
    monkeypatch.setattr(hook_study, "download", lambda url, mp4: "download failed" if "R10" in mp4 else None)
    monkeypatch.setattr(hook_study, "cut", lambda r, folder: {"code": r["code"]})
    assert hook_study.main(["p", "broken", "fine", "--yes"]) == 1
    study = json.loads((tmp_path / "reports/reels/p/hooks/fine/study.json").read_text())
    assert [bool(s.get("error")) for s in study["studied"]] == [False, True]

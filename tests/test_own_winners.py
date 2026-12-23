from socials.pipeline.ideas import own_winners
from socials.pipeline.ideas.idea_generator import map_ranked_ideas
from socials.pipeline.ideas.review import _line
from socials.pipeline.prompts.ideas import build_prompt

CTX = {"identity": {"name": "x"}}


def _save(monkeypatch, tmp_path, n):
    monkeypatch.setattr(own_winners, "store_path", lambda profile: str(tmp_path / "own-reels.json"))
    return own_winners.save("p", "me", [{"code": f"R{i}", "plays": 100 * i, "caption": f"reel {i}", "video_url": "v"} for i in range(1, n + 1)])


def test_top_ranks_by_plays_with_median_multiple():
    best = own_winners.top([{"plays": p} for p in (100, 1000, 300, 0)], n=2)
    assert [(r["plays"], r["x_median"]) for r in best] == [(1000, 3.3), (300, 1.0)]


def test_too_few_reels_means_no_scoring(monkeypatch, tmp_path):
    _save(monkeypatch, tmp_path, own_winners.MIN_REELS - 1)
    assert own_winners.prompt_block("p") is None


def test_the_best_reel_leads_the_block_and_an_empty_scrape_keeps_it(monkeypatch, tmp_path):
    assert _save(monkeypatch, tmp_path, 5) == 5
    assert own_winners.prompt_block("p").startswith("- 500 plays (1.7x the median reel): reel 5")
    assert own_winners.save("p", "me", []) == 0 and len(own_winners.load("p")) == 5
    assert "video_url" not in own_winners.load("p")[0]


def test_the_prompt_asks_for_the_score_only_when_there_are_winners():
    assert "ownFitScore" not in build_prompt(CTX)
    text = build_prompt(CTX, own_winners="- 9,999 plays: braces {like these} are fine")
    assert "{like these}" in text and '"ownFitScore": 0' in text


def test_the_score_is_saved_and_shown():
    (row,) = map_ranked_ideas([{"learning_id": "L1", "coreTopic": "a", "ownFitScore": 3}], "p", {"L1"})
    assert row["scores"] == {"ownFit": 3}
    assert "fits your best reels 3/3" in _line({"id": "abc", "scores": '{"ownFit": 3}'}) and "fits" not in _line({"id": "abc"})


def test_refresh_without_yes_spends_nothing(monkeypatch, capsys):
    monkeypatch.setattr(own_winners.apify_reels, "scrape", lambda *a: 1 / 0)
    assert own_winners.main(["p", "refresh", "--handle", "@me"]) == 0 and "Nothing spent" in capsys.readouterr().out


def test_reels_in_the_tracking_log_count_without_a_fetch(monkeypatch, tmp_path):
    monkeypatch.setattr(own_winners, "store_path", lambda profile: str(tmp_path / "own-reels.json"))
    monkeypatch.setattr(own_winners.reel_log, "default_path", lambda profile: str(tmp_path / "reels.jsonl"))
    for i in range(1, own_winners.MIN_REELS + 1):
        own_winners.reel_log.upsert(str(tmp_path / "reels.jsonl"), {"post_url": f"https://www.instagram.com/reel/R{i}/", "views": 100 * i, "label": f"reel {i}"})
    assert own_winners.prompt_block("p").startswith("- 500 plays (1.7x the median reel): reel 5")
    own_winners.save("p", "me", [{"code": "R5", "plays": 900, "caption": "fetched"}])
    assert [r["plays"] for r in own_winners.load("p") if r["code"] == "R5"] == [900]

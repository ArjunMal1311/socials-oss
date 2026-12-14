"""`targets find`: a new profile with no accounts can find some, and nothing is added without the user."""
from unittest.mock import patch

from socials.pipeline.context import profile_file as pf
from socials.pipeline.targets import find as finder


def reel(user, code, plays, followers=1000):
    return {"user": user, "code": code, "plays": plays, "followers": followers, "caption": "a day in pondicherry"}


def test_accounts_rank_by_hits_then_best_reel_and_skip_tracked():
    rows = finder.rank_accounts(
        [reel("Solo", "a", 50_000), reel("@duo", "b", 90_000), reel("duo", "c", 20_000), reel("tracked", "d", 1e6)],
        skip=["Tracked"])
    assert [r["username"] for r in rows] == ["duo", "solo"]
    assert rows[0]["reels"] == 2 and rows[0]["best_plays"] == 90_000 and rows[0]["x_followers"] == 90.0
    assert rows[0]["best_reel"] == "https://www.instagram.com/reel/b/"


def test_no_key_or_no_credit_searches_nothing(capsys):
    with patch.object(finder.ar, "token_from_env", return_value=None), patch.object(finder, "build_pool") as pool:
        assert finder.find("p", ["x"]) == 2
    with patch.object(finder.ar, "token_from_env", return_value="t"), patch.object(finder.ar, "get_token", return_value=None), \
         patch.object(finder, "build_pool") as pool:
        assert finder.find("p", ["x"]) == 2
    pool.assert_not_called()


def test_find_prints_accounts_and_the_add_line_but_adds_nothing(capsys):
    with patch.object(finder.ar, "token_from_env", return_value="t"), patch.object(finder.ar, "get_token", return_value="t"), \
         patch.object(finder, "build_pool", return_value=[reel("trip_diaries", "a", 80_000)]), \
         patch.object(finder, "InstagramTargetsStorage") as storage:
        storage.return_value.get_active_targets.return_value = []
        assert finder.find("my-travel", ["travel diary"]) == 0
    out = capsys.readouterr().out
    assert "trip_diaries" in out and "socials utils my-travel targets add trip_diaries" in out
    storage.return_value.push_content.assert_not_called()


def test_a_new_profile_may_have_no_accounts_yet(tmp_path):
    p = tmp_path / "p.yaml"
    p.write_text("slug: fresh\ncreator_context: {offer: {what_they_make: travel diaries}}\n")
    assert pf.load_profile_file(str(p))["targets"] == []

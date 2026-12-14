from socials.pipeline.ideas.stock import decide


def test_open_ideas_are_new_accepted_and_scripted():
    counts = {"new": 3, "accepted": 2, "scripted": 1, "rejected": 9, "posted": 9}
    r = decide(counts, reels_per_day=2, stock_days=7)
    assert r["open"] == 6 and r["target"] == 14 and r["need"] == 8 and r["waiting_for_review"] == 3


def test_skipping_ideas_lowers_the_stock_so_more_are_made():
    before = decide({"new": 14}, 2, 7)
    assert before["need"] == 0
    after = decide({"new": 4, "rejected": 8, "accepted": 2}, 2, 7)   # the creator skipped 8, kept 2
    assert after["open"] == 6 and after["need"] == 8


def test_full_stock_needs_nothing_and_never_goes_negative():
    assert decide({"accepted": 30}, 2, 7)["need"] == 0


def test_empty_profile_needs_the_whole_target():
    assert decide({}, reels_per_day=3, stock_days=2)["need"] == 6


def test_old_scripted_ideas_stop_counting():
    r = decide({"scripted": 77, "new": 4}, reels_per_day=4, stock_days=7, stale_scripted=72)
    assert r["open"] == 9 and r["target"] == 28 and r["need"] == 19


def test_stale_count_never_exceeds_scripted():
    assert decide({"new": 2, "scripted": 1}, 2, 7, stale_scripted=5)["open"] == 2

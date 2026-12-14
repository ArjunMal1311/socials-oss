from socials.pipeline.learn.instagram_learning import _calculate_score


def test_returns_sentinel_when_no_followers():
    assert _calculate_score({"num_of_followers": 0, "num_of_likes": 100}) == -1
    assert _calculate_score({"num_of_followers": -1, "num_of_likes": 100}) == -1


def test_returns_sentinel_when_all_engagement_fields_missing():
    assert _calculate_score({"num_of_followers": 10000}) == -1
    assert _calculate_score({
        "num_of_followers": 10000,
        "num_of_likes": -1,
        "num_of_comments": -1,
        "num_of_reposts": -1,
    }) == -1


def test_computes_weighted_score_when_engagement_present():
    score = _calculate_score({
        "num_of_followers": 1000,
        "num_of_likes": 100,
        "num_of_comments": 50,
        "num_of_reposts": -1,
    })
    assert round(score, 4) == round((0.1 * 0.35) + (0.05 * 0.25), 4)


def test_returns_sentinel_on_non_numeric_input():
    assert _calculate_score({"num_of_followers": "not-a-number", "num_of_likes": 5}) == -1

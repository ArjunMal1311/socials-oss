from socials.pipeline.analyze.stage2_analysis import _scrub_rule_leakage, _normalize_score_scale


def test_scrub_rule_leakage_strips_wrong_ruleset_terms_for_silent_visual():
    report = {
        "profile_patterns": {
            "dominant_content_format": "silent_visual",
            "what_you_consistently_miss": ["no verbal hook in the first 2 seconds", "shot variety is weak"],
            "what_you_never_do": ["never uses a script structure"],
        },
        "top_3_profile_improvements": [
            {"improvement": "add a stronger verbal hook"},
            {"improvement": "improve peak shot placement"},
        ],
    }
    scrubbed = _scrub_rule_leakage(report, "test_profile", verbose=False)

    assert scrubbed["profile_patterns"]["what_you_consistently_miss"] == ["shot variety is weak"]
    assert scrubbed["profile_patterns"]["what_you_never_do"] == []
    assert scrubbed["top_3_profile_improvements"] == [{"improvement": "improve peak shot placement"}]


def test_scrub_rule_leakage_noop_for_mixed_format():
    report = {
        "profile_patterns": {
            "dominant_content_format": "mixed",
            "what_you_consistently_miss": ["no verbal hook", "weak shot variety"],
        },
    }
    scrubbed = _scrub_rule_leakage(report, "test_profile", verbose=False)
    assert scrubbed["profile_patterns"]["what_you_consistently_miss"] == ["no verbal hook", "weak shot variety"]


def test_normalize_score_scale_rescales_fractional_per_video_scores():
    report = {
        "per_video": [
            {"idea_filter_score": 0.8, "hook_score": 0.5, "script_score": 0.3},
        ],
    }
    normalized = _normalize_score_scale(report, "test_profile", verbose=False)
    v = normalized["per_video"][0]
    assert v["idea_filter_score"] == 8.0
    assert v["hook_score"] == 5.0
    assert v["script_score"] == 3.0


def test_normalize_score_scale_leaves_valid_0_to_10_scores_untouched():
    report = {
        "per_video": [
            {"idea_filter_score": 2, "hook_score": 7, "script_score": 0},
        ],
    }
    normalized = _normalize_score_scale(report, "test_profile", verbose=False)
    v = normalized["per_video"][0]
    assert v["idea_filter_score"] == 2
    assert v["hook_score"] == 7
    assert v["script_score"] == 0

from socials.pipeline.script.script_generator import _grounding_problems, _numbers_in


def _data(beat, trigger="NEWONE", caption=""):
    return {"hook": {"verbal": "hook"}, "scriptBeats": {"reveal": beat}, "caption": caption, "manychatTrigger": trigger}


def test_k_and_comma_forms_normalize_alike():
    assert _numbers_in("400k")[0][1] == _numbers_in("400,000")[0][1] == 400000


def test_sourced_number_passes_and_invented_percent_fails():
    src = "Hook Draft: My agent was eating 400k tokens per query."
    assert _grounding_problems(_data("it burned 400,000 tokens"), src, set()) == []
    problems = _grounding_problems(_data("cut review time by 40%"), src, set())
    assert len(problems) == 1 and "40%" in problems[0]


def test_fill_slots_and_step_numbers_are_exempt_but_prefilled_fill_is_not():
    assert _grounding_problems(_data("saved [FILL: hours saved]", caption="Step 1: x Step 2: y"), "", set()) == []
    assert any("pre-filled" in p for p in _grounding_problems(_data("saved [FILL: 60]% time"), "", set()))


def test_reused_trigger_is_flagged():
    assert any("STACK" in p for p in _grounding_problems(_data("x", trigger="stack"), "", {"STACK"}))


def test_unit_must_match_so_70B_does_not_vouch_for_70_percent():
    problems = _grounding_problems(_data("overhead down 70%"), "a 70 billion model", set())
    assert problems and "70%" in problems[0]


def test_percent_and_multiplier_derived_from_two_sourced_numbers_pass():
    src = "412k tokens vs 3.4k"
    assert _grounding_problems(_data("a 99% reduction, 121x smaller"), src, set()) == []
    assert _grounding_problems(_data("a 50% reduction"), src, set())


def test_a_plus_after_a_small_number_is_still_a_claim():
    # "10+" used to slip through the "bare number of 10 or less" exemption
    problems = _grounding_problems(_data("reclaimed 10+ hours a week"), "", set())
    assert problems and "10+" in problems[0]
    assert _grounding_problems(_data("reclaimed 10+ hours a week"), "saves 10 hours a week", set()) == []
    assert _grounding_problems(_data("step 3 of the setup"), "", set()) == []

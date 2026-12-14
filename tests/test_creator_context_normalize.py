from socials.pipeline.context.creator_context import normalize_creator_context, render_context_block


def test_normalize_handles_none_input():
    normalized = normalize_creator_context(None)
    assert normalized["identity"] == {}
    assert normalized["what_they_make"] == ""


def test_normalize_handles_empty_dict():
    normalized = normalize_creator_context({})
    assert normalized["what_they_make"] == ""
    block = render_context_block(normalized)
    assert "no creator context provided" in block


def test_normalize_backfills_flat_legacy_keys_from_rich_shape():
    raw = {
        "offer": {"what_they_make": "1:1 budgeting coaching", "unique_mechanism": "zero-based budgeting"},
        "audience": {"who": "young professionals drowning in credit card debt"},
    }
    normalized = normalize_creator_context(raw)
    assert normalized["what_they_make"] == "1:1 budgeting coaching"
    assert normalized["target_audience"] == "young professionals drowning in credit card debt"
    assert normalized["first_hand_rule"] == "zero-based budgeting"


def test_normalize_tolerant_of_malformed_section_types():
    raw = {"identity": "not a dict", "offer": None, "what_they_make": "candles"}
    normalized = normalize_creator_context(raw)
    assert normalized["identity"] == {}
    assert normalized["offer"] == {}
    assert normalized["what_they_make"] == "candles"
    render_context_block(normalized)


def test_render_context_block_includes_off_limits_when_present():
    raw = {
        "offer": {"what_they_make": "day-trading signals"},
        "content_strategy": {"off_limits": ["guaranteed returns claims", "specific stock tickers"]},
    }
    block = render_context_block(normalize_creator_context(raw))
    assert "OFF-LIMITS" in block
    assert "guaranteed returns claims" in block

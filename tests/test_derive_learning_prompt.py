from socials.pipeline.context.creator_context import derive_learning_prompt


def test_derive_learning_prompt_includes_niche_specific_content():
    prompt = derive_learning_prompt({
        "identity": {"niche": "Personal finance"},
        "offer": {"what_they_make": "1:1 budgeting coaching"},
        "audience": {"who": "young professionals in debt", "pains": ["overspending"]},
    })
    assert "Personal finance" in prompt
    assert "1:1 budgeting coaching" in prompt
    assert "young professionals in debt" in prompt
    assert "OUTPUT FORMAT" in prompt
    assert '"short_explanation"' in prompt


def test_derive_learning_prompt_handles_thin_context_without_crashing():
    prompt = derive_learning_prompt({"identity": {"niche": "Comedy"}})
    assert "Comedy" in prompt
    assert "Not specified" in prompt


def test_derive_learning_prompt_handles_empty_context_without_crashing():
    prompt = derive_learning_prompt({})
    assert "this creator's niche" in prompt
    assert "OUTPUT FORMAT" in prompt


def test_derive_learning_prompt_no_dev_niche_leakage_for_non_dev_creator():
    prompt = derive_learning_prompt({
        "identity": {"niche": "Cooking"},
        "offer": {"what_they_make": "quick weeknight recipes"},
    })
    assert "Python" not in prompt
    assert "Supabase" not in prompt
    assert "Cooking" in prompt

import json

from socials.pipeline.context.creator_context import derive_learning_prompt
from socials.pipeline.ideas.learning_fetcher import format_learning_for_selector
from socials.pipeline.prompts.ideas import build_prompt

VALID_SHARE = {"driver": "social_currency", "recipient": "a teammate still writing regex", "sendLine": "you did not know this existed?", "portableFact": "it parses 2,000 rows in 3.5s"}


def _row(**over):
    row = {
        "id": "abc",
        "profile_slug": "p",
        "post_url": "https://www.instagram.com/p/AAA/",
        "caption": "I killed 7 microservices",
        "followers": 1000,
        "score": 0.4,
        "short_explanation": "Shows a monolith beating microservices.",
        "long_explanation": "6. ACTIONABLE STEPS: next post, show your Socials CLI doing this.",
        "tool_data": {
            "tool": "Claude Code",
            "description": "CLI coding agent",
            "relevance_tier": "core",
            "reason": "core to the niche",
            "how_i_use_it": "wire it into my content pipeline",
            "content_angle": "automate my Instagram posting with it",
        },
        "approved": False,
    }
    row.update(over)
    return row


def test_selector_item_never_carries_advice_to_the_creator():
    item = format_learning_for_selector(_row())

    assert "long_explanation" not in item
    assert set(item["tool_data"]) == {"tool", "description", "relevance_tier"}
    assert "Socials CLI" not in json.dumps(item)


def test_selector_item_still_names_the_real_tool():
    assert format_learning_for_selector(_row())["tool_data"]["tool"] == "Claude Code"


def test_selector_item_decodes_json_string_tool_data_and_keeps_null_score():
    item = format_learning_for_selector(_row(tool_data=json.dumps({"tool": "X", "how_i_use_it": "y"}), score=-1))

    assert item["tool_data"] == {"tool": "X"}
    assert item["score"] is None


def test_selector_item_tolerates_missing_tool_data():
    assert format_learning_for_selector(_row(tool_data=None))["tool_data"] is None


def test_selector_prompt_states_subject_rule_and_only_describes_fields_it_receives():
    prompt = build_prompt({"identity": {"niche": "Cooking"}})

    assert "SUBJECT" in prompt
    assert "own product" in prompt
    assert "long_explanation" not in prompt
    assert "content_angle" not in prompt


def test_learning_template_keeps_product_application_out_of_the_explanations():
    prompt = derive_learning_prompt({
        "identity": {"niche": "Personal finance"},
        "offer": {"what_they_make": "1:1 budgeting coaching"},
    })

    assert "KEEP THE ANALYSIS ABOUT THE POST" in prompt
    assert "next post" not in prompt.lower()
    assert '"how_i_use_it"' in prompt
    assert '"content_angle"' in prompt


def test_selector_prompt_forbids_borrowed_first_person_claims():
    prompt = build_prompt({"identity": {"niche": "Cooking"}})

    assert "BORROWED CLAIMS" in prompt
    assert "not this creator" in prompt


def test_selector_prompt_rules_stay_niche_agnostic():
    prompt = build_prompt({"identity": {"niche": "Cooking"}})

    for dev_word in ("Python", "Supabase", "Socials CLI", "microservice", "Claude"):
        assert dev_word not in prompt


def test_has_borrowed_claim_flags_first_person_results():
    from socials.pipeline.ideas.checks import has_borrowed_claim

    assert has_borrowed_claim({"hook_draft": "I deleted 7 microservices and my app got faster."})
    assert has_borrowed_claim({"hook_draft": "How I cut my AI coding costs by 90% using a simple shunt."})
    assert has_borrowed_claim({"reframed": "Stop posting. I built this in 3 hours."})


def test_has_borrowed_claim_leaves_attributed_questions_and_io_alone():
    from socials.pipeline.ideas.checks import has_borrowed_claim

    assert not has_borrowed_claim({"hook_draft": "This dev deleted 7 microservices and got faster."})
    assert not has_borrowed_claim({"hook_draft": "Can you really cut your bill by 90%?"})
    assert not has_borrowed_claim({"hook_draft": "Stop burning 90% of your API tokens on boring I/O tasks."})
    assert not has_borrowed_claim({"hook_draft": "Your app is live, but downloads are flat."})
    assert not has_borrowed_claim({})


def test_checks_flag_borrowed_claims_and_keep_existing_flags():
    from socials.pipeline.ideas.checks import BORROWED_CLAIM_FLAG, FLAG, check_ideas
    from socials.pipeline.ideas.idea_generator import map_ranked_ideas

    ideas = map_ranked_ideas(
        [
            {"learning_id": "a", "reframed": "I deleted 7 microservices.", "warningFlags": ["weak_cta"], "share": VALID_SHARE},
            {"learning_id": "b", "hookDraft": "Can you really cut your bill by 90%?", "share": VALID_SHARE},
        ],
        "p",
        {"a", "b"},
    )
    ideas = check_ideas(ideas, {}, [], FLAG)
    by_id = {i["learning_id"]: i for i in ideas}
    assert by_id["a"]["warning_flags"] == ["weak_cta", BORROWED_CLAIM_FLAG]
    assert by_id["b"]["warning_flags"] == []

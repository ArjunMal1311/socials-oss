from socials.pipeline.prompts.script import get_idea_to_script_prompt


def test_default_dm_tool_is_manychat():
    prompt = get_idea_to_script_prompt("talking_head")
    assert "ManyChat" in prompt
    assert '"manychatTrigger"' in prompt


def test_dm_tool_name_is_substituted_when_specified():
    prompt = get_idea_to_script_prompt("talking_head", dm_tool_name="Instagram Auto-DM")
    assert "Instagram Auto-DM" in prompt
    assert "ManyChat" not in prompt
    assert '"manychatTrigger"' in prompt
    assert '"manychatDm"' in prompt

import threading
import time

import pytest

from socials import cli
from socials.ai import agent_tasks, config
from socials.ai.media import Blob, Text
from socials.ai.providers import get_provider


@pytest.fixture(autouse=True)
def agent_dir(tmp_path, monkeypatch):
    monkeypatch.setenv("AGENT_DIR", str(tmp_path / "agent"))
    return tmp_path / "agent"


def test_task_folder_keeps_images_in_place():
    task_id = agent_tasks.write_task([Text("[t=0.0s]"), Blob("image/jpeg", b"jpg"), Text("Describe it.")],
                                     stage="learn", expect_json=True)
    task = agent_tasks.read_task(task_id)
    assert task["stage"] == "learn" and task["expect_json"] is True
    assert len(task["image_paths"]) == 1 and task["image_paths"][0].endswith("images/01.jpg")
    lines = task["prompt"].splitlines()
    assert lines[0] == "[t=0.0s]"
    assert lines[1] == f"[image 01: {task['image_paths'][0]}]"
    assert lines[2] == "Describe it."


def test_claim_is_exclusive_and_pending_drops_answered():
    a = agent_tasks.write_task([Text("one")])
    b = agent_tasks.write_task([Text("two")])
    assert agent_tasks.next_task() == a
    assert agent_tasks.next_task() == b
    assert agent_tasks.next_task() is None
    agent_tasks.submit(a, "done")
    assert agent_tasks.pending() == [b]


def test_submit_strips_a_fence_and_refuses_empty_or_unknown():
    task_id = agent_tasks.write_task([Text("json please")], expect_json=True)
    agent_tasks.submit(task_id, '```json\n{"ok": true}\n```\n')
    assert agent_tasks.wait_answer(task_id, timeout=1) == '{"ok": true}'
    with pytest.raises(FileNotFoundError):
        agent_tasks.submit(task_id, "late")
    other = agent_tasks.write_task([Text("x")])
    with pytest.raises(ValueError):
        agent_tasks.submit(other, "   ")


def test_wait_answer_times_out_and_cleans_up():
    task_id = agent_tasks.write_task([Text("nobody answers")])
    assert agent_tasks.wait_answer(task_id, timeout=0.2, poll=0.05) is None
    assert agent_tasks.pending() == []


def test_provider_round_trip(monkeypatch):
    monkeypatch.setenv("SOCIALS_AGENT", "1")
    provider = get_provider(config.resolve("learn"))

    def agent():
        for _ in range(100):
            task_id = agent_tasks.next_task()
            if task_id:
                agent_tasks.submit(task_id, "ready")
                return
            time.sleep(0.02)

    t = threading.Thread(target=agent)
    t.start()
    text, tokens = provider.complete([Text("Reply with: ready")])
    t.join()
    assert (text, tokens) == ("ready", None)


def test_config_agent_needs_no_key(monkeypatch):
    for name in ("LLM_API_KEY", "SOCIALS_AGENT", "SOCIALS_DEMO"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("LLM_PROVIDER", "agent")
    cfg = config.resolve()
    assert cfg.provider == "agent" and cfg.api_key is None


def test_socials_agent_flag_overrides_every_stage(monkeypatch):
    monkeypatch.setenv("SOCIALS_AGENT", "1")
    monkeypatch.setenv("LEARN_PROVIDER", "gemini")
    assert config.resolve("learn").provider == "agent"


def test_cli_routes_agent_commands():
    assert cli.resolve(["socials", "agent", "pipeline", "my-niche"]) == \
        ("socials.ai.cli.agent", ["pipeline", "my-niche"])
    assert cli.resolve(["socials", "agent", "submit", "id", "-"]) == \
        ("socials.ai.cli.agent", ["submit", "id", "-"])
    assert cli.resolve(["socials", "agent", "nope"]) is None


def test_gemini_learning_defaults_to_lite_unless_a_model_is_set(monkeypatch):
    for name in ("SOCIALS_AGENT", "SOCIALS_DEMO", "LLM_MODEL", "LEARN_MODEL", "LEARN_PROVIDER"):
        monkeypatch.setenv(name, "")
    monkeypatch.setenv("LLM_PROVIDER", "gemini")
    monkeypatch.setenv("LLM_API_KEY", "k")
    assert config.resolve("learn").model == "gemini-3.5-flash-lite"
    assert config.resolve().model == "gemini-3.5-flash"
    monkeypatch.setenv("LLM_MODEL", "gemini-x")
    assert config.resolve("learn").model == "gemini-x"

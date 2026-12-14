import json
import subprocess

import pytest

from socials.ai import config
from socials.ai.media import Blob, Text
from socials.ai.providers import claude_code
from socials.ai.providers.base import ProviderError

CFG = config.ModelConfig(provider="claude-code", model="sonnet", api_key=None, base_url=None)
RESULT = {"type": "result", "is_error": False, "result": '{"ok": true}',
          "usage": {"input_tokens": 3, "output_tokens": 5, "cache_creation_input_tokens": 100}}


def _run(stdout, calls):
    def fake(cmd, input, capture_output, text, timeout, cwd):
        calls.append({"cmd": cmd, "input": input})
        return subprocess.CompletedProcess(cmd, 0, stdout=stdout, stderr="")
    return fake


@pytest.fixture(autouse=True)
def _binary(monkeypatch):
    monkeypatch.setattr(claude_code.shutil, "which", lambda b: "/usr/bin/claude")
    monkeypatch.setattr(claude_code.time, "sleep", lambda s: None)


def test_sends_text_and_images_inline_without_tools(monkeypatch):
    calls = []
    monkeypatch.setattr(claude_code.subprocess, "run", _run('{"type":"system"}\n' + json.dumps(RESULT), calls))
    text, tokens = claude_code.ClaudeCodeProvider(CFG).complete([Text("hi"), Blob("image/png", b"x")], expect_json=True)

    assert text == '{"ok": true}' and tokens == 108
    cmd = calls[0]["cmd"]
    assert cmd[cmd.index("--tools") + 1] == "" and "--strict-mcp-config" in cmd and cmd[cmd.index("--model") + 1] == "sonnet"
    content = json.loads(calls[0]["input"])["message"]["content"]
    assert [c["type"] for c in content] == ["text", "image", "text"]


def test_error_result_is_retried_then_raised(monkeypatch):
    calls = []
    bad = json.dumps({"type": "result", "is_error": True, "result": "rate limited"})
    monkeypatch.setattr(claude_code.subprocess, "run", _run(bad, calls))
    with pytest.raises(ProviderError, match="rate limited"):
        claude_code.ClaudeCodeProvider(CFG).complete([Text("hi")], max_retries=2)
    assert len(calls) == 3


def test_missing_binary_says_how_to_fix(monkeypatch):
    monkeypatch.setattr(claude_code.shutil, "which", lambda b: None)
    with pytest.raises(ProviderError, match="install Claude Code"):
        claude_code.ClaudeCodeProvider(CFG).complete([Text("hi")])


def test_config_needs_no_key(monkeypatch):
    monkeypatch.setattr(config, "load_dotenv", lambda: None)
    for name in ("LLM_API_KEY", "LLM_MODEL", "SOCIALS_DEMO"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("LLM_PROVIDER", "claude-code")
    cfg = config.resolve()
    assert cfg.provider == "claude-code" and cfg.model == "sonnet" and cfg.api_key is None

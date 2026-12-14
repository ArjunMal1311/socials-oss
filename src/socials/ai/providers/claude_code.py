"""Claude through the Claude Code CLI (`claude -p`), using the CLI's own login: no API key needed.

Each call is one headless, tool-less turn: our own system prompt, no MCP servers, no slash commands, no saved session,
run from the temp dir so no project CLAUDE.md is picked up. Images go inline as stream-json content blocks.
LLM_MODEL is any model name the CLI accepts (default `sonnet`); CLAUDE_CODE_BIN points at the binary (default `claude`).
"""
import json
import os
import shutil
import subprocess
import tempfile
import time

from socials.ai.providers.anthropic import AnthropicProvider
from socials.ai.providers.base import Capabilities, Provider, ProviderError

SYSTEM_PROMPT = "You are a careful analyst. Follow the user's instructions exactly and answer in the format they ask for."


def binary() -> str:
    return os.getenv("CLAUDE_CODE_BIN") or "claude"


def command(model: str) -> list:
    return [binary(), "-p", "--input-format", "stream-json", "--output-format", "stream-json", "--verbose",
            "--model", model, "--system-prompt", SYSTEM_PROMPT, "--tools", "", "--strict-mcp-config",
            "--mcp-config", '{"mcpServers":{}}', "--disable-slash-commands", "--no-session-persistence"]


def parse_result(stdout: str) -> dict:
    """The final `result` event of a stream-json run."""
    for line in reversed(stdout.splitlines()):
        try:
            event = json.loads(line)
        except ValueError:
            continue
        if event.get("type") == "result":
            return event
    raise ProviderError("claude-code: no result in the CLI output")


class ClaudeCodeProvider(Provider):
    capabilities = Capabilities(images=True, video=False, json_mode=False)

    def message(self, parts, expect_json: bool) -> str:
        content = AnthropicProvider(self.cfg).build_body(parts, expect_json)["messages"][0]["content"]
        return json.dumps({"type": "user", "message": {"role": "user", "content": content}}) + "\n"

    def complete(self, parts, expect_json=False, timeout=180, max_retries=3, log=lambda m: None):
        if not shutil.which(binary()):
            raise ProviderError(f"claude-code: '{binary()}' not found; install Claude Code and run `claude` once to log in")
        payload = self.message(parts, expect_json)
        last = "unknown error"
        for attempt in range(max_retries + 1):
            try:
                run = subprocess.run(command(self.cfg.model), input=payload, capture_output=True, text=True,
                                     timeout=timeout, cwd=tempfile.gettempdir())
                result = parse_result(run.stdout)
                if not result.get("is_error") and result.get("result"):
                    usage = result.get("usage") or {}
                    tokens = sum(usage.get(k) or 0 for k in ("input_tokens", "output_tokens",
                                                             "cache_creation_input_tokens", "cache_read_input_tokens"))
                    tokens_in = sum(usage.get(k) or 0 for k in ("input_tokens", "cache_creation_input_tokens",
                                                                "cache_read_input_tokens"))
                    self.last_usage = (tokens_in, usage.get("output_tokens") or 0, result.get("total_cost_usd"), False)
                    return result["result"], tokens or None
                last = str(result.get("result") or result.get("subtype") or "empty answer")[:300]
            except subprocess.TimeoutExpired:
                last = f"timed out after {timeout}s"
            except ProviderError as e:
                last = str(e)
            if attempt < max_retries:
                log(f"claude-code: {last}; retrying")
                time.sleep(min(30, 2 ** (attempt + 1)))
        raise ProviderError(f"claude-code: {last}")

"""Provider adapters. get_provider(cfg) picks one from the config's provider name."""
from socials.ai.config import ModelConfig
from socials.ai.providers.agent import AgentProvider
from socials.ai.providers.anthropic import AnthropicProvider
from socials.ai.providers.claude_code import ClaudeCodeProvider
from socials.ai.providers.base import Capabilities, Provider, ProviderError
from socials.ai.providers.demo import DemoProvider
from socials.ai.providers.gemini import GeminiProvider
from socials.ai.providers.openai_compat import OpenAICompatProvider

_BY_NAME = {"gemini": GeminiProvider, "anthropic": AnthropicProvider, "openai": OpenAICompatProvider,
            "claude-code": ClaudeCodeProvider, "agent": AgentProvider,
            "demo": DemoProvider}


def get_provider(cfg: ModelConfig) -> Provider:
    return _BY_NAME[cfg.provider](cfg)


__all__ = ["get_provider", "Provider", "ProviderError", "Capabilities"]

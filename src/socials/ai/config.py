"""Which model to call, read from the environment.

    LLM_PROVIDER   agent | gemini | anthropic | openai | claude-code   (default: gemini)
                   agent: the coding agent running `socials agent run ...` answers each call (no key)
    LLM_MODEL      model id; gemini and anthropic have a default, openai needs one
    LLM_API_KEY    the key for that provider (GEMINI_API_KEY / ANTHROPIC_API_KEY / OPENAI_API_KEY also work);
                   claude-code needs none: it uses the Claude Code CLI's own login
    LLM_BASE_URL   openai only: any OpenAI-compatible server (OpenRouter, Groq, Ollama, vLLM, ...)

The steps that look at video (learning, analyze) can use their own model: LEARN_PROVIDER / LEARN_MODEL /
LEARN_API_KEY / LEARN_BASE_URL override the LLM_* values there. Unset fields fall back to LLM_*.
"""
import os
from dataclasses import dataclass
from typing import Optional

from dotenv import load_dotenv

PROVIDERS = ("gemini", "anthropic", "openai", "claude-code", "agent")
NO_KEY_PROVIDERS = ("claude-code", "agent")

DEFAULT_MODELS = {
    "gemini": "gemini-3.5-flash",
    "anthropic": "claude-sonnet-5-5",
    "claude-code": "sonnet",
    "agent": "agent",
}

# Learning sends one large call per reel (20 frames + transcript). On free Gemini keys the lite model has about 3x
# the per-minute and 25x the per-day quota of flash, and flash was often overloaded (seen 2026-12-13).
STAGE_DEFAULT_MODELS = {
    ("gemini", "learn"): "gemini-3.5-flash-lite",
}

KEY_FALLBACK_ENV = {
    "gemini": "GEMINI_API_KEY",
    "anthropic": "ANTHROPIC_API_KEY",
    "openai": "OPENAI_API_KEY",
}

OPENAI_DEFAULT_BASE_URL = "https://api.openai.com/v1"


class ConfigError(Exception):
    """The environment does not describe a usable model (unknown provider, missing key or model)."""


@dataclass(frozen=True)
class ModelConfig:
    provider: str
    model: str
    api_key: Optional[str]
    base_url: Optional[str]
    stage: str = "default"


def _env(stage: str, field: str) -> Optional[str]:
    if stage != "default":
        value = os.getenv(f"{stage.upper()}_{field}")
        if value and value.strip():
            return value.strip()
    value = os.getenv(f"LLM_{field}")
    return value.strip() if value and value.strip() else None


def resolve(stage: str = "default", model_override: Optional[str] = None) -> ModelConfig:
    """The model config for a stage. Raises ConfigError with a message a user can act on."""
    load_dotenv()
    if flag_env("SOCIALS_DEMO"):   # `socials demo`: answers come from socials.demo.data, no network
        return ModelConfig(provider="demo", model="demo", api_key=None, base_url=None, stage=stage)
    if flag_env("SOCIALS_AGENT"):  # set by `socials agent run`: every stage goes to the agent
        return ModelConfig(provider="agent", model="agent", api_key=None, base_url=None, stage=stage)
    provider = (_env(stage, "PROVIDER") or "gemini").lower()
    if provider not in PROVIDERS:
        raise ConfigError(f"LLM_PROVIDER={provider!r} is not supported; use one of {', '.join(PROVIDERS)}.")

    model = (model_override or _env(stage, "MODEL") or STAGE_DEFAULT_MODELS.get((provider, stage))
             or DEFAULT_MODELS.get(provider))
    if not model:
        raise ConfigError(f"Set LLM_MODEL (or {stage.upper()}_MODEL): provider {provider!r} has no default model.")

    api_key = _env(stage, "API_KEY") or (os.getenv(KEY_FALLBACK_ENV.get(provider, "")) or "").strip() or None
    base_url = _env(stage, "BASE_URL")
    if provider == "openai":
        base_url = (base_url or OPENAI_DEFAULT_BASE_URL).rstrip("/")
        # a local OpenAI-compatible server (Ollama, vLLM) may need no key
        if not api_key and base_url == OPENAI_DEFAULT_BASE_URL:
            raise ConfigError("Set LLM_API_KEY (or OPENAI_API_KEY) for provider 'openai'.")
    elif provider not in NO_KEY_PROVIDERS and not api_key:
        raise ConfigError(f"Set LLM_API_KEY (or {KEY_FALLBACK_ENV[provider]}) for provider {provider!r}, "
                          "or skip keys: `socials agent pipeline <profile>` uses your coding agent as the model.")

    return ModelConfig(provider=provider, model=model, api_key=api_key, base_url=base_url, stage=stage)


def int_env(name: str, default: int) -> int:
    try:
        return int(os.getenv(name, default))
    except (TypeError, ValueError):
        return default


def flag_env(name: str) -> bool:
    return (os.getenv(name) or "").strip().lower() in ("1", "true", "yes", "on")

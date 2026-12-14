"""Anthropic Claude (api.anthropic.com Messages API). Takes images; video arrives as frames."""
import os
from typing import List

from socials.ai.media import Blob, Part, Text
from socials.ai.providers.base import Capabilities, Provider, ProviderError, post_json

API_URL = "https://api.anthropic.com/v1/messages"
IMAGE_TYPES = {"image/jpeg", "image/png", "image/gif", "image/webp"}


class AnthropicProvider(Provider):
    capabilities = Capabilities(images=True, video=False, json_mode=False)

    def build_body(self, parts: List[Part], expect_json: bool) -> dict:
        content = []
        for p in parts:
            if isinstance(p, Text):
                content.append({"type": "text", "text": p.text})
            elif isinstance(p, Blob) and p.mime_type in IMAGE_TYPES:
                content.append({"type": "image",
                                "source": {"type": "base64", "media_type": p.mime_type, "data": p.b64()}})
        if expect_json:
            content.append({"type": "text", "text": "Answer with one JSON value only, no prose and no code fence."})
        return {"model": self.cfg.model, "max_tokens": int(os.getenv("LLM_MAX_TOKENS", "16000")),
                "messages": [{"role": "user", "content": content}]}

    def complete(self, parts, expect_json=False, timeout=180, max_retries=3, log=lambda m: None):
        data = post_json(self.cfg.base_url or API_URL,
                         {"x-api-key": self.cfg.api_key or "", "anthropic-version": "2023-06-01",
                          "content-type": "application/json"},
                         self.build_body(parts, expect_json), timeout, max_retries, "anthropic", log)
        text = "".join(b.get("text", "") for b in data.get("content", []) if b.get("type") == "text")
        if not text:
            raise ProviderError(f"anthropic returned an empty answer (stop: {data.get('stop_reason')})")
        usage = data.get("usage") or {}
        self.last_usage = (usage.get("input_tokens", 0), usage.get("output_tokens", 0), None, False)
        return text, (usage.get("input_tokens", 0) + usage.get("output_tokens", 0)) or None

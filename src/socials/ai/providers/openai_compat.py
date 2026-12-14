"""OpenAI and every OpenAI-compatible server (OpenRouter, Groq, Together, DeepSeek, Ollama, vLLM, ...).

Images go as data URLs; video arrives as frames. Set LLM_VISION=0 for a text-only model: images are then
left out and the learning step works from caption and transcript.
"""
import os
from typing import List

from socials.ai.config import OPENAI_DEFAULT_BASE_URL
from socials.ai.media import Blob, Part, Text
from socials.ai.providers.base import Capabilities, Provider, ProviderError, post_json


class OpenAICompatProvider(Provider):

    def __init__(self, cfg):
        super().__init__(cfg)
        vision = (os.getenv("LLM_VISION") or "1").strip().lower() not in ("0", "false", "no", "off")
        self.capabilities = Capabilities(images=vision, video=False,
                                         json_mode=(cfg.base_url or OPENAI_DEFAULT_BASE_URL) == OPENAI_DEFAULT_BASE_URL)

    def build_body(self, parts: List[Part], expect_json: bool) -> dict:
        content = []
        for p in parts:
            if isinstance(p, Text):
                content.append({"type": "text", "text": p.text})
            elif isinstance(p, Blob) and p.kind == "image" and self.capabilities.images:
                content.append({"type": "image_url", "image_url": {"url": f"data:{p.mime_type};base64,{p.b64()}"}})
        if expect_json:
            content.append({"type": "text", "text": "Answer with one JSON value only, no prose and no code fence."})
        # a text-only server may reject the list form, so send plain text when there are no images
        message = content if any(c["type"] == "image_url" for c in content) else "\n\n".join(c["text"] for c in content)
        body = {"model": self.cfg.model, "messages": [{"role": "user", "content": message}]}
        if expect_json and self.capabilities.json_mode:
            body["response_format"] = {"type": "json_object"}
        return body

    def complete(self, parts, expect_json=False, timeout=180, max_retries=3, log=lambda m: None):
        headers = {"Content-Type": "application/json"}
        if self.cfg.api_key:
            headers["Authorization"] = f"Bearer {self.cfg.api_key}"
        data = post_json(f"{self.cfg.base_url or OPENAI_DEFAULT_BASE_URL}/chat/completions", headers,
                         self.build_body(parts, expect_json), timeout, max_retries, "openai", log)
        choices = data.get("choices") or []
        text = ((choices[0].get("message") or {}).get("content") if choices else None) or ""
        if isinstance(text, list):
            text = "".join(c.get("text", "") for c in text if isinstance(c, dict))
        if not text:
            raise ProviderError("openai-compatible server returned an empty answer")
        usage = data.get("usage") or {}
        self.last_usage = (usage.get("prompt_tokens"), usage.get("completion_tokens"), None, False)
        return text, usage.get("total_tokens")

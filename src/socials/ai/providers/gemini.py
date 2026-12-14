"""Google Gemini (generativelanguage.googleapis.com, or LLM_BASE_URL). Takes images, audio and short video inline."""
from typing import List

from socials.ai.media import Blob, Part, Text
from socials.ai.providers.base import Capabilities, Provider, ProviderError, post_json

API_BASE = "https://generativelanguage.googleapis.com"
PATH = "/v1beta/models/{model}:generateContent"


class GeminiProvider(Provider):
    capabilities = Capabilities(images=True, video=True, json_mode=True)

    def build_body(self, parts: List[Part], expect_json: bool) -> dict:
        out = []
        for p in parts:
            if isinstance(p, Text):
                out.append({"text": p.text})
            elif isinstance(p, Blob):
                out.append({"inline_data": {"mime_type": p.mime_type, "data": p.b64()}})
        body = {"contents": [{"role": "user", "parts": out}]}
        if expect_json:
            body["generationConfig"] = {"responseMimeType": "application/json"}
        return body

    def complete(self, parts, expect_json=False, timeout=180, max_retries=3, log=lambda m: None):
        base = (self.cfg.base_url or API_BASE).rstrip("/")   # LLM_BASE_URL: e.g. a key gateway in front of Gemini
        data = post_json(base + PATH.format(model=self.cfg.model),
                         {"x-goog-api-key": self.cfg.api_key or "", "Content-Type": "application/json"},
                         self.build_body(parts, expect_json), timeout, max_retries, "gemini", log)
        candidates = data.get("candidates") or []
        if not candidates:
            reason = (data.get("promptFeedback") or {}).get("blockReason")
            raise ProviderError(f"gemini returned no answer{f' (blocked: {reason})' if reason else ''}")
        text = "".join(p.get("text", "") for p in (candidates[0].get("content") or {}).get("parts", []))
        if not text:
            raise ProviderError(f"gemini returned an empty answer (finish: {candidates[0].get('finishReason')})")
        meta = data.get("usageMetadata") or {}
        self.last_usage = (meta.get("promptTokenCount"), (meta.get("candidatesTokenCount") or 0)
                           + (meta.get("thoughtsTokenCount") or 0), None, False)
        return text, meta.get("totalTokenCount")

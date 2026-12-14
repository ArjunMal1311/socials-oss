"""The one way to call a model: AIRequestBuilder (see CLAUDE.md).

    text, tokens = AIRequestBuilder().with_prompt("...").with_media(path).build()
    text, tokens = AIRequestBuilder().for_stage("learn").with_prompt(p).with_media_urls(urls).expect_json().build()

The provider and model come from the environment (socials.ai.config). Leave using_model() out unless a
caller really needs a different model. build() returns (text, total_tokens), or (None, None) on failure.

Video: a model that takes video (Gemini) gets the file when AI_NATIVE_VIDEO=1; otherwise every provider
gets the same frames + transcript from reel_digest.
"""
import os
from typing import List, Optional, Union

from socials.ai import config
from socials.ai.media import Blob, Part, Text, download, encode_inline_media, parts_from_inline, read_file
from socials.ai.providers import ProviderError, get_provider
from socials.ai.reel_digest import DigestError, digest_video
from socials.utils import costs
from socials.utils.logger_util import _log

NATIVE_VIDEO_MAX_BYTES = 18 * 1024 * 1024


def _log_ai(message: str, verbose: bool = False, **kw) -> None:
    _log(message, verbose, None, log_caller_file="ai", **kw)


def _expand_media(blobs: List[Blob], provider, verbose: bool) -> List[Part]:
    """Turn each blob into parts this provider can take: video -> native or frames+transcript, images kept
    only when the provider takes images, audio only for providers that take video (Gemini)."""
    caps = provider.capabilities
    out: List[Part] = []
    for blob in blobs:
        if blob.kind == "video":
            if caps.video and config.flag_env("AI_NATIVE_VIDEO") and len(blob.data) <= NATIVE_VIDEO_MAX_BYTES:
                out.append(blob)
            else:
                out.extend(digest_video(blob, with_frames=caps.images))
        elif blob.kind == "image":
            if caps.images:
                out.append(blob)
            else:
                _log_ai("Model does not take images; an image was left out of the prompt.", verbose, is_warning=True)
        elif blob.kind == "audio" and caps.video:
            out.append(blob)
        else:
            _log_ai(f"Left out media of type {blob.mime_type}: this model cannot take it.", verbose, is_warning=True)
    return out


def generate(prompt_text: Optional[str] = None, media_path: Optional[str] = None,
             media_urls: Optional[List[str]] = None, prompt_parts: Optional[List[Union[str, dict]]] = None,
             model_name: Optional[str] = None, stage: str = "default", expect_json: bool = False,
             verbose: bool = False, max_retries: int = 3, request_timeout_seconds: Optional[float] = None,
             **_ignored) -> tuple:
    """One model call. Returns (text, total_tokens), or (None, None) on failure (the reason is logged)."""
    if not (prompt_text or prompt_parts):
        _log_ai("A prompt is required.", True, is_error=True)
        return None, None
    try:
        cfg = config.resolve(stage, model_override=model_name)
    except config.ConfigError as e:
        _log_ai(str(e), True, is_error=True)
        return None, None
    provider = get_provider(cfg)

    if cfg.provider == "demo":   # demo posts have no real media to fetch
        media_path, media_urls, prompt_parts = None, None, [p for p in (prompt_parts or []) if isinstance(p, str)]
    try:
        blobs: List[Blob] = []
        if media_path:
            paths = media_path if isinstance(media_path, list) else [media_path]
            blobs.extend(read_file(p) for p in paths if p and os.path.exists(p))
        for url in media_urls or []:
            blobs.append(download(url))
        inline = parts_from_inline(prompt_parts)
        blobs.extend(p for p in inline if isinstance(p, Blob))
        parts: List[Part] = _expand_media(blobs, provider, verbose)
        parts.extend(p for p in inline if isinstance(p, Text))
        if prompt_text:
            parts.append(Text(prompt_text))
    except (OSError, ValueError, DigestError) as e:
        _log_ai(f"Could not prepare the media for {cfg.provider}/{cfg.model}: {e}", True, is_error=True)
        return None, None
    except Exception as e:  # network errors while downloading media urls
        _log_ai(f"Could not fetch media: {e}", True, is_error=True)
        return None, None

    try:
        text, tokens = provider.complete(parts, expect_json=expect_json,
                                         timeout=request_timeout_seconds or 180, max_retries=max_retries,
                                         log=lambda m: _log_ai(m, True, is_warning=True))
    except ProviderError as e:
        _log_ai(f"{cfg.provider}/{cfg.model}: {e}", True, is_error=True)
        return None, None
    _log_ai(f"Generated via {cfg.provider}/{cfg.model} ({tokens} tokens)", verbose)
    usage = getattr(provider, "last_usage", None)
    if usage:
        tokens_in, tokens_out, cost, estimated = usage
        costs.record_ai(cfg.provider, cfg.model, stage, tokens_in, tokens_out, cost, estimated)
    elif tokens:
        costs.record_ai(cfg.provider, cfg.model, stage, tokens, 0)
    return text, tokens


class AIRequestBuilder:

    def __init__(self):
        self._prompt_text: Optional[str] = None
        self._prompt_parts: Optional[List] = None
        self._media_path = None
        self._media_urls: Optional[List[str]] = None
        self._model_name: Optional[str] = None
        self._stage = "default"
        self._expect_json = False
        self._verbose = False
        self._max_retries = 3
        self._timeout: Optional[float] = None

    def with_prompt(self, text: str) -> "AIRequestBuilder":
        self._prompt_text = text
        return self

    def with_parts(self, parts: Optional[List[Union[str, dict]]]) -> "AIRequestBuilder":
        self._prompt_parts = parts
        return self

    def with_media(self, path) -> "AIRequestBuilder":
        self._media_path = path
        return self

    def with_media_url(self, url: Optional[str]) -> "AIRequestBuilder":
        self._media_urls = [url] if url else None
        return self

    def with_media_urls(self, urls: Optional[List[str]]) -> "AIRequestBuilder":
        self._media_urls = list(urls) if urls else None
        return self

    def using_model(self, model: Optional[str]) -> "AIRequestBuilder":
        self._model_name = model
        return self

    def for_stage(self, stage: str) -> "AIRequestBuilder":
        """Use <STAGE>_PROVIDER / _MODEL / _API_KEY / _BASE_URL when set (e.g. "learn")."""
        self._stage = stage
        return self

    def expect_json(self) -> "AIRequestBuilder":
        """Ask the provider for a JSON answer (native JSON mode where it has one)."""
        self._expect_json = True
        return self

    def verbose(self) -> "AIRequestBuilder":
        self._verbose = True
        return self

    def max_retries(self, n: int) -> "AIRequestBuilder":
        self._max_retries = n
        return self

    def timeout(self, seconds: float) -> "AIRequestBuilder":
        self._timeout = seconds
        return self

    def build(self) -> tuple:
        """Send the request. Returns (text, total_tokens), or (None, None) on failure."""
        return generate(prompt_text=self._prompt_text, media_path=self._media_path, media_urls=self._media_urls,
                        prompt_parts=self._prompt_parts, model_name=self._model_name, stage=self._stage,
                        expect_json=self._expect_json, verbose=self._verbose, max_retries=self._max_retries,
                        request_timeout_seconds=self._timeout)


__all__ = ["AIRequestBuilder", "generate", "encode_inline_media"]

"""Contract tests: every adapter turns the same parts into its provider's request format, reads the answer,
retries on rate limits and gives a clear error on a bad key. No network: requests.post is replaced."""
import base64

import pytest

from socials.ai import client, config
from socials.ai.media import Blob, Text
from socials.ai.providers import ProviderError, base, get_provider

PNG = Blob("image/png", b"\x89PNG fake")

ANSWERS = {
    "gemini": {"candidates": [{"content": {"parts": [{"text": '{"a": 1}'}]}}], "usageMetadata": {"totalTokenCount": 7}},
    "anthropic": {"content": [{"type": "text", "text": '{"a": 1}'}], "usage": {"input_tokens": 5, "output_tokens": 2}},
    "openai": {"choices": [{"message": {"content": '{"a": 1}'}}], "usage": {"total_tokens": 7}},
}


class FakeResp:
    def __init__(self, status, body, headers=None):
        self.status_code, self._body, self.headers, self.text = status, body, headers or {}, str(body)

    def json(self):
        return self._body


@pytest.fixture
def calls(monkeypatch):
    sent = []
    queue = []

    def fake_post(url, headers=None, json=None, timeout=None):
        sent.append({"url": url, "headers": headers, "json": json})
        return queue.pop(0)

    monkeypatch.setattr(base.requests, "post", fake_post)
    monkeypatch.setattr(base.time, "sleep", lambda s: None)
    return sent, queue


def cfg(provider, base_url=None):
    return config.ModelConfig(provider=provider, model="m-1", api_key="k-1", base_url=base_url)


@pytest.mark.parametrize("name", ["gemini", "anthropic", "openai"])
def test_text_and_image_round_trip(calls, name):
    sent, queue = calls
    queue.append(FakeResp(200, ANSWERS[name]))
    text, tokens = get_provider(cfg(name)).complete([PNG, Text("describe")])
    assert text == '{"a": 1}' and tokens == 7
    body = sent[0]["json"]
    flat = repr(body)
    assert "describe" in flat
    assert base64.b64encode(PNG.data).decode() in flat     # the image went in


@pytest.mark.parametrize("name", ["gemini", "anthropic", "openai"])
def test_rate_limit_is_retried_then_succeeds(calls, name):
    sent, queue = calls
    queue.extend([FakeResp(429, {"error": {"message": "slow down"}}, {"Retry-After": "1"}), FakeResp(200, ANSWERS[name])])
    text, _ = get_provider(cfg(name)).complete([Text("hi")], max_retries=2)
    assert text == '{"a": 1}' and len(sent) == 2


@pytest.mark.parametrize("name", ["gemini", "anthropic", "openai"])
def test_bad_key_is_not_retried_and_says_check_the_key(calls, name):
    sent, queue = calls
    queue.append(FakeResp(401, {"error": {"message": "invalid api key"}}))
    with pytest.raises(ProviderError, match="check the API key"):
        get_provider(cfg(name)).complete([Text("hi")], max_retries=3)
    assert len(sent) == 1


def test_json_mode_uses_each_providers_native_switch(calls):
    sent, queue = calls
    queue.extend([FakeResp(200, ANSWERS["gemini"]), FakeResp(200, ANSWERS["openai"]), FakeResp(200, ANSWERS["anthropic"])])
    get_provider(cfg("gemini")).complete([Text("x")], expect_json=True)
    get_provider(cfg("openai", "https://api.openai.com/v1")).complete([Text("x")], expect_json=True)
    get_provider(cfg("anthropic")).complete([Text("x")], expect_json=True)
    assert sent[0]["json"]["generationConfig"]["responseMimeType"] == "application/json"
    assert sent[1]["json"]["response_format"] == {"type": "json_object"}
    assert "JSON" in repr(sent[2]["json"]["messages"])


def test_openai_compatible_server_gets_plain_text_and_no_json_switch(calls, monkeypatch):
    sent, queue = calls
    queue.append(FakeResp(200, ANSWERS["openai"]))
    get_provider(cfg("openai", "http://localhost:11434/v1")).complete([Text("x")], expect_json=True)
    assert sent[0]["url"] == "http://localhost:11434/v1/chat/completions"
    assert isinstance(sent[0]["json"]["messages"][0]["content"], str)
    assert "response_format" not in sent[0]["json"]


def test_text_only_model_leaves_images_out(calls, monkeypatch):
    monkeypatch.setenv("LLM_VISION", "0")
    sent, queue = calls
    queue.append(FakeResp(200, ANSWERS["openai"]))
    p = get_provider(cfg("openai", "http://localhost:11434/v1"))
    assert p.capabilities.images is False
    p.complete([PNG, Text("x")])
    assert "image_url" not in repr(sent[0]["json"])


# ---- config ----

def clear_env(monkeypatch):
    for k in ["LLM_PROVIDER", "LLM_MODEL", "LLM_API_KEY", "LLM_BASE_URL", "LEARN_PROVIDER", "LEARN_MODEL",
              "LEARN_API_KEY", "LEARN_BASE_URL", "GEMINI_API_KEY", "ANTHROPIC_API_KEY", "OPENAI_API_KEY"]:
        monkeypatch.delenv(k, raising=False)
    monkeypatch.setattr(config, "load_dotenv", lambda: None)


def test_config_defaults_to_gemini_with_its_key(monkeypatch):
    clear_env(monkeypatch)
    monkeypatch.setenv("GEMINI_API_KEY", "g")
    c = config.resolve()
    assert (c.provider, c.model, c.api_key) == ("gemini", config.DEFAULT_MODELS["gemini"], "g")


def test_learn_stage_overrides_only_what_it_sets(monkeypatch):
    clear_env(monkeypatch)
    monkeypatch.setenv("LLM_PROVIDER", "anthropic")
    monkeypatch.setenv("LLM_API_KEY", "a")
    monkeypatch.setenv("LEARN_PROVIDER", "gemini")
    monkeypatch.setenv("LEARN_API_KEY", "g")
    assert config.resolve().provider == "anthropic"
    learn = config.resolve("learn")
    assert (learn.provider, learn.api_key) == ("gemini", "g")


@pytest.mark.parametrize("env,msg", [
    ({"LLM_PROVIDER": "cohere"}, "not supported"),
    ({"LLM_PROVIDER": "anthropic"}, "LLM_API_KEY"),
    ({"LLM_PROVIDER": "openai", "LLM_API_KEY": "k"}, "LLM_MODEL"),
])
def test_config_errors_say_what_to_set(monkeypatch, env, msg):
    clear_env(monkeypatch)
    for k, v in env.items():
        monkeypatch.setenv(k, v)
    with pytest.raises(config.ConfigError, match=msg):
        config.resolve()


def test_local_openai_compatible_server_needs_no_key(monkeypatch):
    clear_env(monkeypatch)
    monkeypatch.setenv("LLM_PROVIDER", "openai")
    monkeypatch.setenv("LLM_MODEL", "llama3.2-vision")
    monkeypatch.setenv("LLM_BASE_URL", "http://localhost:11434/v1/")
    c = config.resolve()
    assert c.base_url == "http://localhost:11434/v1" and c.api_key is None


# ---- client: video goes native or as frames ----

class RecordingProvider:
    def __init__(self, caps):
        self.capabilities = caps
        self.parts = None

    def complete(self, parts, **kw):
        self.parts = parts
        return "ok", 1


@pytest.mark.parametrize("native_flag,video_cap,expect_native", [("1", True, True), ("", True, False), ("1", False, False)])
def test_video_is_sent_native_only_when_allowed(monkeypatch, tmp_path, native_flag, video_cap, expect_native):
    clear_env(monkeypatch)
    monkeypatch.setenv("GEMINI_API_KEY", "g")
    monkeypatch.setenv("AI_NATIVE_VIDEO", native_flag)
    video = tmp_path / "v.mp4"
    video.write_bytes(b"\x00" * 100)
    prov = RecordingProvider(base.Capabilities(images=True, video=video_cap, json_mode=False))
    monkeypatch.setattr(client, "get_provider", lambda c: prov)
    monkeypatch.setattr(client, "digest_video", lambda blob, with_frames: [Text("[t=0.0s]"), PNG, Text("TRANSCRIPT")])
    assert client.AIRequestBuilder().with_prompt("p").with_media(str(video)).build() == ("ok", 1)
    kinds = [getattr(p, "mime_type", "text") for p in prov.parts]
    assert ("video/mp4" in kinds) is expect_native
    assert ("image/png" in kinds) is (not expect_native)
    assert isinstance(prov.parts[-1], Text) and prov.parts[-1].text == "p"


def test_missing_config_returns_none_without_calling(monkeypatch):
    clear_env(monkeypatch)
    monkeypatch.setenv("LLM_PROVIDER", "anthropic")
    assert client.AIRequestBuilder().with_prompt("p").build() == (None, None)

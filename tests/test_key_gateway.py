"""Running behind a key gateway: LLM_BASE_URL for Gemini, APIFY_BASE_URL for Apify, and Apify follow-up calls
pinned (x-gw-key-id) to the key that started the run."""
import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from socials.ai.config import ModelConfig
from socials.ai.media import Text
from socials.ai.providers.gemini import GeminiProvider
from socials.apify import apify_runs as ar


class FakeGateway(BaseHTTPRequestHandler):
    seen = []

    def log_message(self, *args):
        pass

    def _answer(self, body, key_id: str = "") -> None:
        FakeGateway.seen.append((self.command, self.path, self.headers.get("x-gw-key-id")))
        data = json.dumps(body).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        if key_id:
            self.send_header("x-gw-key-id", key_id)
        self.end_headers()
        self.wfile.write(data)

    def do_POST(self):
        self.rfile.read(int(self.headers.get("Content-Length") or 0))
        if "generateContent" in self.path:
            self._answer({"candidates": [{"content": {"parts": [{"text": "ok"}]}}]})
        else:
            self._answer({"data": {"id": "run1", "defaultDatasetId": "ds1", "defaultKeyValueStoreId": "kv1"}},
                         key_id="abcdef0123456789")

    def do_GET(self):
        if self.path.startswith("/v2/actor-runs/"):
            self._answer({"data": {"id": "run1", "status": "SUCCEEDED", "defaultDatasetId": "ds1"}})
        else:
            self._answer([{"post": 1}, {"post": 2}])


@pytest.fixture
def gateway():
    FakeGateway.seen = []
    server = HTTPServer(("127.0.0.1", 0), FakeGateway)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{server.server_port}"
    server.shutdown()


def test_gemini_goes_to_llm_base_url(gateway):
    cfg = ModelConfig(provider="gemini", model="gemini-x", api_key="dummy", base_url=gateway + "/gemini/")
    text, _ = GeminiProvider(cfg).complete([Text("hi")])
    assert text == "ok"
    assert FakeGateway.seen[0][1] == "/gemini/v1beta/models/gemini-x:generateContent"


def test_apify_base_url_and_pinned_follow_ups(gateway, monkeypatch, tmp_path):
    monkeypatch.setenv("APIFY_BASE_URL", gateway)
    monkeypatch.setenv("APIFY_TOKEN", "dummy")
    ar._pins.clear()
    assert ar.get_token() == "dummy"          # no credit check through a gateway
    run = ar.start_run("apify/instagram-profile-scraper", {"usernames": ["a"]})
    run = ar.wait_for_run(run["id"], 5, poll_s=0)
    assert ar.download_dataset(run["defaultDatasetId"], str(tmp_path / "out.json")) == 2
    start, poll, download = FakeGateway.seen
    assert start[1].startswith("/v2/acts/apify~instagram-profile-scraper/runs") and start[2] is None
    assert poll == ("GET", "/v2/actor-runs/run1", "abcdef0123456789")
    assert download[1].startswith("/v2/datasets/ds1/items") and download[2] == "abcdef0123456789"


def test_apify_base_url_defaults_to_apify(monkeypatch):
    monkeypatch.delenv("APIFY_BASE_URL", raising=False)
    assert ar.api_base() == "https://api.apify.com/v2"
    monkeypatch.setenv("APIFY_BASE_URL", "http://127.0.0.1:8080/apify/v2/")
    assert ar.api_base() == "http://127.0.0.1:8080/apify/v2"

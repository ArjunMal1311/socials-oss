"""`./socials ai check`: does the configured model work for every step?

Prints the provider, model and what it can take, then makes three real calls (text, JSON, image) for the
default model and, when LEARN_* points somewhere else, for the learning model too. Exits 0 and prints
"socials ai check ok" when every step can run, 1 otherwise.
"""
import argparse
import base64
import json
import sys

from socials.ai import config
from socials.ai.client import generate
from socials.ai.providers import get_provider

# an 8x8 red PNG
RED_PNG = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAgAAAAICAIAAABLbSncAAAAEklEQVR4nGP4z8CAFWEXHbQSACj/P8Fu7N9hAAAAAElFTkSuQmCC")


def check_stage(stage: str) -> bool:
    try:
        cfg = config.resolve(stage)
    except config.ConfigError as e:
        print(f"[{stage}] config: FAIL  {e}")
        return False
    caps = get_provider(cfg).capabilities
    print(f"[{stage}] {cfg.provider} / {cfg.model}" + (f"  ({cfg.base_url})" if cfg.provider == "openai" else ""))
    print(f"[{stage}] takes images: {caps.images}   takes video: {caps.video}   native JSON: {caps.json_mode}")

    ok = True
    text, _ = generate(prompt_text="Reply with the single word: ready", stage=stage, max_retries=1)
    print(f"[{stage}] text:  {'ok' if text else 'FAIL'}")
    ok &= bool(text)

    raw, _ = generate(prompt_text='Return {"status": "ok"} as JSON.', stage=stage, expect_json=True, max_retries=1)
    try:
        cleaned = (raw or "").strip().removeprefix("```json").removeprefix("```").removesuffix("```").strip()
        parsed_ok = json.loads(cleaned).get("status") == "ok"
    except (ValueError, AttributeError):
        parsed_ok = False
    print(f"[{stage}] json:  {'ok' if parsed_ok else 'FAIL'}")
    ok &= parsed_ok

    if caps.images:
        img = {"mime_type": "image/png", "data": base64.b64encode(RED_PNG).decode()}
        answer, _ = generate(prompt_text="What colour is this image? One word.", prompt_parts=[img],
                             stage=stage, max_retries=1)
        seen = bool(answer) and "red" in answer.lower()
        print(f"[{stage}] image: {'ok' if seen else 'FAIL'}" + ("" if seen else f"  (answer: {answer!r})"))
        ok &= seen
    elif stage == "learn":
        print("[learn] image: skipped. This model cannot see images, so learning will use only the caption and "
              "transcript. Point LEARN_PROVIDER / LEARN_MODEL at a vision model for full breakdowns.")
    return ok


def main():
    argparse.ArgumentParser(description="Check that the configured model works for every step.").parse_args()
    stages = ["default"]
    if any(config._env("learn", f) != config._env("default", f) for f in ("PROVIDER", "MODEL", "API_KEY", "BASE_URL")):
        stages.append("learn")
    ok = all([check_stage(s) for s in stages])
    if not ok:
        sys.exit(1)
    print("socials ai check ok")


if __name__ == "__main__":
    main()

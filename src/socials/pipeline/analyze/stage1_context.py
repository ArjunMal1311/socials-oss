"""Stage 1 of the analyzer: for each post, ask the model what the video shows and says (hook, structure,
spoken dialogue or not, content category, engagement). The result is saved as the post's video_context. A
failed post must keep video_context NULL so the next run retries it.
"""
import json
import os
import mimetypes
import re
from typing import Any, Dict, List, Optional

from concurrent.futures import ThreadPoolExecutor

from socials.ai.client import AIRequestBuilder, encode_inline_media
from socials.ai.config import int_env
from socials.utils.logger_util import _log as log
from socials.db.creator_posts import InstagramCreatorPostsStorage



_STAGE1_PROMPT = """\
You are extracting structured metadata from a single Instagram post.
DO NOT judge the post. Only describe what is observable.

POST DATA:
  post_url:         {post_url}
  post_type:        {post_type}
  caption:          {caption}
  num_of_likes:     {num_of_likes}
  num_of_comments:  {num_of_comments}
  num_of_reposts:   {num_of_reposts}
  num_of_followers: {num_of_followers}
  music_name:       {music_name}
  duration_seconds: {duration_seconds}

If a video or image is attached, watch/view it and base your answers on what's actually shown —
do not rely on caption text alone when media is present. If no media is attached, infer from the
caption and engagement data only. Use "unclear" for any field that genuinely cannot be determined.
Use null for numeric fields with missing data.

This creator may make TALKING-HEAD content (on-camera narration) or SILENT/VISUAL content
(faceless, music-driven, no dialogue). Set has_spoken_dialogue based on what's actually in the
video/image, not assumptions. When has_spoken_dialogue is false, script_structure genuinely does
not apply — use "n/a_no_dialogue" for it, which is different from "unclear" (which means dialogue
exists but its structure can't be determined).

When has_spoken_dialogue is true, transcribe the spoken audio verbatim (word-for-word, including
filler words like "um"/"like" if present) into full_transcript — this is the creator's own voice on
their own post, transcribed for their own tone/voice analysis. When has_spoken_dialogue is false,
use "n/a_no_dialogue" for full_transcript instead of leaving it blank.

content_category describes the content SHAPE, not the topic — it must work the same way
regardless of niche (education, finance, travel, fitness, etc). There is no fixed list; write your
own 2-4 word snake_case label for the shape (e.g. tutorial_howto, comparison_vs, personal_story,
before_after_reveal, myth_bust, day_in_life, product_promo, trend_jack). Describe the shape, not
the subject matter — a finance "how to budget" and a travel "how to pack" are the same shape.

Respond ONLY as valid JSON — no prose, no markdown fences:
{{
  "post_url": "{post_url}",
  "post_type": "reel | carousel | image | text",

  "content_summary": "<one sentence — what this post is about>",
  "core_claim": "<the main value, story, or takeaway being communicated>",
  "has_personal_angle": true,
  "has_spoken_dialogue": false,

  "hook_opening_line": "<inferred first line or opening moment from caption>",
  "hook_type": "result_first | pain_first | contrarian | question | shock | unclear",
  "hook_names_tool_early": false,
  "hook_curiosity_gap_present": false,

  "script_structure": "linear | but_therefore | problem_solution | listicle | story | n/a_no_dialogue | unclear",
  "full_transcript": "<verbatim spoken transcript, or 'n/a_no_dialogue' if has_spoken_dialogue is false>",
  "micro_loop_present": false,
  "before_after_present": false,
  "solution_position": "early | middle | late | none",

  "archetype_inferred": "absurdity | cleverness | perspective_shift | viewer_connection | tension_building | unclear",
  "eov_inferred": "vindication | urgency | curiosity | relief | wonder | nostalgia | unclear",

  "content_category": "<your own 2-4 word snake_case content-shape label, or 'unclear'>",
  "outcome_quantified": false,
  "outcome_number": null,
  "detail_abstracted": true,

  "caption_strong_open": false,
  "caption_cta_trigger_present": false,
  "caption_specific_offer_named": false,
  "caption_hashtag_count": 0,

  "engagement_rate_pct": 0.0,
  "engagement_tier": "high | medium | low | unknown",
  "music_present": false,
  "duration_seconds": null
}}
"""


def _infer_post_type(post: Dict[str, Any]) -> str:
    """Guess 'reel', 'carousel', 'image' or 'unclear' from the post url and its media."""
    post_url = post.get("post_url", "")
    if "/reel/" in post_url:
        return "reel"
    video_urls = post.get("video_urls") or []
    image_urls = post.get("image_urls") or []
    if isinstance(video_urls, str):
        try:
            video_urls = json.loads(video_urls)
        except Exception:
            video_urls = []
    if isinstance(image_urls, str):
        try:
            image_urls = json.loads(image_urls)
        except Exception:
            image_urls = []
    if video_urls:
        return "reel"
    if isinstance(image_urls, list) and len(image_urls) > 1:
        return "carousel"
    if image_urls:
        return "image"
    return "unclear"


def _pick_media_url(post: Dict[str, Any]) -> Any:
    """The media url to send for a post: its first video, else first image, else its CDN link."""
    video_urls = post.get("video_urls") or []
    image_urls = post.get("image_urls") or []
    if isinstance(video_urls, str):
        try:
            video_urls = json.loads(video_urls)
        except Exception:
            video_urls = []
    if isinstance(image_urls, str):
        try:
            image_urls = json.loads(image_urls)
        except Exception:
            image_urls = []
    if video_urls:
        return video_urls[0]
    if image_urls:
        return image_urls[0]
    return post.get("cdn_link") or None


def _parse_json_response(raw: str, post_url: str, verbose: bool) -> Dict[str, Any]:
    try:
        clean = raw.strip()
        if clean.startswith("```"):
            clean = re.sub(r"```(?:json)?\n?|\n?```", "", clean).strip()
        return json.loads(clean)
    except (json.JSONDecodeError, ValueError):
        log(f"[stage1] Failed to parse JSON for {post_url}. Storing error marker.", verbose, is_warning=True)
        return {"post_url": post_url, "parse_error": True, "raw": raw[:500]}


def _prepare_stage1_item(post: Dict[str, Any], verbose: bool = False) -> Dict[str, Any]:
    """Build one post's prompt and engagement numbers (engagement rate when followers, likes and comments are
    known).
    """
    post_url = post.get("post_url", "")
    num_likes = post.get("num_of_likes", -1)
    num_comments = post.get("num_of_comments", -1)
    num_followers = post.get("num_of_followers", -1)

    if num_followers and num_followers > 0 and num_likes >= 0 and num_comments >= 0:
        eng_rate = round((num_likes + num_comments) / num_followers * 100, 2)
    else:
        eng_rate = 0.0

    prompt = _STAGE1_PROMPT.format(
        post_url=post_url,
        post_type=_infer_post_type(post),
        caption=(post.get("caption") or "").strip()[:1500],
        num_of_likes=num_likes,
        num_of_comments=num_comments,
        num_of_reposts=post.get("num_of_reposts", -1),
        num_of_followers=num_followers,
        music_name=post.get("music_name") or "",
        duration_seconds=post.get("duration_seconds") or "null",
    )

    media_path = None
    media_url = _pick_media_url(post)
    inline_parts = None
    if not media_url:
        local_path = post.get("local_path")
        if local_path and os.path.exists(local_path):
            mime = mimetypes.guess_type(local_path)[0] or ""
            if "video" in mime:
                media_path = local_path
            else:
                inline = encode_inline_media(local_path, verbose, None)
                if inline:
                    inline_parts = [inline]
        elif local_path:
            log(f"[stage1] local_path set but file missing on disk for {post_url}: {local_path}", verbose, is_warning=True)

    return {
        "post_url": post_url,
        "caption": post.get("caption") or "",
        "prompt": prompt,
        "media_path": media_path,
        "media_url": media_url,
        "inline_parts": inline_parts,
        "eng_rate": eng_rate,
    }


def _finalize_context(raw_result: Optional[str], item: Dict[str, Any], verbose: bool) -> Dict[str, Any]:
    """Parse the model's answer into a context dict; a missing or unreadable answer gives {gemini_failed:
    True} so it is retried.
    """
    post_url = item["post_url"]
    if not raw_result:
        log(f"[stage1] No Gemini response for {post_url}", verbose, is_warning=True)
        return {"post_url": post_url, "gemini_failed": True}

    context = _parse_json_response(raw_result, post_url, verbose)
    if context.get("engagement_rate_pct", 0.0) == 0.0 and item["eng_rate"] > 0:
        context["engagement_rate_pct"] = item["eng_rate"]
    context["caption_hashtag_count"] = len(re.findall(r"#\w+", item["caption"]))
    return context


def extract_video_context(
    post: Dict[str, Any],
    model_name: str,
    verbose: bool = False,
) -> Dict[str, Any]:
    """Stage 1 for ONE post, synchronously. Returns its context dict (or a failed marker)."""
    item = _prepare_stage1_item(post, verbose)

    raw_result, _ = (
        AIRequestBuilder()
        .with_prompt(item["prompt"])
        .with_media(item["media_path"])
        .with_media_url(item["media_url"])
        .with_parts(item["inline_parts"])
        .using_model(model_name)
        .for_stage("learn")
        .expect_json()
        .build()
    )

    return _finalize_context(raw_result, item, verbose)


def _store_context(post_url: str, context: Dict[str, Any], storage: InstagramCreatorPostsStorage, verbose: bool) -> bool:
    if context.get("gemini_failed") or context.get("parse_error"):
        log(f"[stage1] Skipping DB write for {post_url} (gemini_failed/parse_error) — will retry next run", verbose, is_warning=True)
        return False
    if storage.update_video_context(post_url, context, verbose):
        log(f"[stage1] ✓ Context saved for {post_url}", verbose)
        return True
    log(f"[stage1] DB update failed for {post_url}", verbose, is_error=True)
    return False


def run_stage1(
    posts: List[Dict[str, Any]],
    storage: InstagramCreatorPostsStorage,
    model_name: str,
    verbose: bool = False,
) -> int:
    """Run Stage 1 for many posts, AI_WORKERS (default 4) at a time, and save each successful context.
    Returns how many succeeded; a failed post keeps video_context NULL and is retried next run."""
    if not posts:
        return 0

    def one(post: Dict[str, Any]) -> bool:
        post_url = post.get("post_url", "")
        try:
            context = extract_video_context(post=post, model_name=model_name, verbose=verbose)
            return _store_context(post_url, context, storage, verbose)
        except Exception as e:
            log(f"[stage1] Error processing {post_url}: {e}", verbose, is_error=True)
            return False

    with ThreadPoolExecutor(max_workers=max(1, int_env("AI_WORKERS", 4))) as pool:
        success_count = sum(pool.map(one, posts))
    log(f"[stage1] Complete: {success_count}/{len(posts)} posts processed.", True)
    return success_count

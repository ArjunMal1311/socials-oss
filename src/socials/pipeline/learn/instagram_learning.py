"""The learning stage (`./socials utils <profile> learning`): for each strong post from the account's targets that
has not been learned yet, the model watches it and writes down why it worked. One learning row per post.

    select    posts not learned yet, written by a target, young enough, clearing the top-content bar, best first
    prepare   find each post's media (urls the model can fetch, files on disk, yt-dlp, thumbnails) and its prompt
    learn     one model call per post, in parallel; if a call with remote media fails, download it and try once more
    store     push the learning to the database; a post counts as done only when that push worked

Every post that reached this table already cleared the bar at refresh time (refresh/apify_ingest_utils.py);
the bar here only re-checks older rows.
"""
import json
import mimetypes
import os
import re
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional, Tuple

import requests

from socials.ai.client import AIRequestBuilder, encode_inline_media
from socials.db.base_storage import BaseStorage
from socials.utils.instagram_download import download_instagram_videos
from socials.utils.instagram_shortcode import DEFAULT_MAX_POST_AGE_DAYS, post_url_to_posted_at
from socials.utils.logger_util import _log as log
from socials.utils.paths import get_base_dir
from socials.utils.source_quality import clears


# A reel reaches the model as about 20 frames (about 620 tokens each at 512px) plus transcript and prompt.
LEARN_TOKENS_IN = 15_000

def _get_learning_worker_count() -> int:
    """How many posts to prepare and send at the same time: AI_WORKERS (default 4)."""
    try:
        return max(1, int(os.getenv("AI_WORKERS", "4") or "4"))
    except ValueError:
        log(f"Invalid AI_WORKERS={os.getenv('AI_WORKERS')!r}; using 4.", True, is_warning=True)
        return 4


def _decode_json_field(val):
    if isinstance(val, str):
        try:
            return json.loads(val)
        except (json.JSONDecodeError, TypeError):
            return []
    return val if isinstance(val, list) else []


def load_posts_from_db(posts_storage, verbose: bool = False, cutoff: Optional[datetime] = None) -> List[Dict[str, Any]]:
    """Candidate posts for learning from the posts table (not learned yet, optionally newer than a cutoff), as
    the dicts the stage works with.
    """
    if not posts_storage:
        return []
    if hasattr(posts_storage, "get_pending_posts"):
        rows = posts_storage.get_pending_posts(cutoff=cutoff, verbose=verbose)
    else:
        rows = posts_storage.get_posts(verbose)
    posts = []
    for row in rows:
        posts.append({
            "post_url": row.get("post_url"),
            "profile_name": row.get("author_handle") or "unknown",
            "caption": row.get("caption", ""),
            "num_of_followers": row.get("num_of_followers", -1),
            "num_of_likes": row.get("num_of_likes", -1),
            "num_of_comments": row.get("num_of_comments", -1),
            "num_of_reposts": row.get("num_of_reposts", -1),
            "num_of_views": row.get("num_of_views", -1),
            "views_multiple": row.get("views_multiple"),   # reach over the author's usual; dropped here before 2026-11-22, so learning rows never had it
            "music_name": row.get("music_name", ""),
            "image_urls": _decode_json_field(row.get("image_urls")),
            "video_urls": _decode_json_field(row.get("video_urls")),
            "local_path": row.get("local_path") or None,
            "cdn_link": row.get("cdn_link") or None,
        })
    return posts

def download_image(url: str, profile_name: str, post_id: str) -> Optional[str]:
    """Download an image url to the profile's images folder; returns the file path, or None on failure."""
    try:
        if not url:
            return None
        
        output_dir = os.path.join(get_base_dir(), "tmp", "platform", "instagram", profile_name, "images")
        os.makedirs(output_dir, exist_ok=True)
        
        ext = "jpg"
        if ".png" in url.lower(): ext = "png"
        elif ".webp" in url.lower(): ext = "webp"
        
        file_path = os.path.join(output_dir, f"{post_id}.{ext}")
        
        response = requests.get(url, stream=True, timeout=10)
        if response.status_code == 200:
            with open(file_path, 'wb') as f:
                for chunk in response.iter_content(1024):
                    f.write(chunk)
            return file_path
    except Exception as e:
        log(f"Failed to download image from {url}: {e}", True, is_error=True)
    return None

def _is_video_post(post: Dict[str, Any], post_url: str) -> bool:
    """True for reels, YouTube Shorts and posts that have video urls."""
    if "/reel/" in (post_url or "") or "youtube.com/shorts/" in (post_url or ""):
        return True
    video_urls = post.get("video_urls")
    if isinstance(video_urls, str):
        try:
            video_urls = json.loads(video_urls)
        except (json.JSONDecodeError, ValueError):
            return bool(video_urls.strip())
    return bool(video_urls)


def _calculate_score(post: Dict[str, Any]) -> float:
    """Engagement score of a post relative to its followers: the likes field (counted as saves) x0.35,
    comments x0.25 and reposts (shares) x0.12, each divided by followers. -1 means 'cannot tell' (no
    followers or no usable counts), not 'flopped'.
    """
    followers = post.get("num_of_followers", -1)
    saves = post.get("num_of_likes", -1)
    comments = post.get("num_of_comments", -1)
    shares = post.get("num_of_reposts", -1)

    try:
        followers = float(followers)
        saves = float(saves)
        comments = float(comments)
        shares = float(shares)
    except (TypeError, ValueError):
        return -1

    if followers <= 0:
        return -1

    score = 0.0
    has_valid_metric = False

    if saves != -1:
        saves_rate = saves / followers
        score += saves_rate * 0.35
        has_valid_metric = True

    if comments != -1:
        comments_rate = comments / followers
        score += comments_rate * 0.25
        has_valid_metric = True

    if shares != -1:
        shares_rate = shares / followers
        score += shares_rate * 0.12
        has_valid_metric = True

    if not has_valid_metric:
        return -1

    return score


VIDEO_BREAKDOWN_PROMPT = """

### TASK 3: SHOT-BY-SHOT BREAKDOWN OF THE VIDEO (video posts only)
Watch the video itself and listen to its audio. Scripts for another creator are built from this, so describe what is
actually on screen and actually said, second by second. Never guess a number you cannot see or hear. Use null for
anything you cannot tell.

In addition to the keys above, the JSON MUST contain a top-level key "video_breakdown":
"video_breakdown": {
  "duration_sec": 0,
  "format": "talking_head | screen_recording | b_roll_voiceover | mixed | other",
  "hook": {"first_3s_visual": "what the viewer sees in frames 0-3 s", "first_3s_spoken": "the exact words in the first 3 s", "on_screen_text": "text shown at the start, or null"},
  "timeline": [
    {"t": "0.0-2.5", "visual": "subject, framing (full face / split / full-screen content), camera or screen motion, cut type", "on_screen_text": "caption or overlay text, or null", "spoken": "verbatim words in this window"}
  ],
  "speech": {"transcript": "verbatim, as spoken", "language": "English / Hindi / Hinglish ...", "words_per_second": 0, "delivery": "energy, tone, pauses, where the voice stresses a word", "hook_style": "claim / question / story / demo"},
  "editing": {"cut_count": 0, "avg_shot_length_sec": 0, "captions": "style and position, or null", "music_or_sound": "what plays under the voice, or null"},
  "cta": {"t": "when", "line": "the exact words", "mechanic": "comment keyword / follow / link / none"}
}
One timeline entry per shot or per ~2 seconds, whichever is shorter, covering the whole video. A silent video has "spoken": null and speech.transcript null.
"""

def _normalize_url_list(value: Any) -> List[str]:
    if isinstance(value, str):
        try:
            value = json.loads(value)
        except (json.JSONDecodeError, TypeError):
            value = []
    return [v for v in value if v] if isinstance(value, list) else []


def _remote_media_urls(post: Dict[str, Any], cdn_link: Optional[str]) -> Optional[List[str]]:
    """Urls the AI client can fetch, best first: the first video, else up to 10 images, else the cdn link."""
    videos = _normalize_url_list(post.get('video_urls'))
    images = _normalize_url_list(post.get('image_urls'))
    if videos:
        return videos[:1]
    if images:
        return images[:10]
    if cdn_link:
        return [cdn_link]
    return None


def _existing_local_media(post: Dict[str, Any]):
    """Files already on disk for this post. Returns (media_path, local_media_paths); media_path is a list,
    a single path or None, matching how the scraper stored `local_path`."""
    raw = post.get('local_path')
    if isinstance(raw, list):
        found = [p for p in raw if p and os.path.exists(p)]
        return (found or None), found
    if raw and os.path.exists(raw):
        return raw, [raw]
    return None, []


def _download_with_ytdlp(post_url: str, profile_name: str, video_props: Optional[Dict[str, Any]]):
    """Last resort for media: download the post with yt-dlp. Returns (media_path, cdn_link_found)."""
    props = video_props or {}
    output_format = props.get('output_format', 'bestvideo[vcodec^=avc1][ext=mp4]+bestaudio[ext=m4a]/bestvideo[ext=mp4]+bestaudio[ext=m4a]/best[ext=mp4]')
    return download_instagram_videos(
        video_urls=post_url,
        profile_name=profile_name,
        output_format=output_format,
        restrict_filenames=props.get('restrict_filenames', True),
        status=None,
        verbose=False,
        extract_cdn_links=True,
        use_reels_dir=True
    )


def _split_video_and_inline(media_path):
    """From local media, pick the video file to upload (first one wins) or inline-encode the images (max 10).
    Returns (video_path, prompt_parts)."""
    is_list = isinstance(media_path, list)
    video_path, parts = None, []
    for p in (media_path if is_list else [media_path]):
        if is_list and not os.path.exists(p):   # a single path is trusted as returned by the downloader
            continue
        if "video" in (mimetypes.guess_type(p)[0] or ""):
            video_path = p
            break
        inline = encode_inline_media(p, False, None)
        if inline:
            parts.append(inline)
    return video_path, parts[:10]


def _download_thumbnail_images(post: Dict[str, Any], profile_name: str, media_path, local_media_paths: List[str]):
    """No video and no inline media: download the post's images (max 10) and inline-encode them.
    Returns (prompt_parts, media_path)."""
    image_urls = post.get('image_urls', [])
    if not image_urls and post.get('thumbnail_url'):
        image_urls = [post['thumbnail_url']]
    parts = []
    for i, img_url in enumerate(image_urls[:10]):
        p_id = post.get('id', str(int(time.time())))
        local_img_path = download_image(img_url, profile_name, f"{p_id}_{i}")
        if local_img_path:
            inline = encode_inline_media(local_img_path, False, None)
            if inline:
                parts.append(inline)
            local_media_paths.append(local_img_path)
            if not media_path:
                media_path = local_media_paths
    return parts, media_path


def _prepare_post(post: Dict[str, Any], profile_name: str, learning_prompt: str, video_props: Optional[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    """Get one post ready for the model: find its media, build its prompt. Media sources, in order of preference:
    urls the AI client fetches -> files already on disk -> a yt-dlp download -> downloaded thumbnails."""
    post_url = post.get('post_url') or post.get('url')
    if not post_url:
        return None

    cdn_link = post.get('cdn_link')
    media_urls = _remote_media_urls(post, cdn_link)
    media_path, local_media_paths = (None, []) if media_urls else _existing_local_media(post)

    if not media_path and not media_urls:
        media_path, extracted_cdn = _download_with_ytdlp(post_url, profile_name, video_props)
        if extracted_cdn and not cdn_link:
            cdn_link = extracted_cdn
        if media_path:
            local_media_paths = media_path if isinstance(media_path, list) else [media_path]

    video_path, prompt_parts = _split_video_and_inline(media_path) if media_path else (None, [])

    if not video_path and not prompt_parts and not media_urls:
        prompt_parts, media_path = _download_thumbnail_images(post, profile_name, media_path, local_media_paths)

    if isinstance(media_path, list):   # keep only files that exist; a single file becomes a plain path
        media_path = [p for p in media_path if p and os.path.exists(p)]
        media_path = (media_path[0] if len(media_path) == 1 else media_path) or None

    caption = post.get('caption', '')
    full_prompt = learning_prompt
    if _is_video_post(post, post_url):
        full_prompt += VIDEO_BREAKDOWN_PROMPT
    if caption:
        full_prompt += f"\n\nContext/Caption from post:\n{caption}"

    return {
        "post": post,
        "post_url": post_url,
        "prompt": full_prompt,
        "parts": prompt_parts or None,
        "video_path": video_path,
        "media_path": media_path,
        "media_urls": media_urls,
        "cdn_link": cdn_link,
        "caption": caption,
        "media_available": bool(video_path or prompt_parts or media_urls),
    }


def _redownload_media(ctx: Dict[str, Any], profile_name: str, video_props: Optional[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    """Instagram media urls expire. Download the post locally with yt-dlp and rebuild its context so the model
    call can send the file; None if that fails.
    """
    props = video_props or {}
    try:
        downloaded_path, extracted_cdn = download_instagram_videos(
            video_urls=ctx["post_url"],
            profile_name=profile_name,
            output_format=props.get('output_format', 'bestvideo[vcodec^=avc1][ext=mp4]+bestaudio[ext=m4a]/bestvideo[ext=mp4]+bestaudio[ext=m4a]/best[ext=mp4]'),
            restrict_filenames=props.get('restrict_filenames', True),
            status=None,
            verbose=False,
            extract_cdn_links=True,
            use_reels_dir=True,
        )
    except Exception as e:
        log(f"Re-download raised for {ctx['post_url']}: {e}", verbose=False, is_error=True)
        return None

    paths = downloaded_path if isinstance(downloaded_path, list) else ([downloaded_path] if downloaded_path else [])
    paths = [p for p in paths if p and os.path.exists(p)]
    if not paths:
        return None

    retry = dict(ctx)
    retry["media_urls"] = None
    retry["video_path"] = None
    retry["parts"] = None
    retry["media_path"] = paths[0] if len(paths) == 1 else paths
    if extracted_cdn:
        retry["cdn_link"] = extracted_cdn

    parts = []
    for path in paths:
        if "video" in (mimetypes.guess_type(path)[0] or ""):
            retry["video_path"] = path
            break
        inline = encode_inline_media(path, False, None)
        if inline:
            parts.append(inline)
    retry["parts"] = parts[:10] or None
    retry["media_available"] = bool(retry["video_path"] or retry["parts"])
    return retry if retry["media_available"] else None


def _build_learning_item(ctx: Dict[str, Any], explanation: str) -> Dict[str, Any]:
    """Turn a prepared post and the model's explanation into the learning row to store (short and long
    explanation, tool data, score, media info, raw post data).
    """
    post = ctx["post"]
    post_url = ctx["post_url"]

    short_explanation = ""
    long_explanation = ""
    data: Dict[str, Any] = {}
    try:
        clean_json = explanation.strip()
        if clean_json.startswith("```"):
            clean_json = re.sub(r"```(?:json)?\n?|\n?```", "", clean_json).strip()

        data = json.loads(clean_json)
        short_explanation = data.get("short_explanation", "")
        long_explanation = data.get("long_explanation", "")
    except (json.JSONDecodeError, ValueError):
        long_explanation = explanation

    final_cdn = ctx["cdn_link"]
    if not final_cdn:
        v_urls = post.get("video_urls", [])
        if v_urls and isinstance(v_urls, list):
            final_cdn = v_urls[0]
        elif not v_urls:
            i_urls = post.get("image_urls", [])
            if i_urls and isinstance(i_urls, list) and len(i_urls) > 0:
                final_cdn = i_urls[0]

    if isinstance(final_cdn, list) and len(final_cdn) > 0:
        final_cdn = final_cdn[0]

    return {
        "profile_name": post.get('profile_name', 'unknown'),
        "post_url": post_url,
        "post_type": "reel" if _is_video_post(post, post_url) else "post",
        "reel_carousel": None,
        "caption": ctx["caption"],
        "followers": post.get("num_of_followers", -1),
        "score": _calculate_score(post),
        "views_multiple": post.get("views_multiple"),
        "short_explanation": short_explanation,
        "long_explanation": long_explanation,
        "music_name": post.get("music_name", ""),
        "media_path": ctx["media_path"],
        "cdn_link": str(final_cdn) if final_cdn else None,
        "media_available": ctx.get("media_available", False),
        "tool_data": data.get("tool_analysis"),
        "video_breakdown": data.get("video_breakdown") if isinstance(data.get("video_breakdown"), dict) else None,
        "raw_data": post
    }


def _post_url(post: Dict[str, Any]) -> Optional[str]:
    return post.get("post_url") or post.get("url")


def select_posts(posts: List[Dict[str, Any]], done_urls: set, targets: set, max_post_age_days: Optional[int],
                 bar: Any, limit: Optional[int], verbose: bool = False) -> List[Dict[str, Any]]:
    """The posts to learn now: not done, by a target, young enough, clearing the bar, strongest first, up to limit."""
    remaining = [p for p in posts if _post_url(p) and _post_url(p) not in done_urls
                 and (p.get("profile_name") or "unknown") in targets]
    if max_post_age_days is not None:
        cutoff = datetime.now(timezone.utc).replace(tzinfo=None) - timedelta(days=max_post_age_days)
        remaining = [p for p in remaining
                     if (post_url_to_posted_at(_post_url(p)) or cutoff) >= cutoff]   # undecodable date: kept
    if bar is not None:
        strong = [p for p in remaining if clears(bar, p.get("num_of_likes"), p.get("views_multiple"), p.get("num_of_views"))]
        if len(strong) < len(remaining):
            log(f"{len(remaining) - len(strong)} of {len(remaining)} pending posts are not top content "
                f"(need {bar.describe()}); not learned from.", verbose)
        remaining = strong
    remaining.sort(key=lambda p: (p.get("views_multiple") or 0, p.get("num_of_likes") or 0), reverse=True)
    return remaining[:limit] if limit is not None else remaining


def _explain(ctx: Dict[str, Any], model_name: str) -> Optional[str]:
    text, _ = (AIRequestBuilder()
               .with_prompt(ctx["prompt"])
               .with_media(ctx["video_path"])
               .with_media_urls(ctx.get("media_urls"))
               .with_parts(ctx["parts"])
               .using_model(model_name)
               .for_stage("learn")
               .expect_json()
               .build())
    return text or None


def learn_one(ctx: Dict[str, Any], profile_name: str, model_name: str,
              video_props: Optional[Dict[str, Any]]) -> Tuple[Dict[str, Any], Optional[str]]:
    """One model call for one prepared post. Instagram media urls expire, so a failed call that used remote
    media is retried once with the post downloaded locally. Returns (the context used, the answer or None)."""
    try:
        text = _explain(ctx, model_name)
        if text is None and ctx.get("media_urls"):
            local = _redownload_media(ctx, profile_name, video_props)
            if local:
                ctx, text = local, _explain(local, model_name)
        return ctx, text
    except Exception as e:
        log(f"Error learning from {ctx['post_url']}: {e}", True, is_error=True)
        return ctx, None


def store_learning(storage: BaseStorage, ctx: Dict[str, Any], explanation: str, batch_id: str, verbose: bool) -> bool:
    """Push one learning to the database. The post counts as done only when this returns True."""
    try:
        return bool(storage.push_content([_build_learning_item(ctx, explanation)], batch_id, verbose))
    except Exception as e:
        log(f"DB push failed for {ctx['post_url']}: {e}; it stays pending for the next run.", True, is_error=True)
        return False


def process_instagram_learning(profile_name: str, target_profiles: List[str], learning_prompt: str, model_name: str,
                               storage: BaseStorage, video_props: Dict[str, Any] = None, verbose: bool = False,
                               posts_storage=None, limit: int = None,
                               max_post_age_days: Optional[int] = DEFAULT_MAX_POST_AGE_DAYS, bar=None) -> Tuple[int, int]:
    """Learn from the account's strong target posts not learned yet. Returns (posts attempted, learnings stored)."""
    cutoff = datetime.now(timezone.utc).replace(tzinfo=None) - timedelta(days=max_post_age_days) if max_post_age_days is not None else None
    posts = load_posts_from_db(posts_storage, verbose, cutoff=cutoff)
    done = set(storage.get_all_processed_urls(verbose))
    selected = select_posts(posts, done, set(target_profiles), max_post_age_days, bar, limit, verbose)
    log(f"{profile_name}: {len(selected)} posts to learn from ({len(posts)} pending in the posts table); "
        f"one model call each, about {LEARN_TOKENS_IN // 1000}k tokens in and 1-2k out per reel "
        f"(about {len(selected) * LEARN_TOKENS_IN / 1_000_000:.2f}M in for this run).", True)
    if not selected:
        return 0, 0

    workers = _get_learning_worker_count()

    def prepare(post):
        try:
            return _prepare_post(post, profile_name, learning_prompt, video_props)
        except Exception as e:
            log(f"Error preparing {_post_url(post)}: {e}", True, is_error=True)
            return None

    with ThreadPoolExecutor(max_workers=workers) as pool:
        prepared = [c for c in pool.map(prepare, selected) if c]
        answers = list(pool.map(lambda c: learn_one(c, profile_name, model_name, video_props), prepared))

    batch_id = str(int(time.time()))
    stored = 0
    for ctx, text in answers:
        if text is None:
            log(f"No learning for {ctx['post_url']}; it stays pending.", True, is_warning=True)
        elif store_learning(storage, ctx, text, batch_id, verbose):
            stored += 1
    log(f"Completed processing {stored} new learning records.", True)
    return len(selected), stored

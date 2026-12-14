"""Downloads Instagram media with yt-dlp (no browser): videos for learning and analysis, image posts as a
fallback, and the direct CDN link of a post. Uses the profile's own Chromium cookie jar when it exists.
"""
import os
from typing import Any, Dict, List, Optional
import shutil
import sys
import json
import requests
import subprocess

from rich.status import Status

from socials.utils.logger_util import _log as log
from socials.utils.paths import get_instagram_reels_dir, get_instagram_videos_dir


def _yt_dlp_bin() -> str:
    """The yt-dlp next to the running Python (the venv's), else the one on PATH."""
    candidate = os.path.join(os.path.dirname(sys.executable), "yt-dlp")
    if os.path.exists(candidate):
        return candidate
    return shutil.which("yt-dlp") or "yt-dlp"


YT_DLP = _yt_dlp_bin()

def extract_instagram_cdn_link(url: str, profile_name: str = None, verbose: bool = False) -> str | None:
    """Ask yt-dlp for a post's direct media url (the best mp4 format), or None. CDN links are signed and
    expire, so treat them as short-lived.
    """
    try:
        cookies_arg = ["--cookies-from-browser", "chromium"]
        if profile_name:
            try:
                from socials.utils.paths import get_browser_data_dir
                profile_with_scout = profile_name + ("_scout" if not profile_name.endswith("_scout") else "")
                profile_dir = os.path.join(get_browser_data_dir(profile_name), profile_with_scout)
                if os.path.exists(os.path.join(profile_dir, "Cookies")):
                    cookies_arg = ["--cookies-from-browser", f"chromium:{profile_dir}"]
            except Exception:
                pass

        info_command = [YT_DLP, '--dump-json', url] + cookies_arg
        info_result = subprocess.run(info_command, capture_output=True, text=True)
        if info_result.returncode != 0:
            info_command = [YT_DLP, '--dump-json', url]
            info_result = subprocess.run(info_command, capture_output=True, text=True)

        if info_result.returncode != 0 or not info_result.stdout.strip():
            return None

        video_info = json.loads(info_result.stdout)
        best_fmt_with_audio = None
        best_fmt_no_audio = None
        max_height_with_audio = 0
        max_height_no_audio = 0

        for fmt in video_info.get('formats', []):
            if fmt.get('ext') != 'mp4' or not fmt.get('url') or fmt.get('protocol', '') == 'm3u8_native':
                continue

            acodec = fmt.get('acodec', 'none')
            has_audio = acodec and acodec != 'none'
            height = fmt.get('height') or 0

            if has_audio:
                if height >= max_height_with_audio:
                    max_height_with_audio = height
                    best_fmt_with_audio = fmt
            else:
                if height >= max_height_no_audio:
                    max_height_no_audio = height
                    best_fmt_no_audio = fmt

        best_fmt = best_fmt_with_audio if best_fmt_with_audio else best_fmt_no_audio
        if best_fmt:
            return best_fmt['url']

        if 'url' in video_info:
            return video_info['url']
    except json.JSONDecodeError as e:
        log(f"Failed to parse yt-dlp metadata for {url}: {e}", verbose, is_warning=True, log_caller_file="video_utils.py")
    except Exception as e:
        log(f"An unexpected error occurred fetching metadata for {url}: {e}", verbose, is_error=True, log_caller_file="video_utils.py")

    return None

def get_instagram_id(url: str) -> str:
    return url.split('?')[0].strip('/').split('/')[-1]

def download_instagram_item(url: str, profile_name: str, download_dir: str, status: Status = None, verbose: bool = False, download: bool = True):
    """Download one post with yt-dlp (reusing a file already on disk). When yt-dlp finds no video it returns
    the image fallback's result. Returns (local path or None, metadata).
    """
    os.makedirs(download_dir, exist_ok=True)

    item_id = get_instagram_id(url)
    if download:
        for ext in ['mp4', 'jpg', 'png', 'webp']:
            potential_path = os.path.join(download_dir, f"{item_id}.{ext}")
            if os.path.exists(potential_path):
                log(f"File already exists, skipping download: {potential_path}", verbose, log_caller_file="video_utils.py")
                return potential_path, {"id": item_id, "ext": ext}

    cookies_arg = ["--cookies-from-browser", "chromium"]
    try:
        from socials.utils.paths import get_browser_data_dir
        profile_with_scout = profile_name + ("_scout" if not profile_name.endswith("_scout") else "")
        profile_dir = os.path.join(get_browser_data_dir(profile_name), profile_with_scout)
        if os.path.exists(os.path.join(profile_dir, "Cookies")):
            cookies_arg = ["--cookies-from-browser", f"chromium:{profile_dir}"]
            log(f"Using cookies path for yt-dlp: {profile_dir}", verbose, log_caller_file="video_utils.py")
    except Exception as e:
        log(f"Could not construct custom cookies location: {e}", verbose, is_warning=True, log_caller_file="video_utils.py")
    
    try:
        if status:
            status.update(f"[white]Extracting metadata for {url}...[/white]")

        info_cmd = [YT_DLP, "--dump-json", "--no-warnings", url] + cookies_arg
        if verbose:
            log(f"Running: {' '.join(info_cmd)}", verbose, log_caller_file="video_utils.py")
        info_result = subprocess.run(info_cmd, capture_output=True, text=True)

        if info_result.returncode != 0:
            log("yt-dlp failed with cookies, trying without...", verbose, log_caller_file="video_utils.py")
            info_cmd_no_cookies = [YT_DLP, "--dump-json", "--no-warnings", url]
            info_result = subprocess.run(info_cmd_no_cookies, capture_output=True, text=True)

        if not info_result.stdout.strip():
            log(f"yt-dlp returned empty metadata for {url}, falling back to image extraction", verbose, log_caller_file="video_utils.py")
            return download_instagram_image_fallback(url, download_dir, verbose, download=download)

        try:
            metadata = json.loads(info_result.stdout)
        except json.JSONDecodeError:
            log(f"Failed to parse yt-dlp metadata for {url}, falling back to image extraction", verbose, log_caller_file="video_utils.py")
            return download_instagram_image_fallback(url, download_dir, verbose, download=download)

        if not download:
            return None, metadata

        if status:
            status.update(f"[white]Downloading media from {url}...[/white]")

        output_template = os.path.join(download_dir, "%(id)s.%(ext)s")
        download_cmd = [
            YT_DLP,
            "--no-warnings",
            "--output", output_template,
            "--print", "after_move:filepath",
            url
        ] + cookies_arg
        if verbose:
            log(f"Running: {' '.join(download_cmd)}", verbose, log_caller_file="video_utils.py")
        download_result = subprocess.run(download_cmd, capture_output=True, text=True)

        if download_result.returncode != 0:
            download_cmd_no_cookies = [
                YT_DLP,
                "--no-warnings",
                "--output", output_template,
                "--print", "after_move:filepath",
                url
            ]
            download_result = subprocess.run(download_cmd_no_cookies, capture_output=True, text=True)

        local_path = download_result.stdout.strip() if download_result.returncode == 0 else None
        if local_path and os.path.exists(local_path):
            log(f"Downloaded: {local_path}", verbose, log_caller_file="video_utils.py")
        else:
            log(f"yt-dlp download failed for {url}, falling back to image extraction", verbose, log_caller_file="video_utils.py")
            return download_instagram_image_fallback(url, download_dir, verbose, download=download)

        return local_path, metadata

    except Exception as e:
        log(f"Error in download_instagram_item: {e}", verbose, is_error=True, log_caller_file="video_utils.py")
        return download_instagram_image_fallback(url, download_dir, verbose, download=download)

def download_instagram_image_fallback(url: str, download_dir: str, verbose: bool = False, download: bool = True):
    """Leftover from the removed browser scraping: image_urls and the caption are never filled in, so this
    always returns (None, metadata with empty fields). Callers use it as the 'no video found' result and
    keep its (path, metadata) shape.
    """
    os.makedirs(download_dir, exist_ok=True)

    caption_text = ""

    image_urls = []

    parts = url.strip('/').split('/')
    item_id = parts[-1] if 'p' in parts or 'reels' in parts else "image"

    local_path = None
    if download and image_urls:
        try:
            resp = requests.get(image_urls[0], timeout=30)
            resp.raise_for_status()
            local_path = os.path.join(download_dir, f"{item_id}.jpg")
            with open(local_path, "wb") as f:
                f.write(resp.content)
            log(f"Downloaded fallback image: {local_path}", verbose, log_caller_file="video_utils.py")
        except Exception as e:
            log(f"Failed to download fallback image for {url}: {e}", verbose, is_warning=True, log_caller_file="video_utils.py")
            local_path = None

    metadata = {
        "id": item_id,
        "title": item_id,
        "description": caption_text,
        "url": image_urls[0] if image_urls else "",
        "ext": "jpg",
        "formats": [],
        "image_urls": image_urls
    }
    return local_path, metadata


_VIDEO_EXTS = ('mp4', 'mkv', 'webm')
DEFAULT_VIDEO_FORMAT = 'bestvideo[vcodec^=avc1][ext=mp4]+bestaudio[ext=m4a]/bestvideo[ext=mp4]+bestaudio[ext=m4a]/best[ext=mp4]'


def _yt_dlp_available(verbose: bool) -> bool:
    try:
        subprocess.run([YT_DLP, '--version'], capture_output=True, check=True)
        return True
    except FileNotFoundError:
        log("Error: yt-dlp is not installed.", verbose, is_error=True, log_caller_file="video_utils.py")
    except subprocess.CalledProcessError as e:
        log(f"Error checking yt-dlp version: {e}", verbose, is_error=True, log_caller_file="video_utils.py")
    return False


def _existing_download(output_dir: str, item_id: str) -> Optional[str]:
    """A file for this post that an earlier run already downloaded, or None."""
    for ext in _VIDEO_EXTS:
        path = os.path.join(output_dir, f"{item_id}.{ext}")
        if os.path.exists(path):
            return path
    return None


def _cookie_args(profile_name: str, verbose: bool) -> List[str]:
    """yt-dlp cookie arguments: the profile's own Chromium cookie jar if it has one, else the default Chromium."""
    args = ["--cookies-from-browser", "chromium"]
    try:
        from socials.utils.paths import get_browser_data_dir
        profile_with_scout = profile_name + ("_scout" if not profile_name.endswith("_scout") else "")
        profile_dir = os.path.join(get_browser_data_dir(profile_name), profile_with_scout)
        if os.path.exists(os.path.join(profile_dir, "Cookies")):
            args = ["--cookies-from-browser", f"chromium:{profile_dir}"]
            log(f"Using cookies path for yt-dlp: {profile_dir}", verbose, log_caller_file="video_utils.py")
    except Exception as e:
        log(f"Could not construct custom cookies location: {e}", verbose, is_warning=True, log_caller_file="video_utils.py")
    return args


def _run_yt_dlp(url: str, output_dir: str, output_format: str, restrict_filenames: bool, profile_name: str,
                verbose: bool):
    """Run yt-dlp (with cookies; retried without them if that fails). Returns (printed file path or "", the CompletedProcess)."""
    command = [YT_DLP, '--format', output_format, '--output', os.path.join(output_dir, '%(id)s.%(ext)s'),
               '--print', 'after_move:filepath'] + _cookie_args(profile_name, verbose)
    if restrict_filenames:
        command.append('--restrict-filenames')
    command.append(url)

    result = subprocess.run(command, capture_output=True, text=True)
    if result.returncode != 0:
        no_cookies = [c for c in command if not c.startswith('--cookies-from-browser') and not c.startswith('chromium')]
        result = subprocess.run(no_cookies, capture_output=True, text=True)
    return (result.stdout.strip() if result.returncode == 0 else ""), result


def _download_one(url: str, output_dir: str, output_format: str, restrict_filenames: bool, profile_name: str,
                  extract_cdn_links: bool, status, verbose: bool) -> Dict[str, Any]:
    """Download one post. Returns {'file_path': path or None, 'cdn_link': link or None}; never raises."""
    item_id = get_instagram_id(url)

    existing = _existing_download(output_dir, item_id)
    if existing:
        log(f"Video already exists, skipping: {existing}", verbose, log_caller_file="video_utils.py")
        return {'file_path': existing,
                'cdn_link': extract_instagram_cdn_link(url, profile_name, verbose) if extract_cdn_links else None}

    cdn_link = extract_instagram_cdn_link(url, profile_name, verbose) if extract_cdn_links else None
    try:
        path, result = _run_yt_dlp(url, output_dir, output_format, restrict_filenames, profile_name, verbose)

        if not path or not os.path.exists(path):
            # yt-dlp did not print a usable path: fall back to any file in the folder that starts with the post id
            candidates = [f for f in os.listdir(output_dir) if f.startswith(item_id)]
            if candidates:
                candidates.sort(key=lambda x: (x.endswith('.mp4'), len(x)), reverse=True)
                path = os.path.join(output_dir, candidates[0])

        if path and os.path.exists(path):
            log(f"Successfully downloaded video to: {path}", verbose, log_caller_file="video_utils.py")
            if status:
                status.update(f"[green]Successfully downloaded {os.path.basename(path)}[/green]")
            return {'file_path': path, 'cdn_link': cdn_link}

        stderr_diag = f" (Error: {result.stderr.strip()})" if result.stderr else ""
        log(f"Could not determine or find downloaded file path for {url}.{stderr_diag}", verbose, is_error=True,
            log_caller_file="video_utils.py")
    except Exception as e:
        log(f"An unexpected error occurred downloading {url}: {e}", verbose, is_error=True, log_caller_file="video_utils.py")
    return {'file_path': None, 'cdn_link': cdn_link}


def download_instagram_videos(video_urls: str | list, profile_name: str, output_format: str = DEFAULT_VIDEO_FORMAT,
                              restrict_filenames: bool = True, status: Status = None, verbose: bool = False,
                              extract_cdn_links: bool = False, use_reels_dir: bool = False):
    """Download one post (str) or several (list) with yt-dlp.

    One url: returns the file path, or (path, cdn_link) when extract_cdn_links. A list: returns a list of
    {'file_path', 'cdn_link'} dicts. Failures give None entries, never an exception.
    """
    is_single_url = isinstance(video_urls, str)
    urls = [video_urls] if is_single_url else video_urls

    output_dir = get_instagram_reels_dir(profile_name) if use_reels_dir else get_instagram_videos_dir(profile_name)
    os.makedirs(output_dir, exist_ok=True)

    if not _yt_dlp_available(verbose):
        return (None, None) if (is_single_url and extract_cdn_links) else (None if is_single_url else [])

    results = []
    for i, url in enumerate(urls):
        if status:
            status.update(f"[white]Downloading video {i+1}/{len(urls)} from {url} using yt-dlp...[/white]")
        results.append(_download_one(url, output_dir, output_format, restrict_filenames, profile_name,
                                     extract_cdn_links, status, verbose))

    if is_single_url:
        return (results[0]['file_path'], results[0]['cdn_link']) if extract_cdn_links else results[0]['file_path']
    return results

"""Every project path comes from here: the project root, the tmp/ folder, and per-profile or per-platform
folders under it. Use these instead of building paths by hand.
"""
import os
import shutil

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
BASE_TMP_DIR = os.path.join(PROJECT_ROOT, "tmp")


def get_project_root() -> str:
    return PROJECT_ROOT

def get_base_dir() -> str:
    return BASE_TMP_DIR

def ensure_dir_exists(path: str) -> str:
    os.makedirs(path, exist_ok=True)
    return path


def get_browser_data_dir(profile_name: str, platform: str = None) -> str:
    """The Chromium profile folder for a profile name (always ending in _scout, optionally per platform)."""
    if not profile_name.endswith("_scout"):
        profile_name += "_scout"
    if platform:
        platform_dir = os.path.join(BASE_TMP_DIR, "browser-data", f"{profile_name}_{platform}")
        base_dir = os.path.join(BASE_TMP_DIR, "browser-data", profile_name)
        if not os.path.exists(platform_dir) and os.path.exists(base_dir):
            try:
                shutil.copytree(base_dir, platform_dir)
            except Exception:
                return base_dir
        return platform_dir
    return os.path.join(BASE_TMP_DIR, "browser-data", profile_name)

def get_logs_dir() -> str:
    return os.path.join(BASE_TMP_DIR, "logs")

def get_downloads_dir() -> str:
    return os.path.join(BASE_TMP_DIR, "downloads")

def get_cache_dir() -> str:
    return os.path.join(BASE_TMP_DIR, "cache")


def get_platform_profile_dir(platform: str, profile: str) -> str:
    return os.path.join(BASE_TMP_DIR, "platform", platform, profile)


def get_instagram_reels_dir(profile: str) -> str:
    return os.path.join(get_platform_profile_dir("instagram", profile), "reels")

def get_instagram_videos_dir(profile: str) -> str:
    return os.path.join(get_platform_profile_dir("instagram", profile), "videos")


def initialize_directories() -> None:
    for directory in [get_base_dir(), get_cache_dir(), get_downloads_dir(), get_logs_dir()]:
        ensure_dir_exists(directory)

"""The profile's style reference: successful scripts of another account that new scripts are shaped by, instead of
the creator's own past videos. It is on while `reports/reels/<profile>/reference-scripts-*.md`
exists; rename or delete the file to go back to the creator's own videos.

The file has one `## rank. CODE · date · plays ...` section per reel with `[m:ss] sentence` lines and an
`https://www.instagram.com/reel/<code>/` link.
"""
import glob
import os
import re
from typing import List

from socials.utils.paths import get_project_root

REFERENCE_SCRIPTS_GLOB = "reference-scripts-*.md"
REEL_CODE = re.compile(r"instagram\.com/(?:reel|reels|p)/([A-Za-z0-9_-]+)")
MAX_REELS = 6
CHARS_PER_REEL = 1800


def reference_paths(profile: str) -> List[str]:
    return sorted(glob.glob(os.path.join(get_project_root(), "reports", "reels", profile, REFERENCE_SCRIPTS_GLOB)))


def reference_codes(profile: str) -> frozenset:
    """Reel codes listed in the profile's reference file(s); empty when the profile has none."""
    codes = set()
    for path in reference_paths(profile):
        with open(path, encoding="utf-8") as f:
            codes.update(REEL_CODE.findall(f.read()))
    return frozenset(codes)


def reference_block(profile: str) -> str:
    """The reference scripts as a prompt section, or "" when the profile has no reference file. Only the top
    MAX_REELS reels, each cut to CHARS_PER_REEL, so the prompt stays small."""
    sections: List[str] = []
    for path in reference_paths(profile):
        with open(path, encoding="utf-8") as f:
            text = f.read()
        for part in re.split(r"\n(?=## )", text)[1:]:
            sections.append(part.strip()[:CHARS_PER_REEL])
    if not sections:
        return ""
    return "\n\n".join(sections[:MAX_REELS])

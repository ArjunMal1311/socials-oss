"""Prompt parts (text and binary blobs: images, video, audio) and the helpers that load them."""
import base64
import mimetypes
from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Union

import requests

MAX_DOWNLOAD_BYTES = 80 * 1024 * 1024


@dataclass
class Text:
    text: str


@dataclass
class Blob:
    mime_type: str
    data: bytes

    @property
    def kind(self) -> str:
        """image, video, audio, ..."""
        return self.mime_type.split("/", 1)[0]

    def b64(self) -> str:
        return base64.b64encode(self.data).decode("ascii")


Part = Union[Text, Blob]


def mime_type_of(path: str) -> str:
    return mimetypes.guess_type(path)[0] or "application/octet-stream"


def read_file(path: str) -> Blob:
    with open(path, "rb") as f:
        return Blob(mime_type_of(path), f.read())


def download(url: str, timeout: float = 60) -> Blob:
    """Fetch a remote image or video. Raises requests.RequestException or ValueError on failure."""
    resp = requests.get(url, timeout=timeout, stream=True)
    resp.raise_for_status()
    chunks, size = [], 0
    for chunk in resp.iter_content(1024 * 256):
        size += len(chunk)
        if size > MAX_DOWNLOAD_BYTES:
            raise ValueError(f"media at {url[:80]} is larger than {MAX_DOWNLOAD_BYTES // (1024 * 1024)} MB")
        chunks.append(chunk)
    mime = (resp.headers.get("Content-Type") or "").split(";")[0].strip()
    if not mime or mime == "application/octet-stream" or "/" not in mime:
        mime = mimetypes.guess_type(url.split("?")[0])[0] or "application/octet-stream"
    return Blob(mime, b"".join(chunks))


def encode_inline_media(media_path: str, verbose: bool = False, status=None) -> Optional[Dict[str, Any]]:
    """An image or audio file as an inline part dict ({"mime_type", "data" (base64)}), or None for anything
    else (video goes through AIRequestBuilder.with_media instead)."""
    try:
        mime = mime_type_of(media_path)
        if not (mime.startswith("image/") or mime.startswith("audio/")):
            return None
        with open(media_path, "rb") as f:
            return {"mime_type": mime, "data": base64.b64encode(f.read()).decode("ascii")}
    except OSError:
        return None


def parts_from_inline(items: Optional[List[Union[str, dict]]]) -> List[Part]:
    """Builder parts (strings and {"mime_type", "data"} dicts) as Text / Blob."""
    out: List[Part] = []
    for item in items or []:
        if isinstance(item, str):
            out.append(Text(item))
        elif isinstance(item, dict) and item.get("data"):
            out.append(Blob(item.get("mime_type") or "application/octet-stream", base64.b64decode(item["data"])))
        elif isinstance(item, dict) and item.get("text"):
            out.append(Text(item["text"]))
    return out

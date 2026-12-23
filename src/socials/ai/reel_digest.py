"""A video as parts any image model can read: timestamped frames plus a timed transcript.

    parts = digest_video(blob)   # [Text(intro), Text("[t=0.0s]"), Blob(jpeg), ..., Text(transcript)]

Frames: one every max(2 s, duration / MAX_FRAMES), scaled to 512 px wide (env REEL_FRAME_WIDTH) (env REEL_MAX_FRAMES, default 20).
Transcript: faster-whisper (optional; `pip install faster-whisper`, model from WHISPER_MODEL, default "base").
Without it the parts say there is no transcript.
"""
import importlib.util
import json
import os
import subprocess
import tempfile
from typing import List, Optional

from socials.ai.config import int_env
from socials.ai.media import Blob, Part, Text

FRAME_WIDTH = int_env("REEL_FRAME_WIDTH", 512)
MIN_INTERVAL_SECONDS = 2.0

_whisper_model = None


class DigestError(Exception):
    pass


def duration_seconds(path: str) -> float:
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "json", path],
                         capture_output=True, text=True)
    try:
        return float(json.loads(out.stdout)["format"]["duration"])
    except (KeyError, ValueError, json.JSONDecodeError):
        raise DigestError(f"ffprobe could not read the video ({out.stderr.strip()[:200]})")


def extract_frames(path: str, workdir: str, max_frames: int) -> List[tuple]:
    """[(t_seconds, jpeg bytes), ...] sampled evenly from the start."""
    duration = duration_seconds(path)
    interval = max(MIN_INTERVAL_SECONDS, duration / max(max_frames, 1))
    pattern = os.path.join(workdir, "f_%03d.jpg")
    run = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-vf", f"fps=1/{interval},scale={FRAME_WIDTH}:-2",
                          "-frames:v", str(max_frames), "-q:v", "4", pattern], capture_output=True, text=True)
    if run.returncode != 0:
        raise DigestError(f"ffmpeg failed: {run.stderr.strip()[:200]}")
    frames = []
    for i, name in enumerate(sorted(f for f in os.listdir(workdir) if f.startswith("f_"))):
        with open(os.path.join(workdir, name), "rb") as f:
            frames.append((round(i * interval, 1), f.read()))
    if not frames:
        raise DigestError("ffmpeg produced no frames")
    return frames


def has_whisper() -> bool:
    return importlib.util.find_spec("faster_whisper") is not None


def speech(path: str) -> Optional[dict]:
    """{"language": "en", "lines": [[start, end, "words"], ...]}; no lines for a silent video, None when faster-whisper
    is missing or fails."""
    global _whisper_model
    try:
        import numpy as np
        from faster_whisper import WhisperModel
    except ImportError:
        return None
    pcm = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-vn", "-ac", "1", "-ar", "16000", "-f", "s16le", "-"],
                         capture_output=True).stdout
    if not pcm:
        return {"language": None, "lines": []}   # no audio track
    try:
        if _whisper_model is None:
            _whisper_model = WhisperModel(os.getenv("WHISPER_MODEL", "base"), device="cpu", compute_type="int8")
        audio = np.frombuffer(pcm, np.int16).astype(np.float32) / 32768
        segments, info = _whisper_model.transcribe(audio, vad_filter=True)
        lines = [[round(s.start, 1), round(s.end, 1), s.text.strip()] for s in segments if s.text.strip()]
        return {"language": info.language, "lines": lines}
    except Exception:
        return None


def transcribe(path: str) -> Optional[str]:
    """'[0.0-2.4] words' lines, '' for a silent video, None when faster-whisper is missing or fails."""
    said = speech(path)
    return None if said is None else "\n".join(f"[{a:.1f}-{b:.1f}] {text}" for a, b, text in said["lines"])


def digest_video(video: Blob, with_frames: bool = True) -> List[Part]:
    """Frames and transcript for one video. Raises DigestError when the video cannot be read."""
    max_frames = int_env("REEL_MAX_FRAMES", 20)
    with tempfile.TemporaryDirectory(prefix="reel_digest_") as workdir:
        ext = video.mime_type.split("/")[-1] if "/" in video.mime_type else "mp4"
        path = os.path.join(workdir, f"video.{ext}")
        with open(path, "wb") as f:
            f.write(video.data)
        frames = extract_frames(path, workdir, max_frames) if with_frames else []
        transcript = transcribe(path)

    parts: List[Part] = []
    if frames:
        parts.append(Text(f"THE VIDEO, as {len(frames)} frames in order (each labelled with its time), "
                          f"followed by its timed transcript. Treat them as watching the video."))
        for t, jpeg in frames:
            parts.append(Text(f"[t={t}s]"))
            parts.append(Blob("image/jpeg", jpeg))
    else:
        parts.append(Text("THE VIDEO cannot be shown to this model; its timed transcript follows."))
    if transcript is None:
        parts.append(Text("TRANSCRIPT: not available (speech-to-text is not installed)."))
    elif not transcript:
        parts.append(Text("TRANSCRIPT: none, no speech was detected."))
    else:
        parts.append(Text(f"TRANSCRIPT (seconds):\n{transcript}"))
    return parts

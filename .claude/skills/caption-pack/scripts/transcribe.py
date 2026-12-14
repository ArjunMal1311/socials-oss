"""Word timestamps for a talking-head clip.

    python -I transcribe.py <clip> <workdir> [--model base.en]

Writes <workdir>/assets/words.json: [{"w": "Starting", "s": 1.36, "e": 1.64}, ...]
"""
import json
import subprocess
import sys
from pathlib import Path

import numpy as np
from faster_whisper import WhisperModel


def main():
    clip, wd = sys.argv[1], Path(sys.argv[2])
    model = sys.argv[sys.argv.index("--model") + 1] if "--model" in sys.argv else "base.en"
    (wd / "assets").mkdir(parents=True, exist_ok=True)
    pcm = subprocess.run(["ffmpeg", "-v", "error", "-i", clip, "-vn", "-ac", "1", "-ar", "16000", "-f", "s16le", "-"],
                         capture_output=True, check=True).stdout
    audio = np.frombuffer(pcm, np.int16).astype(np.float32) / 32768.0
    m = WhisperModel(model, device="cpu", compute_type="int8")
    segs, _ = m.transcribe(audio, word_timestamps=True, vad_filter=True)
    words = [{"w": x.word.strip(), "s": round(x.start, 3), "e": round(x.end, 3)} for s in segs for x in s.words if x.word.strip()]
    (wd / "assets" / "words.json").write_text(json.dumps(words, indent=0))
    print(f"{len(words)} words")
    print(" ".join(f"{i}:{w['w']}" for i, w in enumerate(words)))


if __name__ == "__main__":
    main()

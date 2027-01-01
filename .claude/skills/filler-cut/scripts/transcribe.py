"""Word timestamps that keep the fillers and false starts (plain transcripts drop them).

    python -I transcribe.py <clip> <workdir> [--model small.en]

Writes <workdir>/assets/words.json. The prompt nudges whisper to write "um", "uh" and repeated words instead of tidying them.
"""
import json
import subprocess
import sys
from pathlib import Path

import numpy as np
from faster_whisper import WhisperModel

PROMPT = "Umm, so, uh, I was, I was like, hmm, you know, I mean, it is, it is, okay."


def main():
    clip, wd = sys.argv[1], Path(sys.argv[2])
    model = sys.argv[sys.argv.index("--model") + 1] if "--model" in sys.argv else "small.en"
    (wd / "assets").mkdir(parents=True, exist_ok=True)
    pcm = subprocess.run(["ffmpeg", "-v", "error", "-i", clip, "-vn", "-ac", "1", "-ar", "16000", "-f", "s16le", "-"], capture_output=True, check=True).stdout
    audio = np.frombuffer(pcm, np.int16).astype(np.float32) / 32768.0
    segs, _ = WhisperModel(model, device="cpu", compute_type="int8").transcribe(audio, word_timestamps=True, initial_prompt=PROMPT,
                                                                                condition_on_previous_text=False)
    words = [{"w": x.word.strip(), "s": round(x.start, 3), "e": round(x.end, 3)} for s in segs for x in s.words if x.word.strip()]
    (wd / "assets" / "words.json").write_text(json.dumps(words, indent=0))
    print(" ".join(f"{i}:{w['w']}" for i, w in enumerate(words)))


if __name__ == "__main__":
    main()

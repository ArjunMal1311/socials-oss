#!/usr/bin/env python3
"""Voice, sound effects and music from ElevenLabs, timed to the scene and mixed to -14 LUFS.

sound.json:
    {"voice": {"id": "TX3LPaxmHKxFdv7VOQHJ", "speed": 1.1},
     "lines": [{"at": 0.2, "say": "Fuel is about a third of what it costs."}],
     "effects": {"slap": {"prompt": "one sheet of paper slapped on a table, dry, close", "seconds": 0.6, "gain": -6}},
     "music": {"prompt": "soft upbeat instrumental bed, no vocals", "gain": -24}}

A scene lists its cues as [seconds, "name"]; every cue whose name is in "effects" plays there. An effect or the music can be
a file you already have: {"file": "slap.wav"}. ElevenLabs needs ELEVENLABS_API_KEY; each paid result is kept in
~/.cache/socials-sound, so the same line or effect is only paid for once.
The same copy lives in paper-collage, flat-glow, storybook and type-it-reel.
"""
import base64
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path

API = "https://api.elevenlabs.io"
CACHE = Path(os.environ.get("SOCIALS_SOUND_CACHE", Path.home() / ".cache" / "socials-sound"))
LIAM = "TX3LPaxmHKxFdv7VOQHJ"
SPENT = {"characters": 0, "effect_seconds": 0.0}


def _post(path, body):
    key = os.environ.get("ELEVENLABS_API_KEY")
    if not key:
        sys.exit("FAIL: set ELEVENLABS_API_KEY (elevenlabs.io > Developers > API keys), or give your own files with \"file\"")
    req = urllib.request.Request(API + path, data=json.dumps(body).encode(), headers={"xi-api-key": key, "Content-Type": "application/json"})
    for wait in (2, 6, 0):
        try:
            return urllib.request.urlopen(req, timeout=120).read()
        except urllib.error.HTTPError as e:
            if e.code != 429 or not wait:
                sys.exit(f"FAIL: ElevenLabs answered {e.code}: {e.read()[:300].decode('utf8', 'replace')}")
            time.sleep(wait)


def _cached(kind, body, ext, make):
    CACHE.mkdir(parents=True, exist_ok=True)
    f = CACHE / f"{kind}-{hashlib.sha256(json.dumps(body, sort_keys=True).encode()).hexdigest()[:20]}.{ext}"
    if not f.exists():
        data = make()
        tmp = f.with_suffix(".part")
        tmp.write_bytes(data)
        tmp.replace(f)
    return f


def speak(text, voice=None):
    """Returns (mp3 path, [[word, start, end], ...])."""
    v = {"id": LIAM, "model": "eleven_multilingual_v2", "speed": 1.1, "stability": 0.45, **(voice or {})}
    body = {"text": text, "model_id": v["model"], "voice_settings": {"stability": v["stability"], "similarity_boost": 0.8, "speed": v["speed"]}}

    def make():
        SPENT["characters"] += len(text)
        return _post(f"/v1/text-to-speech/{v['id']}/with-timestamps?output_format=mp3_44100_128", body)
    d = json.loads(_cached("voice", {**body, "id": v["id"]}, "json", make).read_bytes())
    mp3 = _cached("voice", {**body, "id": v["id"]}, "mp3", lambda: base64.b64decode(d["audio_base64"]))
    al, words, cur = d["alignment"], [], None
    for ch, a, b in zip(al["characters"], al["character_start_times_seconds"], al["character_end_times_seconds"]):
        if ch.isspace():
            cur = None
        elif cur is None:
            cur = [ch, a, b]
            words.append(cur)
        else:
            cur[0] += ch
            cur[2] = b
    return mp3, words


def effect(e, base):
    if e.get("file"):
        return Path(base, e["file"])
    body = {"text": e["prompt"], "duration_seconds": max(0.5, min(22, e.get("seconds", 1))), "prompt_influence": e.get("influence", 0.5)}

    def make():
        SPENT["effect_seconds"] += body["duration_seconds"]
        return _post("/v1/sound-generation", body)
    return _cached("effect", body, "mp3", make)


def _loudness(f):
    r = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", str(f), "-af", "ebur128=peak=true", "-f", "null", "-"], capture_output=True, text=True).stderr
    tail = r[r.rindex("Summary"):]
    return float(re.search(r"I:\s+(-?[\d.]+|-inf)", tail)[1]), float(re.search(r"Peak:\s+(-?[\d.]+|-inf)", tail)[1])


def _level(f, tmp, target, trim=False, chain=""):
    """Cut the silence in front and set the level once: voice and music by loudness, short effects by peak."""
    n = len(list(Path(tmp).iterdir()))
    a, b = Path(tmp, f"{n}a.wav"), Path(tmp, f"{n}b.wav")
    cut = "silenceremove=start_periods=1:start_threshold=-38dB," if trim else ""
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(f), "-af", f"{chain}{cut}aresample=48000,aformat=sample_fmts=flt:channel_layouts=stereo", "-c:a", "pcm_f32le", str(a)], check=True)
    if trim:
        r = subprocess.run(["ffmpeg", "-hide_banner", "-i", str(a), "-af", "volumedetect", "-f", "null", "-"], capture_output=True, text=True).stderr
        m = re.search(r"max_volume: (-?[\d.]+)", r)
        if not m:
            sys.exit(f"FAIL: {f} is silent")
        now = float(m[1])
    else:
        now = _loudness(a)[0]
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(a), "-af", f"volume={target - now:.2f}dB", "-c:a", "pcm_f32le", str(b)], check=True)
    return b


def mix(spec, cues, seconds, out, base="."):
    """Voice lines + cued effects + music under the voice -> one file of exactly `seconds`, at -14 LUFS."""
    with tempfile.TemporaryDirectory() as tmp:
        return _mix(spec, cues, seconds, out, base, tmp)


def _mix(spec, cues, seconds, out, base, tmp):
    inp, flt, voice, other = [], [], [], []

    def add(f):
        inp.extend(["-i", str(f)])
        return len(inp) // 2 - 1
    for ln in spec.get("lines", []):
        f = Path(base, ln["file"]) if ln.get("file") else speak(ln["say"], {**spec.get("voice", {}), **ln.get("voice", {})})[0]
        i = add(_level(f, tmp, -16, chain="highpass=f=70,"))
        flt.append(f"[{i}:a]adelay={round(ln['at'] * 1000)}:all=1[v{i}]")
        voice.append(f"[v{i}]")
    eff, missing, ready = spec.get("effects", {}), set(), {}
    for k, (t, name) in enumerate(cues):
        if name not in eff:
            missing.add(name)
            continue
        e = eff[name]
        if name not in ready:
            ready[name] = _level(effect(e, base), tmp, -3, trim=True)
        i, keep = add(ready[name]), e.get("keep", e.get("seconds", 30))
        rate = round(48000 * (1 + 0.03 * ((k * 7) % 5 - 2))) if e.get("vary") else 48000
        flt.append(f"[{i}:a]atrim=duration={keep:.3f},asetrate={rate},aresample=48000,afade=t=in:d=0.006,afade=t=out:st={max(0, keep - 0.08):.3f}:d=0.08,"
                   f"volume={e.get('gain', -8)}dB,adelay={round(t * 1000)}:all=1[e{i}]")
        other.append(f"[e{i}]")
    if missing:
        print("  cues with no sound:", ", ".join(sorted(missing)))
    if spec.get("music"):
        i = add(_level(effect({"seconds": 22, **spec["music"]}, base), tmp, -16))
        flt.append(f"[{i}:a]aloop=loop=-1:size=2000000,atrim=duration={seconds},volume={spec['music'].get('gain', -22)}dB,"
                   f"afade=t=in:d=0.4,afade=t=out:st={max(0, seconds - 1.2)}:d=1.2[mus]")
        if voice:
            flt.append("".join(voice) + f"amix=inputs={len(voice)}:normalize=0:duration=longest,apad=whole_dur={seconds},asplit=2[vo][key]")
            flt.append("[mus][key]sidechaincompress=threshold=0.03:ratio=4:attack=30:release=350[bed]")
            voice, other = ["[vo]"], other + ["[bed]"]
        else:
            other.append("[mus]")
    if not voice + other:
        sys.exit("FAIL: nothing to mix")
    raw = Path(str(out) + ".raw.wav")
    graph = ";".join(flt + ["".join(voice + other) + f"amix=inputs={len(voice + other)}:normalize=0:duration=longest,apad=whole_dur={seconds},atrim=duration={seconds}[m]"])
    subprocess.run(["ffmpeg", "-v", "error", "-y", *inp, "-filter_complex", graph, "-map", "[m]", "-c:a", "pcm_f32le", str(raw)], check=True)
    gain = -14 - _loudness(raw)[0]
    for _ in range(3):  # the limiter takes a little loudness away; correct for it
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(raw), "-af", f"volume={gain}dB,aresample=192000,alimiter=limit=0.82:level=0:attack=3:release=60,aresample=48000",
                        "-b:a", "256k", str(out)], check=True)
        got, peak = _loudness(out)
        if abs(got + 14) < 0.4:
            break
        gain += -14 - got
    raw.unlink()
    print(f"  sound: {got:.1f} LUFS, peak {peak:.1f} dBTP; ElevenLabs this run: {SPENT['characters']} characters, {SPENT['effect_seconds']:.0f} s of effects")
    return out


def mux(silent, audio, out):
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(silent), "-i", str(audio), "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-c:a", "aac", "-b:a", "256k",
                    "-shortest", "-movflags", "+faststart", str(out)], check=True)

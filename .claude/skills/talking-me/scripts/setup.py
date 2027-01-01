#!/usr/bin/env python3
"""Get the lip sync model (Ditto, Apache-2.0) and its own Python, once.

    setup.py --ready       what is here, what is missing, how big it is
    setup.py --install     about 2.3 GB of model files and 3 GB of Python packages

Everything goes into one folder, ~/.cache/socials/talking-me (change it with TALKING_ME_HOME). Delete the folder and it is gone.
Nothing is sent anywhere: your clip, your voice and the film stay on this computer.
"""
import argparse
import json
import os
import shutil
import subprocess
import sys
import urllib.request
from pathlib import Path

HOME = Path(os.environ.get("TALKING_ME_HOME", Path.home() / ".cache/socials/talking-me"))
CODE, FILES, ENV = HOME / "code", HOME / "models", HOME / "env"
REPO, COMMIT = "https://github.com/antgroup/ditto-talkinghead.git", "c3e47ee"
HUB = "https://huggingface.co/digital-avatar/ditto-talkinghead/resolve/main/"
CONFIG = "ditto_cfg/v0.4_hubert_cfg_pytorch.pkl"
# InsightFace's two files are left out on purpose: they are not free for every use. MediaPipe finds the face instead.
MODELS = {
    CONFIG: 0,
    "ditto_pytorch/models/appearance_extractor.pth": 3387959,
    "ditto_pytorch/models/motion_extractor.pth": 112545506,
    "ditto_pytorch/models/stitch_network.pth": 2393098,
    "ditto_pytorch/models/warp_network.pth": 182180086,
    "ditto_pytorch/models/decoder.pth": 221813590,
    "ditto_pytorch/models/lmdm_v0.4_hubert.pth": 191247715,
    "ditto_pytorch/aux_models/face_landmarker.task": 3758596,
    "ditto_pytorch/aux_models/landmark203.onnx": 114666491,
    "ditto_pytorch/aux_models/hubert_streaming_fix_kv.onnx": 1460740880,
}
PACKAGES = ["torch", "librosa", "onnxruntime", "einops", "tqdm", "opencv-python-headless", "scikit-image", "mediapipe", "matplotlib", "filetype", "imageio",
            "imageio-ffmpeg", "cython", "setuptools", "soundfile", "scipy"]
FACE_BEFORE = "            det, _ = self.insightface_det(img)"
FACE_AFTER = '''            lmk = self.landmark478(img)
            if lmk is None or len(lmk) == 0:
                raise ValueError("no face found in the first frame")
            pts = lmk[0][:, :2] * np.array([img.shape[1], img.shape[0]], dtype=np.float32)
            five = np.stack([(pts[33] + pts[133]) / 2, (pts[362] + pts[263]) / 2, pts[1], pts[61], pts[291]])
            rough = crop_image(img, five.astype(np.float32), dsize=self.landmark203.dsize, scale=2.6, vy_ratio=-0.1, pt_crop_flag=False)
            lmk_for_track = self.landmark203(rough["img_crop"], rough["M_c2o"])
'''


def patch(text):
    """The face finder without InsightFace. Running it twice changes nothing."""
    if "insightface_det(img)" not in text:
        return text
    text = text.replace("from ..aux_models.insightface_det import InsightFaceDet\n", "").replace("from ..aux_models.insightface_landmark106 import Landmark106\n", "")
    text = text.replace("        self.insightface_det = InsightFaceDet(**insightface_det_cfg)\n", "").replace("        self.landmark106 = Landmark106(**landmark106_cfg)\n", "")
    a, b = text.index(FACE_BEFORE), text.index("        else:  # track for video frames")
    return text[:a] + FACE_AFTER + text[b:]


def python():
    return ENV / ("Scripts/python.exe" if os.name == "nt" else "bin/python")


def missing():
    return [f for f, size in MODELS.items() if not (FILES / f).is_file() or (size and (FILES / f).stat().st_size != size)]


def card():
    try:
        out = subprocess.run(["nvidia-smi", "--query-gpu=name,memory.total", "--format=csv,noheader"], capture_output=True, text=True, timeout=20)
        return out.stdout.strip().splitlines()[0] if out.returncode == 0 and out.stdout.strip() else None
    except (OSError, subprocess.TimeoutExpired):
        return None


def state():
    gone = missing()
    s = {"graphics card": card(), "ffmpeg": bool(shutil.which("ffmpeg")), "code": (CODE / "stream_pipeline_offline.py").is_file(), "python": python().exists(),
         "model files missing": len(gone), "to download, GB": round(sum(MODELS[f] for f in gone) / 1e9, 1), "folder": str(HOME)}
    s["ready"] = bool(s["graphics card"] and s["ffmpeg"] and s["code"] and s["python"] and not gone)
    return s


def fetch(name):
    to = FILES / name
    to.parent.mkdir(parents=True, exist_ok=True)
    part = to.with_name(to.name + ".part")
    have = part.stat().st_size if part.exists() else 0
    ask = urllib.request.Request(HUB + name, headers={"Range": f"bytes={have}-"} if have else {})
    with urllib.request.urlopen(ask, timeout=60) as r, open(part, "ab" if have and r.status == 206 else "wb") as f:
        shutil.copyfileobj(r, f, 1 << 20)
    if MODELS[name] and part.stat().st_size != MODELS[name]:
        sys.exit(f"{name} is not complete. Run --install again, it goes on where it stopped.")
    part.replace(to)
    print("have", name, flush=True)


def install():
    if not shutil.which("uv") or not shutil.which("git"):
        sys.exit("This needs uv (https://docs.astral.sh/uv/) and git.")
    HOME.mkdir(parents=True, exist_ok=True)
    if not (CODE / ".git").exists():
        subprocess.run(["git", "clone", "--quiet", REPO, str(CODE)], check=True)
    subprocess.run(["git", "-C", str(CODE), "checkout", "--quiet", COMMIT], check=True)
    info = CODE / "core/atomic_components/source2info.py"
    info.write_text(patch(info.read_text()))
    if not python().exists():
        subprocess.run(["uv", "venv", "--quiet", "--python", "3.12", str(ENV)], check=True)
    subprocess.run(["uv", "pip", "install", "--quiet", "--python", str(python()), *PACKAGES], check=True)
    for name in missing():
        fetch(name)


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--ready", action="store_true")
    p.add_argument("--install", action="store_true")
    a = p.parse_args()
    if a.install:
        install()
    print(json.dumps(state(), indent=1))


if __name__ == "__main__":
    main()

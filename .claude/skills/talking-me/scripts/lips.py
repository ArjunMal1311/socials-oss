"""Runs inside the model's own Python: lips.py <clip.mp4> <voice.wav> <out.mp4>. talk.py calls it."""
import os
import sys

home = os.environ["TALKING_ME_HOME"]
clip, voice, out = (os.path.abspath(x) for x in sys.argv[1:4])
os.chdir(home + "/code")
sys.path.insert(0, home + "/code")
from inference import StreamSDK, run, seed_everything  # noqa: E402

seed_everything(int(os.environ.get("TALKING_ME_SEED", 7)))
sdk = StreamSDK(home + "/models/ditto_cfg/v0.4_hubert_cfg_pytorch.pkl", home + "/models/ditto_pytorch")
# relative_d off: the new mouth replaces the one in the clip. Left on, the old movement is added to the new one.
run(sdk, voice, clip, out, {"setup_kwargs": {"relative_d": False}})

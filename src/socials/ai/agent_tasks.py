"""Agent mode: the pipeline hands each model call to the coding agent you already run (Claude Code, Codex,
Cursor, ...) instead of calling an API. No model key is needed.

A call becomes a task folder; the agent answers it; the waiting pipeline reads the answer and goes on, so the
pipeline's own checks and saving run unchanged.

    <AGENT_DIR>/tasks/<id>/prompt.md      the prompt, with [image NN: images/NN.jpg] where each picture goes
    <AGENT_DIR>/tasks/<id>/images/NN.jpg  frames of a reel, thumbnails
    <AGENT_DIR>/tasks/<id>/meta.json      {"id", "stage", "expect_json", "images", "created"}
    <AGENT_DIR>/tasks/<id>/claimed        written by `socials agent next` so two agents never take the same task
    <AGENT_DIR>/tasks/<id>/answer.txt     written by `socials agent submit`; the pipeline then deletes the folder

AGENT_DIR defaults to data/agent. AGENT_TASK_TIMEOUT (seconds, default 1800) is how long the pipeline waits.
"""
import json
import mimetypes
import os
import secrets
import shutil
import time
from typing import List, Optional

from socials.ai.config import int_env
from socials.ai.media import Blob, Part, Text

CLAIM_STALE_SECONDS = 30 * 60


def root() -> str:
    return os.path.abspath(os.getenv("AGENT_DIR") or os.path.join("data", "agent"))


def tasks_dir() -> str:
    return os.path.join(root(), "tasks")


def task_dir(task_id: str) -> str:
    if not task_id or "/" in task_id or task_id.startswith("."):
        raise ValueError(f"not a task id: {task_id!r}")
    return os.path.join(tasks_dir(), task_id)


def _extension(mime: str) -> str:
    return {"image/jpeg": ".jpg", "image/png": ".png", "image/webp": ".webp"}.get(
        mime, mimetypes.guess_extension(mime) or ".bin")


def write_task(parts: List[Part], stage: str = "default", expect_json: bool = False) -> str:
    """Write one task folder for these parts. Returns the task id."""
    task_id = f"{time.time_ns()}-{secrets.token_hex(2)}"
    folder = task_dir(task_id)
    tmp = folder + ".tmp"
    os.makedirs(os.path.join(tmp, "images"), exist_ok=True)
    lines, n = [], 0
    for part in parts:
        if isinstance(part, Text):
            lines.append(part.text)
        elif isinstance(part, Blob) and part.kind == "image":
            n += 1
            name = f"images/{n:02d}{_extension(part.mime_type)}"
            with open(os.path.join(tmp, name), "wb") as f:
                f.write(part.data)
            lines.append(f"[image {n:02d}: {name}]")
    with open(os.path.join(tmp, "prompt.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(lines))
    with open(os.path.join(tmp, "meta.json"), "w", encoding="utf-8") as f:
        json.dump({"id": task_id, "stage": stage, "expect_json": expect_json, "images": n,
                   "created": time.time()}, f)
    os.rename(tmp, folder)   # the task appears whole or not at all
    return task_id


def clean_answer(text: str) -> str:
    """Drop a ```json fence an agent may wrap around its answer."""
    s = text.strip()
    if s.startswith("```"):
        s = s.split("\n", 1)[1] if "\n" in s else ""
        if s.rstrip().endswith("```"):
            s = s.rstrip()[:-3]
    return s.strip()


def wait_answer(task_id: str, timeout: Optional[float] = None, poll: float = 0.5) -> Optional[str]:
    """Block until the task is answered. Returns the answer and removes the folder, or None on timeout."""
    folder = task_dir(task_id)
    path = os.path.join(folder, "answer.txt")
    deadline = time.time() + (timeout if timeout is not None else int_env("AGENT_TASK_TIMEOUT", 1800))
    while time.time() < deadline:
        if os.path.exists(path):
            with open(path, encoding="utf-8") as f:
                answer = f.read()
            shutil.rmtree(folder, ignore_errors=True)
            return answer
        time.sleep(poll)
    shutil.rmtree(folder, ignore_errors=True)
    return None


def pending() -> List[str]:
    """Ids of tasks with no answer yet, oldest first."""
    try:
        names = os.listdir(tasks_dir())
    except FileNotFoundError:
        return []
    out = []
    for name in sorted(names):
        folder = os.path.join(tasks_dir(), name)
        if name.endswith(".tmp") or not os.path.isdir(folder):
            continue
        if not os.path.exists(os.path.join(folder, "answer.txt")):
            out.append(name)
    return out


def claim(task_id: str) -> bool:
    """Mark a task as taken. False when another agent holds a fresh claim on it."""
    marker = os.path.join(task_dir(task_id), "claimed")
    try:
        if os.path.exists(marker) and time.time() - os.path.getmtime(marker) > CLAIM_STALE_SECONDS:
            os.remove(marker)
        fd = os.open(marker, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
        os.close(fd)
        return True
    except FileExistsError:
        return False
    except FileNotFoundError:   # answered and removed meanwhile
        return False


def next_task() -> Optional[str]:
    for task_id in pending():
        if claim(task_id):
            return task_id
    return None


def read_task(task_id: str) -> dict:
    """meta.json plus the prompt (image paths made absolute), the image paths and the folder."""
    folder = task_dir(task_id)
    with open(os.path.join(folder, "meta.json"), encoding="utf-8") as f:
        meta = json.load(f)
    with open(os.path.join(folder, "prompt.md"), encoding="utf-8") as f:
        prompt = f.read()
    images_dir = os.path.join(folder, "images")
    meta["image_paths"] = (sorted(os.path.join(images_dir, n) for n in os.listdir(images_dir))
                           if os.path.isdir(images_dir) else [])
    meta["prompt"] = prompt.replace(": images/", f": {images_dir}/")
    meta["folder"] = folder
    return meta


def submit(task_id: str, answer: str) -> None:
    """Write the answer for a waiting task. Raises FileNotFoundError when there is no such task."""
    folder = task_dir(task_id)
    if not os.path.isdir(folder):
        raise FileNotFoundError(f"no waiting task {task_id} (already answered, or the run timed out)")
    text = clean_answer(answer)   # a fenced answer is never wanted raw, JSON mode or not
    if not text:
        raise ValueError("the answer is empty")
    tmp = os.path.join(folder, "answer.tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        f.write(text)
    os.rename(tmp, os.path.join(folder, "answer.txt"))

"""Tiny JSON file helpers shared across the project: load_json (with a default) and save_json."""
import json
from typing import Any


def load_json(path: str, default: Any = None) -> Any:
    """Parsed JSON from path, or default if the file is missing, unreadable or not valid JSON."""
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return default


def save_json(path: str, data: Any) -> None:
    """Write data to path as indented JSON (values json cannot encode, e.g. datetimes, are written as text)."""
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, default=str)

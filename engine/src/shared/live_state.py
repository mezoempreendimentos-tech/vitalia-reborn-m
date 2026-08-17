"""Persistência JSON atômica para dados vivos de baixa frequência."""
from __future__ import annotations

import json
import os
import tempfile
from pathlib import Path
from typing import Any


LIVE_ROOT = Path(os.environ.get("AETHERNUS_LIVE_ROOT", str(Path(__file__).resolve().parents[2] / "live")))


def load_json(relative_path: str, default: Any) -> Any:
    path = LIVE_ROOT / relative_path
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError, OSError):
        return default


def save_json(relative_path: str, value: Any) -> None:
    path = LIVE_ROOT / relative_path
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary = tempfile.mkstemp(prefix=".state-", suffix=".json", dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump(value, handle, ensure_ascii=False, indent=2, sort_keys=True)
        os.replace(temporary, path)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


def player_path(entity_id: str) -> str:
    safe_id = "".join(char for char in entity_id if char.isalnum() or char in "_-" )[:64]
    return f"players/{safe_id or 'unknown'}.json"

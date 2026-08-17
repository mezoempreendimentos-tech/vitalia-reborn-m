"""RoomLoader — carrega definições de sala do filesystem (data/).

Endereçamento derivável da VNUM: R<world><continent><region><zone><entity>
→ path: <data_root>/world/<world>/<continent>/<region>/<zone>/rooms.json
"""
from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any

log = logging.getLogger("yggdrasil.room_loader")


class RoomLoader:
    """Carrega salas a partir do data/."""

    def __init__(self, data_root: Path) -> None:
        self.data_root = data_root
        self._cache: dict[str, dict[str, Any]] = {}

    def _vnum_to_path(self, vnum: str) -> Path | None:
        """Deriva o path do arquivo JSON a partir da VNUM."""
        if len(vnum) < 13:  # 1 letra + 12 dígitos
            return None
        if vnum[0] not in "R":  # v0.1 só rooms
            return None
        # R 01 01 01 01 0001 → world/01/01/01/01/rooms.json
        world = vnum[1:3]
        continent = vnum[3:5]
        region = vnum[5:7]
        zone = vnum[7:9]
        return self.data_root / "world" / world / continent / region / zone / "rooms.json"

    def get(self, vnum: str) -> dict[str, Any] | None:
        """Retorna a definição da sala pela VNUM, ou None."""
        if vnum in self._cache:
            return self._cache[vnum]
        path = self._vnum_to_path(vnum)
        if path is None or not path.exists():
            return None
        try:
            with open(path, encoding="utf-8") as f:
                data = json.load(f)
        except (OSError, json.JSONDecodeError) as e:
            log.error("falha ao ler %s: %s", path, e)
            return None
        rooms = data.get("rooms", {})
        room = rooms.get(vnum)
        if room is not None:
            self._cache[vnum] = room
        return room

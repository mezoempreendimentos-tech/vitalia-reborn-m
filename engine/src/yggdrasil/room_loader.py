"""RoomLoader — carrega definições de sala do filesystem (data/).

Endereçamento derivável da VNUM: R<world><continent><region><zone><entity>
→ path: <data_root>/world/<world>/<continent>/<region>/<zone>/rooms.json
"""
from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any

from shared.live_state import load_json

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

    def is_available(self, vnum: str) -> bool:
        """Retorna se uma sala declarada já pode ser acessada no mundo vivo.

        Salas de obras possuem VNUM estável desde a geração do mapa, mas ficam
        inacessíveis até que o projeto correspondente seja concluído. Isso evita
        criar VNUMs em runtime e, ao mesmo tempo, torna a expansão da cidade
        perceptível no movimento real.
        """
        room = self.get(vnum)
        if room is None:
            return False
        project_key = room.get("requires_project")
        if not project_key:
            return True
        state = load_json("citadel/sarn.json", {})
        project = state.get("projects", {}).get(str(project_key), {}) if isinstance(state, dict) else {}
        return project.get("status") == "complete"

    def unavailable_reason(self, vnum: str) -> str:
        room = self.get(vnum) or {}
        project_key = room.get("requires_project")
        if project_key:
            return "A passagem ainda está fechada: a obra urbana correspondente não foi concluída."
        return "Esse caminho não está disponível."

    def available_exits(self, room: dict[str, Any]) -> dict[str, str]:
        """Filtra saídas que apontam para fundações urbanas ainda indisponíveis."""
        return {
            direction: target
            for direction, target in room.get("exits", {}).items()
            if self.is_available(target)
        }

"""ObjectLoader — carrega blueprints de object (O) do filesystem (data/).

Endereçamento derivável da VNUM: O<world><continent><region><zone><entity>
→ path: <data_root>/world/<world>/<continent>/<region>/<zone>/objects.json
"""
from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any

log = logging.getLogger("yggdrasil.object_loader")


class ObjectLoader:
    """Carrega blueprints de object a partir do data/."""

    def __init__(self, data_root: Path) -> None:
        self.data_root = data_root
        self._cache: dict[str, dict[str, Any]] = {}

    def _vnum_to_path(self, vnum: str) -> Path | None:
        if len(vnum) < 13:
            return None
        if vnum[0] not in "O":
            return None
        world = vnum[1:3]
        continent = vnum[3:5]
        region = vnum[5:7]
        zone = vnum[7:9]
        return self.data_root / "world" / world / continent / region / zone / "objects.json"

    def get(self, vnum: str) -> dict[str, Any] | None:
        """Retorna o blueprint do objeto (dict cru de objects.json) ou None."""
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
        obj = data.get("objects", {}).get(vnum)
        if obj is not None:
            self._cache[vnum] = obj
        return obj

    def get_all(self) -> list[dict[str, Any]]:
        """Retorna todos os blueprints de objetos (dict vnum -> dict)."""
        out: list[dict[str, Any]] = []
        world_root = self.data_root / "world"
        if not world_root.exists():
            return out
        for path in world_root.rglob("objects.json"):
            try:
                with open(path, encoding="utf-8") as f:
                    data = json.load(f)
            except (OSError, json.JSONDecodeError) as e:
                log.error("falha ao ler %s: %s", path, e)
                continue
            for obj in data.get("objects", {}).values():
                out.append(obj)
        return out

"""MaterialLoader — carrega definições (blueprints) de materiais do filesystem (data/).

Endereçamento derivável da VNUM: A<world><continent><region><zone><entity>
→ path: <data_root>/world/<world>/<continent>/<region>/<zone>/materials.json
"""
from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any

log = logging.getLogger("yggdrasil.material_loader")


class MaterialLoader:
    """Carrega blueprints de material a partir do data/."""

    def __init__(self, data_root: Path) -> None:
        self.data_root = data_root
        self._cache: dict[str, dict[str, Any]] = {}

    def _vnum_to_path(self, vnum: str) -> Path | None:
        if len(vnum) < 13:
            return None
        if vnum[0] not in "A":
            return None
        world = vnum[1:3]
        continent = vnum[3:5]
        region = vnum[5:7]
        zone = vnum[7:9]
        return self.data_root / "world" / world / continent / region / zone / "materials.json"

    def get(self, vnum: str) -> dict[str, Any] | None:
        """Retorna o blueprint do material (dict cru de materials.json) ou None."""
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
        mat = data.get("materials", {}).get(vnum)
        if mat is not None:
            self._cache[vnum] = mat
        return mat

    def get_all(self) -> list[dict[str, Any]]:
        """Retorna todos os materiais do data/world (varrendo recursivamente)."""
        out: list[dict[str, Any]] = []
        world_root = self.data_root / "world"
        if not world_root.exists():
            return out
        for path in world_root.rglob("materials.json"):
            try:
                with open(path, encoding="utf-8") as f:
                    data = json.load(f)
            except (OSError, json.JSONDecodeError) as e:
                log.error("falha ao ler %s: %s", path, e)
                continue
            for mat in data.get("materials", {}).values():
                out.append(mat)
        return out

"""NodeLoader — carrega definições de node do filesystem (data/).

Endereçamento derivável da VNUM: N<world><continent><region><zone><entity>
→ path: <data_root>/world/<world>/<continent>/<region>/<zone>/nodes.json

**Mudança em 2026-08-10:** o campo `room` saiu do blueprint (ver
`zone_manifest.py`). O loader pode receber um `ZoneManifest` opcional —
se injetado, `get_in_room()` consulta o manifesto; se não, faz fallback
pro comportamento antigo.
"""
from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any

log = logging.getLogger("yggdrasil.node_loader")


class NodeLoader:
    """Carrega nodes a partir do data/."""

    def __init__(
        self,
        data_root: Path,
        manifest: "Any | None" = None,  # ZoneManifest (forward ref)
    ) -> None:
        self.data_root = data_root
        self._cache: dict[str, dict[str, Any]] = {}
        self._manifest = manifest

    def _vnum_to_path(self, vnum: str) -> Path | None:
        """Deriva o path do arquivo JSON a partir da VNUM."""
        if len(vnum) < 13:
            return None
        if vnum[0] not in "N":
            return None
        world = vnum[1:3]
        continent = vnum[3:5]
        region = vnum[5:7]
        zone = vnum[7:9]
        return self.data_root / "world" / world / continent / region / zone / "nodes.json"

    def get(self, vnum: str) -> dict[str, Any] | None:
        """Retorna a definição do node pela VNUM, ou None."""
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
        nodes = data.get("nodes", {})
        node = nodes.get(vnum)
        if node is not None:
            self._cache[node.get("vnum", "")] = node
        return node

    def get_in_room(self, room_vnum: str) -> list[dict[str, Any]]:
        """Retorna os nodes que devem estar nesta sala.

        Schema novo: se ZoneManifest injetado, consulta o manifesto.
        Schema legado: filtra por `room` no blueprint (compat).
        """
        if self._manifest is not None:
            vnums = self._manifest.node_vnums_in_room(room_vnum)
            result: list[dict[str, Any]] = []
            for vnum in vnums:
                bp = self.get(vnum)
                if bp is not None:
                    result.append(bp)
            return result

        # Fallback legado
        if len(room_vnum) < 13 or room_vnum[0] not in "R":
            return []
        world = room_vnum[1:3]
        continent = room_vnum[3:5]
        region = room_vnum[5:7]
        zone = room_vnum[7:9]
        path = self.data_root / "world" / world / continent / region / zone / "nodes.json"
        if not path.exists():
            return []
        try:
            with open(path, encoding="utf-8") as f:
                data = json.load(f)
        except (OSError, json.JSONDecodeError) as e:
            log.error("falha ao ler %s: %s", path, e)
            return []
        return [n for n in data.get("nodes", {}).values() if n.get("room") == room_vnum]

    def find_by_name(self, room_vnum: str, query: str) -> dict[str, Any] | None:
        """Encontra um node na sala pelo nome ou alias."""
        query = query.lower().strip()
        for node in self.get_in_room(room_vnum):
            name_en = node.get("name", {}).get("en", "").lower()
            name_pt = node.get("name", {}).get("pt", "").lower()
            vnum = node.get("vnum", "").lower()
            aliases = [a.lower() for a in node.get("aliases", [])]
            if query in (name_en, name_pt, vnum) or query in aliases:
                return node
            for candidate in (name_en, name_pt, vnum, *aliases):
                if candidate and query in candidate:
                    return node
        return None

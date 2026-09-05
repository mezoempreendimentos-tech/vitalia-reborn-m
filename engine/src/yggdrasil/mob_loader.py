"""MobLoader — carrega blueprints de mob do filesystem (data/).

Endereçamento derivável da VNUM: M<world><continent><region><zone><entity>
→ path: <data_root>/world/<world>/<continent>/<region>/<zone>/mobs.json

**Mudança em 2026-08-10:** o campo `room` saiu do blueprint. O spawn é
controlado 100% pelo `zone.json` (ver `zone_manifest.py`). O loader pode
receber um `ZoneManifest` opcional — se injetado, `get_in_room()` consulta
o manifesto; se não, faz fallback pro comportamento antigo (filtra por
`room` no blueprint) pra manter compat com blueprints legados.

**Slice 3 (2026-09-05):** alias de compat `M_TO_N`. Se um NpcLoader for
injetado, `get()` aceita VNUM `M<...>` que aponta pra um NPC migrado
(hoje em npcs.json) e retorna o blueprint NPC. Isso permite referências
legadas (citadel state, Moiras, scripts) que ainda usam `M<...>` resolverem
transparentemente durante a janela de migração.
"""
from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any

log = logging.getLogger("yggdrasil.mob_loader")


class MobLoader:
    """Carrega blueprints de mob a partir do data/."""

    def __init__(
        self,
        data_root: Path,
        manifest: "Any | None" = None,  # ZoneManifest (forward ref)
        npc_loader: "Any | None" = None,  # NpcLoader (alias M_TO_N)
    ) -> None:
        self.data_root = data_root
        self._cache: dict[str, dict[str, Any]] = {}
        # Se injetado, get_in_room consulta o manifesto ao invés do blueprint.
        self._manifest = manifest
        # Slice 3: alias M_TO_N — se MobLoader recebe VNUM M<...> que não
        # existe em mobs.json mas existe em npcs.json (NPC migrado),
        # redireciona via NpcLoader. Janela de migração: 30-90 dias.
        self._npc_loader = npc_loader

    def _vnum_to_path(self, vnum: str) -> Path | None:
        """Deriva o path do arquivo JSON a partir da VNUM."""
        if len(vnum) < 13:
            return None
        if vnum[0] not in "M":
            return None
        world = vnum[1:3]
        continent = vnum[3:5]
        region = vnum[5:7]
        zone = vnum[7:9]
        return self.data_root / "world" / world / continent / region / zone / "mobs.json"

    def get(self, vnum: str) -> dict[str, Any] | None:
        """Retorna o blueprint do mob pela VNUM, ou None.

        Slice 3 (2026-09-05): se o VNUM começa com M mas não está em
        mobs.json e o NpcLoader foi injetado, redireciona via alias
        M_TO_N. Exemplo: mob_loader.get("M010101020003") retorna o
        NPC Livia Marro enquanto a referência não é atualizada.
        """
        if vnum in self._cache:
            return self._cache[vnum]
        path = self._vnum_to_path(vnum)
        if path is None or not path.exists():
            return self._alias_lookup(vnum)
        try:
            with open(path, encoding="utf-8") as f:
                data = json.load(f)
        except (OSError, json.JSONDecodeError) as e:
            log.error("falha ao ler %s: %s", path, e)
            return None
        mobs = data.get("mobs", {})
        mob = mobs.get(vnum)
        if mob is not None:
            self._cache[vnum] = mob
            return mob
        # Não achou no mobs.json — tenta alias M_TO_N
        return self._alias_lookup(vnum)

    def _alias_lookup(self, vnum: str) -> dict[str, Any] | None:
        """Redireciona VNUM M<...> para N<...> via NpcLoader (se injetado)."""
        if self._npc_loader is None:
            return None
        if not vnum or vnum[0] != "M":
            return None
        new_vnum = "N" + vnum[1:]
        bp = self._npc_loader.get(new_vnum)
        if bp is not None:
            log.debug("mob_loader: alias M_TO_N %s -> %s", vnum, new_vnum)
            self._cache[vnum] = bp  # cacheia para não re-resolver
            return bp
        return None

    def get_in_room(self, room_vnum: str) -> list[dict[str, Any]]:
        """Retorna os mob blueprints que devem estar nesta sala.

        Se um ZoneManifest foi injetado, consulta o manifesto (schema novo).
        Caso contrário, faz fallback pro comportamento antigo (filtra por
        `room` no blueprint) — mantém compat com blueprints legados que
        ainda tenham o campo.
        """
        if self._manifest is not None:
            vnums = self._manifest.mob_vnums_in_room(room_vnum)
            result: list[dict[str, Any]] = []
            for vnum in vnums:
                bp = self.get(vnum)
                if bp is not None:
                    result.append(bp)
            return result

        # Fallback legado: filtra por `room` no blueprint
        if len(room_vnum) < 13 or room_vnum[0] not in "R":
            return []
        world = room_vnum[1:3]
        continent = room_vnum[3:5]
        region = room_vnum[5:7]
        zone = room_vnum[7:9]
        path = self.data_root / "world" / world / continent / region / zone / "mobs.json"
        if not path.exists():
            return []
        try:
            with open(path, encoding="utf-8") as f:
                data = json.load(f)
        except (OSError, json.JSONDecodeError) as e:
            log.error("falha ao ler %s: %s", path, e)
            return []
        return [m for m in data.get("mobs", {}).values() if m.get("room") == room_vnum]

    def spawn_entries_in_room(self, room_vnum: str) -> list[tuple[dict[str, Any], int]]:
        """Retorna ``(blueprint, quantidade)`` para cada spawn da sala.

        O manifesto é a fonte de verdade para população. Preservar ``qty``
        aqui impede que um único VNUM genérico seja reduzido a um único
        cidadão, guarda ou animal quando a zona pede um grupo.
        """
        if self._manifest is None:
            return [(mob, 1) for mob in self.get_in_room(room_vnum)]
        result: list[tuple[dict[str, Any], int]] = []
        for entry in self._manifest.spawns_in_room(room_vnum, "mob"):
            bp = self.get(entry.vnum)
            if bp is not None:
                result.append((bp, max(1, int(entry.qty))))
        return result

    def find_by_name(self, room_vnum: str, query: str) -> dict[str, Any] | None:
        """Encontra um mob na sala pelo nome ou alias. Match case-insensitive."""
        query = query.lower().strip()
        for mob in self.get_in_room(room_vnum):
            name_en = mob.get("name", {}).get("en", "").lower()
            name_pt = mob.get("name", {}).get("pt", "").lower()
            vnum = mob.get("vnum", "").lower()
            aliases = [a.lower() for a in mob.get("aliases", [])]
            if query in (name_en, name_pt, vnum) or query in aliases:
                return mob
            for candidate in (name_en, name_pt, vnum, *aliases):
                if candidate and query in candidate:
                    return mob
        return None

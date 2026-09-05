"""NpcLoader — carrega blueprints de NPC do filesystem (data/).

Endereçamento derivável da VNUM: P<world><continent><region><zone><entity>
→ path: <data_root>/world/<world>/<continent>/<region>/<zone>/npcs.json

**Slice 3 (2026-09-05):** NPC é uma classe distinta de MOB.
- NPC não é matável: sem ``health``/``weapon``/``armor``/``loot``/``aggro``.
- NPC tem identidade, história, civic_role, relações.
- O motor que cuida da agência narrativa do NPC é **Omoikane** (a criar).

**Letra de VNUM:** ``P`` (Person/Personagem). Letras canônicas em uso no
Aethernus: R=Room, M=Mob, N=Node, O=Object, A=Material, E=Recipe, S=Speech.
``P`` estava marcada como "Player runtime" mas Player usa entity_id de
sessão (não canônico) — o namespace ``P<13chars>`` está livre para NPC.
``C`` é o prefixo de Corpse (entity_id runtime ``C<room>-<seq>``) — não
conflita com VNUM canônico ``C<13chars>`` mas escolhemos ``P`` por
convenção Diku-MUD (P=Person, R=Room, M=Mob, N=Node, O=Object).

Este loader é só o lado de dados: lê o JSON, cacheia, resolve por nome na
sala. A runtime (imortalidade, defesa em combat, isolamento em izanami/athena)
fica em outros pontos do motor. A separação por prefixo de VNUM (``P`` para
NPC imortal, ``M`` para mob matável) é a fonte canônica da distinção.
"""
from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any

log = logging.getLogger("yggdrasil.npc_loader")


class NpcLoader:
    """Carrega blueprints de NPC a partir do data/."""

    def __init__(
        self,
        data_root: Path,
        manifest: "Any | None" = None,  # ZoneManifest (forward ref)
    ) -> None:
        self.data_root = data_root
        self._cache: dict[str, dict[str, Any]] = {}
        # Se injetado, get_in_room consulta o manifesto ao invés do blueprint.
        self._manifest = manifest

    def _vnum_to_path(self, vnum: str) -> Path | None:
        """Deriva o path do arquivo JSON a partir da VNUM."""
        if len(vnum) < 13:
            return None
        if vnum[0] not in "P":
            return None
        world = vnum[1:3]
        continent = vnum[3:5]
        region = vnum[5:7]
        zone = vnum[7:9]
        return self.data_root / "world" / world / continent / region / zone / "npcs.json"

    def get(self, vnum: str) -> dict[str, Any] | None:
        """Retorna o blueprint do NPC pela VNUM, ou None."""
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
        npcs = data.get("npcs", {})
        npc = npcs.get(vnum)
        if npc is not None:
            self._cache[vnum] = npc
        return npc

    def get_in_room(self, room_vnum: str) -> list[dict[str, Any]]:
        """Retorna os NPC blueprints que devem estar nesta sala.

        Se um ZoneManifest foi injetado, consulta o manifesto (schema novo).
        Caso contrário, faz fallback pro comportamento antigo (filtra por
        ``room`` no blueprint) — mantém compat com blueprints legados que
        ainda tenham o campo.
        """
        if self._manifest is not None:
            vnums = self._manifest.npc_vnums_in_room(room_vnum)
            result: list[dict[str, Any]] = []
            for vnum in vnums:
                bp = self.get(vnum)
                if bp is not None:
                    result.append(bp)
            return result

        # Fallback legado: filtra por ``room`` no blueprint
        if len(room_vnum) < 13 or room_vnum[0] not in "R":
            return []
        world = room_vnum[1:3]
        continent = room_vnum[3:5]
        region = room_vnum[5:7]
        zone = room_vnum[7:9]
        path = self.data_root / "world" / world / continent / region / zone / "npcs.json"
        if not path.exists():
            return []
        try:
            with open(path, encoding="utf-8") as f:
                data = json.load(f)
        except (OSError, json.JSONDecodeError) as e:
            log.error("falha ao ler %s: %s", path, e)
            return []
        return [n for n in data.get("npcs", {}).values() if n.get("room") == room_vnum]

    def spawn_entries_in_room(self, room_vnum: str) -> list[tuple[dict[str, Any], int]]:
        """Retorna ``(blueprint, quantidade)`` para cada spawn de NPC da sala.

        O manifesto é a fonte de verdade para população. Preservar ``qty``
        impede que um único VNUM genérico seja reduzido a uma única pessoa
        quando a zona pede várias (ex.: 3 patrulheiras no Portão Norte).
        """
        if self._manifest is None:
            return [(npc, 1) for npc in self.get_in_room(room_vnum)]
        result: list[tuple[dict[str, Any], int]] = []
        for entry in self._manifest.spawns_in_room(room_vnum, "npc"):
            bp = self.get(entry.vnum)
            if bp is not None:
                result.append((bp, max(1, int(entry.qty))))
        return result

    def find_by_name(self, room_vnum: str, query: str) -> dict[str, Any] | None:
        """Encontra um NPC na sala pelo nome ou alias. Match case-insensitive."""
        query = query.lower().strip()
        for npc in self.get_in_room(room_vnum):
            name_en = npc.get("name", {}).get("en", "").lower()
            name_pt = npc.get("name", {}).get("pt", "").lower()
            vnum = npc.get("vnum", "").lower()
            aliases = [a.lower() for a in npc.get("aliases", [])]
            if query in (name_en, name_pt, vnum) or query in aliases:
                return npc
            for candidate in (name_en, name_pt, vnum, *aliases):
                if candidate and query in candidate:
                    return npc
        return None

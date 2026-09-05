"""ZoneManifest — índice de spawn por room, lido dos zone.json.

Antes (v0.1 velha): o campo `room` ficava no blueprint de cada mob/node
(`mobs.json`, `nodes.json`). Isso forçava o autor a duplicar o blueprint
inteiro pra spawnar a mesma entidade em salas diferentes (ex: 1 node de
ferro em 10 salas = 10 blueprints).

Agora (v0.1 corrigida em 2026-08-10): o spawn é 100% dirigido pelo
`zone.json` (manifesto). Os blueprints em `mobs.json` e `nodes.json`
definem APENAS o que a entidade é (stats, lore, componentes). O zone.json
diz onde ela spawna, em que quantidade, e com qual cadência de respawn.

Schema do `spawn` no zone.json:
    "spawn": [
        {
            "vnum": "M010101010001",   # VNUM do blueprint (mobs.json ou nodes.json)
            "type": "mob" | "node",   # discrimina qual loader usar
            "rooms": ["R010101010003"],  # salas onde spawna
            "qty": 1,                 # quantidade POR sala (v0.1 sempre 1)
            "respawn_ticks": 60       # ticks até respawn após morte
        },
        ...
    ]

Mesmo VNUM em `rooms: ["R...01", "R...02", ...]` = 1 blueprint,
N instâncias em salas diferentes. **Sem duplicação.**
"""
from __future__ import annotations

import json
import logging
from dataclasses import dataclass
from typing import Any

log = logging.getLogger("yggdrasil.zone_manifest")


@dataclass(frozen=True)
class SpawnEntry:
    """Um spawn declarado no zone.json."""
    vnum: str
    type: str  # "mob" | "node"
    rooms: tuple[str, ...]
    qty: int = 1
    respawn_ticks: int | None = None

    def matches(self, room_vnum: str, type_: str | None = None) -> bool:
        """True se este spawn atua na sala `room_vnum` (e opcionalmente do tipo)."""
        if type_ is not None and self.type != type_:
            return False
        return room_vnum in self.rooms


class ZoneManifest:
    """Índice de spawns por zone, indexado por room para lookups O(1)."""

    def __init__(self) -> None:
        # room_vnum -> list[SpawnEntry] (1 room pode ter vários spawns)
        self._by_room: dict[str, list[SpawnEntry]] = {}
        # vnum -> SpawnEntry (1 vnum pode estar em várias rooms; guardamos a 1ª)
        self._by_vnum: dict[str, SpawnEntry] = {}
        # zone_path -> raw zone.json
        self._zones: dict[str, dict[str, Any]] = {}

    @classmethod
    def load_all(cls, data_root: Path) -> ZoneManifest:
        """Carrega TODOS os zone.json de data/ e monta o índice."""
        manifest = cls()
        world = data_root / "world"
        if not world.exists():
            log.warning("data_root sem pasta 'world/': %s", data_root)
            return manifest
        # Itera recursivamente: data/world/MM/CC/RR/ZZ/zone.json
        for zone_json in sorted(world.rglob("zone.json")):
            zone_path = zone_json.parent.relative_to(world).as_posix()
            try:
                with open(zone_json, encoding="utf-8") as f:
                    data = json.load(f)
            except (OSError, json.JSONDecodeError) as e:
                log.error("falha ao ler %s: %s", zone_json, e)
                continue
            manifest._zones[zone_path] = data
            manifest._index_spawns(zone_path, data)
        log.info(
            "ZoneManifest: %d zona(s), %d spawn(s) total, %d mob-vnum, %d node-vnum",
            len(manifest._zones),
            sum(len(s) for s in manifest._by_room.values()),
            sum(1 for s in manifest._by_vnum.values() if s.type == "mob"),
            sum(1 for s in manifest._by_vnum.values() if s.type == "node"),
        )
        return manifest

    def _index_spawns(self, zone_path: str, zone_data: dict[str, Any]) -> None:
        """Indexa os spawns de um zone.json no manifesto global."""
        for entry in zone_data.get("spawn", []):
            vnum = entry.get("vnum")
            type_ = entry.get("type")
            rooms = entry.get("rooms", [])
            qty = int(entry.get("qty", 1))
            respawn = entry.get("respawn_ticks")
            if not vnum or not type_ or not rooms:
                log.warning(
                    "zone %s: spawn inválido (vnum=%s, type=%s, rooms=%s) — pulando",
                    zone_path, vnum, type_, rooms,
                )
                continue
            spawn = SpawnEntry(
                vnum=vnum,
                type=type_,
                rooms=tuple(rooms),
                qty=qty,
                respawn_ticks=int(respawn) if respawn is not None else None,
            )
            for room in rooms:
                self._by_room.setdefault(room, []).append(spawn)
            # Se o vnum já existe, mantém o primeiro registro (1 vnum = 1 definição)
            self._by_vnum.setdefault(vnum, spawn)

    # ─── Consultas ──────────────────────────────────────────────────────────

    def spawns_in_room(
        self, room_vnum: str, type_: str | None = None
    ) -> list[SpawnEntry]:
        """Retorna os spawns que atuam na sala. Filtra por tipo se passado."""
        entries = self._by_room.get(room_vnum, [])
        if type_ is None:
            return list(entries)
        return [e for e in entries if e.type == type_]

    def mob_vnums_in_room(self, room_vnum: str) -> list[str]:
        """VNUMs de mobs que devem estar na sala."""
        return [e.vnum for e in self.spawns_in_room(room_vnum, "mob")]

    def node_vnums_in_room(self, room_vnum: str) -> list[str]:
        """VNUMs de nodes que devem estar na sala."""
        return [e.vnum for e in self.spawns_in_room(room_vnum, "node")]

    def npc_vnums_in_room(self, room_vnum: str) -> list[str]:
        """VNUMs de NPCs (imortais, com história) que devem estar na sala.

        Slice 3 (2026-09-05): NPCs migram de ``mobs.json`` para ``npcs.json``,
        trocando o prefixo VNUM de ``M`` para ``N``. O manifesto aceita o
        novo tipo ``"npc"`` no ``zone.json`` sem mudar contratos anteriores.
        """
        return [e.vnum for e in self.spawns_in_room(room_vnum, "npc")]

    def has_spawn(self, vnum: str) -> bool:
        return vnum in self._by_vnum

    def spawn_of(self, vnum: str) -> SpawnEntry | None:
        return self._by_vnum.get(vnum)

    def zone_data(self, zone_path: str) -> dict[str, Any] | None:
        """Acessa o zone.json cru por path (ex: '01/01/01/01')."""
        return self._zones.get(zone_path)

    def all_zones(self) -> list[str]:
        return sorted(self._zones.keys())

    def all_spawns(self) -> list[SpawnEntry]:
        """Retorna todos os SpawnEntry únicos (1 por vnum — ver `_by_vnum`)."""
        return list(self._by_vnum.values())

    def rooms_with_spawns(self, type_: str | None = None) -> list[str]:
        """Lista as rooms que têm pelo menos um spawn (opcionalmente filtrado por type)."""
        rooms: set[str] = set()
        for entry in self._by_vnum.values():
            if type_ is not None and entry.type != type_:
                continue
            for r in entry.rooms:
                rooms.add(r)
        return sorted(rooms)

    def __repr__(self) -> str:
        return (
            f"ZoneManifest(zones={len(self._zones)}, "
            f"spawns={sum(len(s) for s in self._by_room.values())})"
        )

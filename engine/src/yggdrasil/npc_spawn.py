"""Npc spawn — instancia entidades runtime de NPC a partir do blueprint.

Espelho de ``mob_spawn.py`` para a classe NPC (imortal, com agência).

**Diferenças cruciais em relação a mob_spawn:**
- NPC não recebe Health/Weapon/Defense/Soul (é imortal)
- NPC não tem corpse_loot (é pessoa, não besta)
- NPC pode ter Position (vem do manifesto de spawn, igual mob)
- NPC tem Mob component (vnum, instance_id, is_alive) com ``is_alive: True``
  permanente (imortalidade é convenção de runtime, não de schema)

**Componentes criados:**
    Mob         (vnum, is_alive=True) — mesmo nome do mob, distingue por
                                     is_attackable no npc_dict; o loader
                                     de mob NÃO vai achar este entity_id
                                     (prefixo 'N')
    Position    (room)                — vem do manifesto (zone.json)

Slice 3 (2026-09-05) — Fundação NPC vs MOB.
"""
from __future__ import annotations

import json
import logging
from typing import Any

from yggdrasil import component
from yggdrasil.component import Component
from yggdrasil.tag_store import TagStore

log = logging.getLogger("yggdrasil.npc_spawn")


def spawn_npc(
    tag_store: TagStore,
    blueprint: dict[str, Any],
    *,
    room: str = "",
    tick: int = 0,
    force: bool = False,
    entity_id: str | None = None,
) -> str | None:
    """Cria a entidade runtime do NPC a partir do blueprint.

    Returns:
        ID concreto da instância (VNUM) ou None se já existe e force=False.

    Args:
        tag_store: store de tags do mundo.
        blueprint: dict do npc (vem de npc_loader.get).
        room: VNUM da sala onde o NPC está. Vem do manifesto (zone.json).
        tick: tick atual (pra Position.entered_at).
        force: se True, sobrescreve components existentes.
    """
    vnum = blueprint.get("vnum", "")
    if not vnum:
        log.warning("spawn_npc: blueprint sem vnum")
        return None
    if not vnum.startswith("P"):
        log.error("spawn_npc: VNUM %r não começa com P — recusando", vnum)
        return None
    entity_id = entity_id or str(vnum)

    # NPC é único: se já existe (com Position), não duplica
    if not force and component.has(tag_store, entity_id, "Position"):
        return None

    # Position
    if room:
        from yggdrasil.position import set_position
        set_position(tag_store, entity_id, room, tick=tick)

    # Mob metadata (mesmo nome do mob component, mas com is_attackable)
    civic_role = blueprint.get("civic_role", [])
    if isinstance(civic_role, str):
        civic_role = [civic_role]
    component.attach(
        tag_store, entity_id,
        Component(name="Mob", tags={
            "vnum": str(vnum),
            "instance_id": entity_id,
            "is_alive": True,  # NPC é imortal; flag mantida só pra compat
            "is_attackable": False,  # <-- chave da imortalidade em runtime
            "kind": "npc",
            "civic_role": ",".join(str(role) for role in civic_role),
            "agenda": json.dumps(blueprint.get("agenda", {}), ensure_ascii=False, sort_keys=True),
        }),
    )

    # Se o NPC tem `last_seen_tick` no blueprint, preserva como tag
    # (memory é serializado em JSON porque tag_store só aceita tipos
    # escalares — str/int/float/bool).
    if "last_seen_tick" in blueprint:
        import json as _json
        memory_dict = blueprint.get("memory", {})
        component.attach(
            tag_store, entity_id,
            Component(name="Memory", tags={
                "last_seen_tick": int(blueprint.get("last_seen_tick", 0)),
                "memory": _json.dumps(memory_dict, ensure_ascii=False, sort_keys=True),
            }),
        )

    log.info("spawn: npc %s em %s", vnum, room or "<nowhere>")
    return entity_id


def is_npc_in_room(tag_store: TagStore, room: str) -> list[str]:
    """Lista os entity_ids de NPCs presentes em uma sala."""
    result: list[str] = []
    for entity_id in tag_store.entities():
        mob = component.get(tag_store, entity_id, "Mob")
        if mob is None:
            continue
        if str(mob.get("kind", "")) != "npc":
            continue
        if not bool(mob.get("is_attackable", True)):
            # NPC (imortal, não-atacável)
            from yggdrasil import position
            if position.get_position(tag_store, entity_id) == room:
                result.append(entity_id)
    return sorted(result)


def despawn_npc(tag_store: TagStore, npc_id: str) -> None:
    """Remove todos os components de um NPC."""
    for comp in ("Mob", "Position", "Memory", "States"):
        component.detach(tag_store, npc_id, comp)

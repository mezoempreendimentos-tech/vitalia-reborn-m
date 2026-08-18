"""Mob spawn — instancia os components de um mob a partir do blueprint.

v0.1: o "instance" do mob tem o mesmo vnum como entity_id (sem sufixo).
A v0.2 pode ter múltiplas instâncias do mesmo vnum, mas pra visual
smoke test 1 instância por vnum é suficiente.

**Mudança em 2026-08-10:** o `room` saiu do blueprint. O spawn é dirigido
pelo `zone.json` (manifesto de spawn) e o caller passa o `room` como
parâmetro. Isso permite o mesmo blueprint spawnar em várias salas sem
duplicação.

Componentes criados no spawn:
    Health      (hp, max_hp, regen)
    Weapon      (damage_dice, damage_type, speed)
    Defense     (armor_class)
    Soul        (bound=True) — pra Izanami funcionar
    Position    (room)         — vem do spawn, não do blueprint
    Mob         (vnum, is_alive) — metadata
"""
from __future__ import annotations

import json
import logging
from typing import Any

from yggdrasil import component, position
from yggdrasil.component import Component
from yggdrasil.tag_store import TagStore

log = logging.getLogger("yggdrasil.mob_spawn")


def spawn_mob(
    tag_store: TagStore,
    blueprint: dict[str, Any],
    *,
    room: str = "",
    tick: int = 0,
    force: bool = False,
) -> str | None:
    """Cria a entidade runtime do mob a partir do blueprint.

    Returns:
        entity_id (= blueprint["vnum"]) ou None se já existe e force=False.

    Args:
        tag_store: store de tags do mundo.
        blueprint: dict do mob (vem de mob_loader.get).
        room: VNUM da sala onde spawna. **Vem do manifesto de spawn
            (zone.json), NÃO do blueprint.** Se vazio, a entity não ganha
            Position (vai precisar de Position setada pelo chamador).
        tick: tick atual (pra Position.entered_at).
        force: se True, sobrescreve components existentes.
    """
    vnum = blueprint.get("vnum")
    if not vnum:
        log.warning("spawn_mob: blueprint sem vnum")
        return None

    # Se já existe e tem Health, não duplica
    if not force and component.has(tag_store, vnum, "Health"):
        return None

    # Health
    max_hp = int(blueprint.get("max_hp", 10))
    component.attach(
        tag_store, vnum,
        Component(name="Health", tags={"hp": max_hp, "max_hp": max_hp, "regen": 0}),
    )

    # Weapon
    weapon = blueprint.get("weapon", {})
    if weapon:
        component.attach(
            tag_store, vnum,
            Component(name="Weapon", tags={
                "damage_dice": str(weapon.get("damage_dice", "1d4")),
                "damage_type": str(weapon.get("damage_type", "blunt")),
                "speed": int(weapon.get("speed", 5)),
            }),
        )

    # Defense
    armor = int(blueprint.get("armor_class", 0))
    component.attach(
        tag_store, vnum,
        Component(name="Defense", tags={"armor_class": armor}),
    )

    # Soul
    from engines.izanami.soul import bind_soul
    bind_soul(tag_store, vnum)

    # Position — vem do PARÂMETRO, não do blueprint
    if room:
        position.set_position(tag_store, vnum, room, tick=tick)

    # Mob metadata
    component.attach(
        tag_store, vnum,
        Component(name="Mob", tags={
            "vnum": vnum,
            "is_alive": True,
            "xp_reward": int(blueprint.get("xp_reward", 0)),
            "gold_drop": int(blueprint.get("gold_drop", 0)),
            "is_hostile": bool(blueprint.get("is_hostile", True)),
            "civic_role": ",".join(str(role) for role in blueprint.get("civic_role", [])),
            "agenda": json.dumps(blueprint.get("agenda", {}), ensure_ascii=False, sort_keys=True),
            "home_room": str(blueprint.get("home_room", room)),
            "soul_behavior": str(blueprint.get("soul_behavior", "")),
        }),
    )

    log.info("spawn: mob %s em %s (HP=%d)", vnum, room or "<nowhere>", max_hp)
    return vnum


def is_mob_alive(tag_store: TagStore, mob_id: str) -> bool:
    """True se o mob existe, tem hp > 0, e Mob.is_alive=True."""
    if not component.has(tag_store, mob_id, "Health"):
        return False
    if not component.has(tag_store, mob_id, "Mob"):
        return False
    mob = component.get(tag_store, mob_id, "Mob")
    if mob is not None and not bool(mob.get("is_alive", True)):
        return False
    health = component.get(tag_store, mob_id, "Health")
    if health is None:
        return False
    return int(health.get("hp", 0)) > 0


def despawn_mob(tag_store: TagStore, mob_id: str) -> None:
    """Remove todos os components de um mob (cleanup total)."""
    for comp in ("Health", "Weapon", "Defense", "Soul", "Position", "Mob", "Combat", "States", "Corpse", "Ghost"):
        component.detach(tag_store, mob_id, comp)


def respawn_mob(
    tag_store: TagStore,
    blueprint: dict[str, Any],
    *,
    room: str = "",
    tick: int = 0,
) -> str | None:
    """Re-spawna um mob (full HP, todos components)."""
    vnum = blueprint.get("vnum")
    if vnum:
        despawn_mob(tag_store, vnum)
    return spawn_mob(tag_store, blueprint, room=room, tick=tick, force=True)

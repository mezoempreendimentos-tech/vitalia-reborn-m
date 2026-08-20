"""Mob spawn — instancia os components de um mob a partir do blueprint.

Cada entidade runtime recebe um id concreto. NPCs únicos preservam o VNUM
como id; população recorrente recebe um sufixo de sala e posição. Dessa forma
um mesmo arquétipo pode existir como vários guardas, ratos ou moradores sem
colapsar HP, combate e cadáveres em uma única entidade.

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
    entity_id: str | None = None,
) -> str | None:
    """Cria a entidade runtime do mob a partir do blueprint.

    Returns:
        ID concreto da instância ou None se ela já existe e force=False.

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
    entity_id = entity_id or str(vnum)

    # Se já existe e tem Health, não duplica
    if not force and component.has(tag_store, entity_id, "Health"):
        return None

    # Health
    max_hp = int(blueprint.get("max_hp", blueprint.get("health", 10)))
    component.attach(
        tag_store, entity_id,
        Component(name="Health", tags={"hp": max_hp, "max_hp": max_hp, "regen": 0}),
    )

    # Weapon
    weapon = blueprint.get("weapon", {})
    if weapon:
        component.attach(
            tag_store, entity_id,
            Component(name="Weapon", tags={
                "damage_dice": str(weapon.get("damage_dice", "1d4")),
                "damage_type": str(weapon.get("damage_type", "blunt")),
                "speed": int(weapon.get("speed", 5)),
            }),
        )

    # Defense
    armor = int(blueprint.get("armor_class", 0))
    component.attach(
        tag_store, entity_id,
        Component(name="Defense", tags={"armor_class": armor}),
    )

    # Soul
    from engines.izanami.soul import bind_soul
    bind_soul(tag_store, entity_id)

    # Position — vem do PARÂMETRO, não do blueprint
    if room:
        position.set_position(tag_store, entity_id, room, tick=tick)

    # Mob metadata
    component.attach(
        tag_store, entity_id,
        Component(name="Mob", tags={
            "vnum": str(vnum),
            "instance_id": entity_id,
            "is_alive": True,
            "xp_reward": int(blueprint.get("xp_reward", blueprint.get("xp", 0))),
            "gold_drop": int(blueprint.get("gold_drop", 0)),
            "is_hostile": bool(blueprint.get("is_hostile", True)),
            "civic_role": ",".join(str(role) for role in blueprint.get("civic_role", [])),
            "agenda": json.dumps(blueprint.get("agenda", {}), ensure_ascii=False, sort_keys=True),
            "home_room": str(blueprint.get("home_room", room)),
            "soul_behavior": str(blueprint.get("soul_behavior", "")),
        }),
    )

    # Saque é declarado no blueprint e fica no inventário físico da instância.
    # Izanami transportará o mesmo conteúdo para o cadáver ao receber `death`.
    corpse_loot = blueprint.get("corpse_loot", [])
    if isinstance(corpse_loot, list) and corpse_loot:
        from yggdrasil.inventory import Inventory

        Inventory.init(tag_store, entity_id)
        for entry in corpse_loot:
            if not isinstance(entry, dict):
                continue
            loot_vnum = str(entry.get("vnum", ""))
            quantity = max(1, int(entry.get("qty", 1) or 1))
            if loot_vnum:
                Inventory.add_item(
                    tag_store, entity_id, loot_vnum, quantity,
                    is_stackable=bool(entry.get("stackable", True)),
                )

    # Artesãos usam exatamente os mesmos componentes de personagem que os
    # jogadores: inventário, nível e perícias. O blueprint apenas declara suas
    # capacidades; a produção continua no pipeline canônico de Angra.
    artisan = blueprint.get("artisan", {})
    if isinstance(artisan, dict) and artisan:
        from yggdrasil.character import init_character
        from yggdrasil.inventory import Inventory
        from yggdrasil.skills import init_skills

        init_character(tag_store, entity_id)
        init_skills(tag_store, entity_id)
        Inventory.init(tag_store, entity_id)
        character = component.get(tag_store, entity_id, "Character")
        if character is not None:
            character.tags["level"] = max(1, int(artisan.get("level", 1)))
            component.attach(tag_store, entity_id, character)
        skills = component.get(tag_store, entity_id, "Skills")
        if skills is not None:
            for skill_name, skill_level in dict(artisan.get("skills", {})).items():
                skills.tags[str(skill_name)] = max(0, int(skill_level))
            component.attach(tag_store, entity_id, skills)

    log.info("spawn: mob %s (%s) em %s (HP=%d)", vnum, entity_id, room or "<nowhere>", max_hp)
    return entity_id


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


def mob_instances_in_room(tag_store: TagStore, room: str, blueprint_vnum: str | None = None) -> list[str]:
    """Lista as instâncias de mob presentes em uma sala, ordenadas por id."""
    result: list[str] = []
    for entity_id in tag_store.entities():
        mob = component.get(tag_store, entity_id, "Mob")
        if mob is None or position.get_position(tag_store, entity_id) != room:
            continue
        if blueprint_vnum is not None and str(mob.get("vnum", "")) != blueprint_vnum:
            continue
        result.append(entity_id)
    return sorted(result)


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

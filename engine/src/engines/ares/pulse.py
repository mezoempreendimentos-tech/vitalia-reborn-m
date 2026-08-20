"""Pulse de combate — a "dança" que roda a cada TICK.

Modelo v0.2 (refatorado):
    - 1 round por tick (sem cooldown, sem attack_speed)
    - Dano SIMULTÂNEO: atacante e defensor batem ao mesmo tempo
      (calcula tudo primeiro, aplica no final — evita o defensor morrer
       antes de revidar)
    - Fim do combate: morte, flee (sai do combate via detach Combat),
      surrender (idem). Implementado fora do pulse (comandos).

O round_interval e attack_speed foram aposentados — combate é uma
"instância persistente" que persiste até o player explicitamente
sair (flee/surrender), o target morrer, ou o player morrer.
"""
from __future__ import annotations

import random
from datetime import datetime, timezone
from typing import Any

from yggdrasil import component
from yggdrasil.component import Component
from yggdrasil.tag_store import TagStore

from .damage import STATE_STUNNED, calculate_damage
from .state import tick_states
from .target import in_range


def _hp(tag_store: TagStore, entity_id: str) -> int:
    health = component.get(tag_store, entity_id, "Health")
    if health is None:
        return 0
    return int(health.get("hp", 0))


def set_hp(tag_store: TagStore, entity_id: str, hp: int) -> None:
    """Atualiza só o HP dentro do componente Health (preserva max_hp, regen)."""
    health = component.get(tag_store, entity_id, "Health")
    if health is None:
        return
    component.attach(
        tag_store,
        entity_id,
        Component(name="Health", tags={**health.tags, "hp": hp}),
    )


def _regen(tag_store: TagStore, entity_id: str, amount: int) -> None:
    """Regenera HP até max_hp. No-op se já no máximo."""
    health = component.get(tag_store, entity_id, "Health")
    if health is None:
        return
    hp = int(health.get("hp", 0))
    max_hp = int(health.get("max_hp", 0))
    if max_hp <= 0 or hp >= max_hp:
        return
    new_hp = min(max_hp, hp + amount)
    component.attach(
        tag_store,
        entity_id,
        Component(name="Health", tags={**health.tags, "hp": new_hp}),
    )


def get_active_combatants(tag_store: TagStore) -> list[str]:
    """Retorna os entity_ids com Combat(in_combat=True)."""
    out: list[str] = []
    for entity_id in tag_store.entities():
        if not tag_store.has(entity_id, "component.Combat.in_combat"):
            continue
        combat = component.get(tag_store, entity_id, "Combat")
        if combat is not None and combat.get("in_combat"):
            out.append(entity_id)
    return out


def _state_change_event(
    entity_id: str, state: str, value: bool, tick: int
) -> dict[str, Any]:
    return {
        "type": "state_change",
        "source": "ares",
        "target": entity_id,
        "tick": tick,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "priority": "low",
        "payload": {"state": state, "value": value},
    }


def combat_pulse(
    tag_store: TagStore,
    tick_number: int,
    *,
    regen_per_tick: int = 1,
) -> list[dict[str, Any]]:
    """Roda UM round de combate a cada tick (a "dança").

    Modelo simultâneo:
        1. Coleta todos os combatentes ativos (Combat.in_combat=True)
        2. Para cada combatente, calcula o dano contra seu alvo (sem aplicar)
        3. Acumula dano por alvo
        4. Aplica dano acumulado a cada alvo
        5. Emite damage events
        6. Detecta mortes → emite death, detach Combat dos pares
        7. Tick down estados (stunned, prone, etc) — apenas para quem ainda está em combate

    Fim do combate (morte/flee/surrender):
        - morte: detach Combat dos pares, emite death
        - flee/surrender: comando externo faz `component.detach("Combat")` do entity

    Args:
        tag_store: store de tags.
        tick_number: tick atual.
        regen_per_tick: HP regenerado por tick (fora de combate).
    """
    emitted: list[dict[str, Any]] = []
    combatants = get_active_combatants(tag_store)
    fighting_set = set(combatants)
    now_iso = datetime.now(timezone.utc).isoformat()

    # 1. Regen fora de combate
    for entity_id in tag_store.entities():
        if entity_id in fighting_set:
            continue
        if not component.has(tag_store, entity_id, "Health"):
            continue
        if component.has(tag_store, entity_id, "Ghost"):
            continue
        mob_comp = component.get(tag_store, entity_id, "Mob")
        if mob_comp is not None and not bool(mob_comp.get("is_alive", True)):
            continue
        health = component.get(tag_store, entity_id, "Health")
        entity_regen = int(health.get("regen", regen_per_tick)) if health is not None else regen_per_tick
        if entity_regen > 0:
            _regen(tag_store, entity_id, entity_regen)

    if not combatants:
        return emitted

    # 2. Calcula dano de cada combatente (sem aplicar)
    # pending_damage conserva a telemetria de cada camada de mitigação.
    pending_damage: dict[str, dict[str, Any]] = {}
    for attacker_id in combatants:
        combat = component.get(tag_store, attacker_id, "Combat")
        if combat is None or not combat.get("in_combat"):
            continue
        target_id = combat.get("target_id")
        if not target_id:
            component.detach(tag_store, attacker_id, "Combat")
            continue
        if not component.has(tag_store, target_id, "Health"):
            # Target sumiu (morto, despawned) — fim de combate
            component.detach(tag_store, attacker_id, "Combat")
            continue
        if not in_range(tag_store, attacker_id, target_id):
            # Fora de range — fica em combate mas não bate
            continue
        # Atacante stunned? Pula (mas continua em combate)
        if tag_store.has(attacker_id, f"component.States.{STATE_STUNNED}"):
            continue
        damage = calculate_damage(tag_store, attacker_id, target_id)
        prev = pending_damage.get(target_id)
        if prev is None:
            pending_damage[target_id] = {
                "attacker": attacker_id,
                "amount": damage["amount"],
                "raw": damage["raw"],
                "damage_type": damage["damage_type"],
                "armor_absorbed": damage["armor_absorbed"],
                "resistance_absorbed": damage["resistance_absorbed"],
                "shield_absorbed": damage["shield_absorbed"],
            }
        else:
            # Múltiplos atacantes no mesmo alvo (raro na v0.1, mas pode acontecer
            # com 2 players atacando 1 mob). Soma dano.
            prev["amount"] += damage["amount"]
            prev["raw"] += damage["raw"]
            prev["armor_absorbed"] += damage["armor_absorbed"]
            prev["resistance_absorbed"] += damage["resistance_absorbed"]
            prev["shield_absorbed"] += damage["shield_absorbed"]

    # 3. Aplica dano acumulado e emite events
    dead: list[str] = []
    for target_id, dmg in pending_damage.items():
        current_hp = _hp(tag_store, target_id)
        new_hp = max(0, current_hp - dmg["amount"])
        set_hp(tag_store, target_id, new_hp)
        emitted.append({
            "type": "damage",
            "source": "ares",
            "target": target_id,
            "tick": tick_number,
            "timestamp": now_iso,
            "priority": "normal",
            "payload": {
                "attacker": dmg["attacker"],
                "defender": target_id,
                "amount": dmg["amount"],
                "damage_type": dmg["damage_type"],
                "raw": dmg["raw"],
                "armor_absorbed": dmg["armor_absorbed"],
                "resistance_absorbed": dmg["resistance_absorbed"],
                "shield_absorbed": dmg["shield_absorbed"],
                "new_hp": new_hp,
            },
        })
        if new_hp <= 0:
            dead.append(target_id)

    # 4. Tick down estados pra quem ainda tá em combate
    for attacker_id in combatants:
        for expired in tick_states(tag_store, attacker_id):
            emitted.append(_state_change_event(attacker_id, expired, False, tick_number))

    # 5. Mortes: emite death, detach Combat dos pares
    for entity_id in dead:
        # Acha o killer (último attacker no pending_damage pra esse target)
        killer = pending_damage[entity_id]["attacker"]
        from yggdrasil import position as position_mod
        emitted.append({
            "type": "death",
            "source": "ares",
            "target": entity_id,
            "tick": tick_number,
            "timestamp": now_iso,
            "priority": "high",
            "payload": {
                "entity": entity_id,
                "killer": killer,
                "death_room": position_mod.get_position(tag_store, entity_id) or "",
            },
        })
        # Fim de combate do morto e do killer
        component.detach(tag_store, entity_id, "Combat")
        if component.has(tag_store, killer, "Combat"):
            component.detach(tag_store, killer, "Combat")

    return emitted


def enter_combat(tag_store: TagStore, attacker_id: str, defender_id: str, tick: int) -> bool:
    """Helper usado pelo handler de comando 'atacar': marca ambos como combatentes.

    Idempotente: se já estão em combate entre si, no-op.
    Retorna True se o combate foi (re)iniciado, False se já estava ativo.
    """
    if not component.has(tag_store, attacker_id, "Health"):
        return False
    if not component.has(tag_store, defender_id, "Health"):
        return False
    existing = component.get(tag_store, attacker_id, "Combat")
    if existing is not None and existing.get("in_combat") and existing.get("target_id") == defender_id:
        return False
    component.attach(
        tag_store, attacker_id,
        Component(name="Combat", tags={
            "in_combat": True,
            "target_id": defender_id,
            "entered_at": tick,
        }),
    )
    component.attach(
        tag_store, defender_id,
        Component(name="Combat", tags={
            "in_combat": True,
            "target_id": attacker_id,
            "entered_at": tick,
        }),
    )
    return True


def leave_combat(tag_store: TagStore, entity_id: str) -> str | None:
    """Sai do combate (flee/surrender). Retorna o entity_id do ex-oponente, ou None."""
    combat = component.get(tag_store, entity_id, "Combat")
    if combat is None or not combat.get("in_combat"):
        return None
    opponent = combat.get("target_id")
    component.detach(tag_store, entity_id, "Combat")
    if opponent and component.has(tag_store, opponent, "Combat"):
        # Oponente também sai (não tem mais alvo)
        component.detach(tag_store, opponent, "Combat")
    return opponent


def flee_chance(tag_store: TagStore, entity_id: str) -> bool:
    """50% chance de fugir com sucesso. V0.1: chance fixa, sem modifiers.

    V0.2+: baseada em DEX vs mob, estado (prone reduz chance), etc.
    """
    return random.random() < 0.5

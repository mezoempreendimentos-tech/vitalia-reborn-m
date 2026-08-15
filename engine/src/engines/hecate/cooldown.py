"""Cooldown system — global min + per-spell ticks.

Slice 1 implementa o suficiente pra não dar spam:
    - global_min: mínimo de ticks entre qualquer cast (default 1)
    - per-spell: max(1, cost // 15) ticks (calculado em compute_cooldown)

Estado armazenado em tags por-player:
    component.Cooldown.last_cast_tick   int
    component.Cooldown.last_spell_key   str  ("cast.ignis.target")

API:
    can_cast(tag_store, entity_id, tick, spell_key, cooldown_ticks) -> bool
    mark_cast(tag_store, entity_id, tick, spell_key) -> None
    ticks_until_ready(tag_store, entity_id, tick) -> int
"""
from __future__ import annotations

import logging

from yggdrasil import component
from yggdrasil.component import Component
from yggdrasil.tag_store import TagStore

log = logging.getLogger("yggdrasil.engines.hecate.cooldown")


def _cooldown_comp(tag_store: TagStore, entity_id: str):
    return component.get(tag_store, entity_id, "Cooldown")


def can_cast(
    tag_store: TagStore,
    entity_id: str,
    tick: int,
    spell_key: str,
    cooldown_ticks: int,
    global_min: int = 1,
) -> bool:
    """Verifica se o caster PODE conjurar `spell_key` nesse tick.

    Regras (Fase 1):
        - last_cast_tick + global_min > tick → bloqueado
        - last_cast_tick + cooldown_ticks > tick → bloqueado
    """
    cd = _cooldown_comp(tag_store, entity_id)
    if cd is None:
        return True  # sem histórico = pode
    last_cast = int(cd.get("last_cast_tick", -9999))
    if tick - last_cast < global_min:
        return False
    if tick - last_cast < cooldown_ticks:
        return False
    return True


def mark_cast(
    tag_store: TagStore,
    entity_id: str,
    tick: int,
    spell_key: str,
    cooldown_ticks: int = 0,
) -> None:
    """Marca o cast no component Cooldown.

    Args:
        cooldown_ticks: ticks de cooldown específico do spell (vai pra
            `last_cooldown_ticks`, usado por `ticks_until_ready`).
    """
    component.attach(
        tag_store,
        entity_id,
        Component(
            name="Cooldown",
            tags={
                "last_cast_tick": int(tick),
                "last_spell_key": str(spell_key),
                "last_cooldown_ticks": int(cooldown_ticks),
            },
        ),
    )


def ticks_until_ready(
    tag_store: TagStore,
    entity_id: str,
    tick: int,
    global_min: int = 1,
) -> int:
    """Retorna quantos ticks até o caster poder conjurar de novo (0 = pronto).

    Considera ambos `global_min` e o `cooldown_ticks` do último spell
    (pega de Cooldown.last_cooldown_ticks — armazenado em mark_cast).
    """
    cd = _cooldown_comp(tag_store, entity_id)
    if cd is None:
        return 0
    last_cast = int(cd.get("last_cast_tick", -9999))
    elapsed = tick - last_cast
    # Tempo mínimo entre casts (global) E cooldown específico do spell
    last_cd = int(cd.get("last_cooldown_ticks", 0))
    needed = max(global_min, last_cd)
    if elapsed >= needed:
        return 0
    return needed - elapsed

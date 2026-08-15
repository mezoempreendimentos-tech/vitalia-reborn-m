"""Mana component — pool de MP, regen, spend.

Modelo: MP regenera X/tick × position_mod (v0.2 flat, v0.3+ × class × WIS).
MP é armazenado em `component.Mana` no tag_store.

    component.Mana.mp           int (atual)
    component.Mana.max_mp       int (cap)
    component.Mana.base_regen   int (default 2/tick)
    component.Mana.last_regen_tick int (último tick regado, pra idempotência)

API:
    init_mana(tag_store, entity_id, max_mp, base_regen) → None
    has_mana(tag_store, entity_id) → bool
    get_mp(tag_store, entity_id) → int
    get_max_mp(tag_store, entity_id) → int
    spend_mp(tag_store, entity_id, amount) → bool (True se sucesso, False se MP insuficiente)
    restore_mp(tag_store, entity_id, amount) → int (mp atual após restore)
    tick_regen(tag_store, entity_id, tick_number, position="standing") → int (regenerado nesse tick)

Convenções: MP não tem cap "soft" — se restore passar do max, clamp ao max.
"""
from __future__ import annotations

import logging

from yggdrasil import component
from yggdrasil.component import Component
from yggdrasil.tag_store import TagStore

log = logging.getLogger("yggdrasil.engines.hecate.mana")


def init_mana(
    tag_store: TagStore,
    entity_id: str,
    max_mp: int = 100,
    base_regen: int = 2,
) -> None:
    """Anexa o component Mana com defaults."""
    component.attach(
        tag_store,
        entity_id,
        Component(
            name="Mana",
            tags={
                "mp": int(max_mp),
                "max_mp": int(max_mp),
                "base_regen": int(base_regen),
                "last_regen_tick": -1,
            },
        ),
    )


def has_mana(tag_store: TagStore, entity_id: str) -> bool:
    return component.has(tag_store, entity_id, "Mana")


def get_mp(tag_store: TagStore, entity_id: str) -> int:
    """MP atual, ou 0 se não tem component Mana."""
    mana = component.get(tag_store, entity_id, "Mana")
    if mana is None:
        return 0
    return int(mana.get("mp", 0))


def get_max_mp(tag_store: TagStore, entity_id: str) -> int:
    mana = component.get(tag_store, entity_id, "Mana")
    if mana is None:
        return 0
    return int(mana.get("max_mp", 0))


def spend_mp(tag_store: TagStore, entity_id: str, amount: int) -> bool:
    """Gasta `amount` de MP. False se MP insuficiente (não altera state)."""
    if amount <= 0:
        return True
    mana = component.get(tag_store, entity_id, "Mana")
    if mana is None:
        return False
    current = int(mana.get("mp", 0))
    if current < amount:
        return False
    new_mp = current - int(amount)
    component.attach(
        tag_store,
        entity_id,
        Component(name="Mana", tags={"mp": new_mp}),
    )
    return True


def restore_mp(tag_store: TagStore, entity_id: str, amount: int) -> int:
    """Restaura `amount` de MP (clamp ao max). Retorna MP atual."""
    if amount <= 0:
        return get_mp(tag_store, entity_id)
    mana = component.get(tag_store, entity_id, "Mana")
    if mana is None:
        return 0
    current = int(mana.get("mp", 0))
    max_mp = int(mana.get("max_mp", 100))
    new_mp = min(max_mp, current + int(amount))
    component.attach(
        tag_store,
        entity_id,
        Component(name="Mana", tags={"mp": new_mp}),
    )
    return new_mp


def tick_regen(
    tag_store: TagStore,
    entity_id: str,
    tick_number: int,
    position: str = "standing",
    position_mod: dict[str, float] | None = None,
) -> int:
    """Regenera MP pra esse tick. Idempotente (checa last_regen_tick).

    Returns: MP regenerado nesse tick (0 se não regenerou).
    """
    if position_mod is None:
        position_mod = {
            "standing": 1.0,
            "sitting": 1.25,
            "resting": 1.5,
            "sleeping": 2.0,
        }
    mana = component.get(tag_store, entity_id, "Mana")
    if mana is None:
        return 0
    last = int(mana.get("last_regen_tick", -1))
    if last == tick_number:
        return 0  # já regenou nesse tick
    base = int(mana.get("base_regen", 2))
    mod = float(position_mod.get(position, 1.0))
    amount = int(base * mod)
    if amount <= 0:
        return 0
    # v0.3+: multiplicar por class × WIS aqui.
    new_mp = restore_mp(tag_store, entity_id, amount)
    component.attach(
        tag_store,
        entity_id,
        Component(name="Mana", tags={"last_regen_tick": int(tick_number)}),
    )
    return new_mp - int(mana.get("mp", 0))

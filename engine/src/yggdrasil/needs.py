"""Needs — sede, fome, e outras necessidades vitais do char.

Padrão de tag (component.Needs):
    thirst: int               0-100, 100 = sem sede, 0 = morrendo
    hunger: int               0-100, idem
    max_thirst: int           default 100
    max_hunger: int           default 100
    thirst_decay: int         quanto decai por tick (default 1)
    hunger_decay: int         quanto decai por tick (default 1)
    hunger_pause_ticks: int   bonus de cozinhado: # de ticks sem fome decair

Valores menores = pior. Beber/either aumenta (volta a 100).
"""
from __future__ import annotations

from yggdrasil import component
from yggdrasil.component import Component
from yggdrasil.tag_store import TagStore


def init_needs(tag_store: TagStore, entity_id: str) -> None:
    """Cria o componente Needs com defaults (100/100 = sem sede, sem fome)."""
    component.attach(
        tag_store,
        entity_id,
        Component(
            name="Needs",
            tags={
                "thirst": 100,
                "hunger": 100,
                "max_thirst": 100,
                "max_hunger": 100,
                "thirst_decay": 1,
                "hunger_decay": 1,
                "hunger_pause_ticks": 0,
            },
        ),
    )


def has_needs(tag_store: TagStore, entity_id: str) -> bool:
    return component.get(tag_store, entity_id, "Needs") is not None


def get_thirst(tag_store: TagStore, entity_id: str) -> int:
    """Retorna o thirst atual (0-100) ou 100 se o player não tem componente Needs."""
    needs = component.get(tag_store, entity_id, "Needs")
    if needs is None:
        return 100
    return int(needs.get("thirst", 100))


def get_hunger(tag_store: TagStore, entity_id: str) -> int:
    """Retorna o hunger atual (0-100) ou 100 se o player não tem componente Needs."""
    needs = component.get(tag_store, entity_id, "Needs")
    if needs is None:
        return 100
    return int(needs.get("hunger", 100))


def get_hunger_pause_ticks(tag_store: TagStore, entity_id: str) -> int:
    """Retorna quantos ticks de pause ainda restam. 0 = fome vai decair normalmente."""
    needs = component.get(tag_store, entity_id, "Needs")
    if needs is None:
        return 0
    return int(needs.get("hunger_pause_ticks", 0))


def drink(tag_store: TagStore, entity_id: str, amount: int = 30) -> int:
    """Incrementa thirst (cap em max_thirst). Retorna o novo valor."""
    needs = component.get(tag_store, entity_id, "Needs")
    if needs is None:
        init_needs(tag_store, entity_id)
        needs = component.get(tag_store, entity_id, "Needs")
    if needs is None:
        return 100
    thirst = int(needs.get("thirst", 0))
    max_thirst = int(needs.get("max_thirst", 100))
    new_thirst = min(max_thirst, thirst + amount)
    component.attach(
        tag_store,
        entity_id,
        Component(name="Needs", tags={**needs.tags, "thirst": new_thirst}),
    )
    return new_thirst


def eat(tag_store: TagStore, entity_id: str, amount: int = 30) -> int:
    """Incrementa hunger (cap em max_hunger). Retorna o novo valor."""
    needs = component.get(tag_store, entity_id, "Needs")
    if needs is None:
        init_needs(tag_store, entity_id)
        needs = component.get(tag_store, entity_id, "Needs")
    if needs is None:
        return 100
    hunger = int(needs.get("hunger", 0))
    max_hunger = int(needs.get("max_hunger", 100))
    new_hunger = min(max_hunger, hunger + amount)
    component.attach(
        tag_store,
        entity_id,
        Component(name="Needs", tags={**needs.tags, "hunger": new_hunger}),
    )
    return new_hunger


def set_hunger_pause(tag_store: TagStore, entity_id: str, ticks: int) -> None:
    """Define quantos ticks de pause de fome. Sobrescreve (não acumula) o valor anterior.

    Se `ticks` for 0 ou negativo, zera o pause.
    """
    needs = component.get(tag_store, entity_id, "Needs")
    if needs is None:
        init_needs(tag_store, entity_id)
        needs = component.get(tag_store, entity_id, "Needs")
    if needs is None:
        return
    new_pause = max(0, int(ticks))
    component.attach(
        tag_store,
        entity_id,
        Component(name="Needs", tags={**needs.tags, "hunger_pause_ticks": new_pause}),
    )


def tick_needs(tag_store: TagStore, entity_id: str) -> None:
    """Decrementa thirst e hunger. Chamado em cada tick.

    Se `hunger_pause_ticks > 0`, fome NÃO decai (apenas decrementa o counter).
    """
    needs = component.get(tag_store, entity_id, "Needs")
    if needs is None:
        return
    thirst = max(0, int(needs.get("thirst", 100)) - int(needs.get("thirst_decay", 1)))
    pause = int(needs.get("hunger_pause_ticks", 0))
    if pause > 0:
        # Fome fica intacta, só decrementa o counter
        hunger = int(needs.get("hunger", 100))
        pause -= 1
    else:
        hunger = max(0, int(needs.get("hunger", 100)) - int(needs.get("hunger_decay", 1)))
    component.attach(
        tag_store,
        entity_id,
        Component(
            name="Needs",
            tags={**needs.tags, "thirst": thirst, "hunger": hunger, "hunger_pause_ticks": pause},
        ),
    )

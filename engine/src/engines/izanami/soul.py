"""Vinculo alma ↔ entidade.

Padrão de tags (component.Soul):
    bound: bool         — sempre True se a entidade tem uma alma atrelada
    extracted: bool     — True após a morte, antes da ressurreição
    extracted_at: int   — tick em que a alma foi extraída
    released: bool      — True se a alma foi liberada (ressureição, dissolução)

A "alma" aqui é só um marcador — não é uma entidade separada nem um
objeto colecionável. A alma é o que permite o ghost state e a futura
ressurreição.

v0.2+ (Athena): alma carrega peso kármico (judge/weight_heart).
"""
from __future__ import annotations

from yggdrasil import component
from yggdrasil.component import Component
from yggdrasil.tag_store import TagStore


def bind_soul(tag_store: TagStore, entity_id: str) -> None:
    """Cria a alma de uma entidade (no nascimento)."""
    component.attach(
        tag_store,
        entity_id,
        Component(
            name="Soul",
            tags={"bound": True, "extracted": False, "released": False},
        ),
    )


def extract_soul(tag_store: TagStore, entity_id: str, tick: int) -> None:
    """Extrai a alma (na morte). Sobrescreve extracted/released."""
    component.attach(
        tag_store,
        entity_id,
        Component(
            name="Soul",
            tags={
                "bound": True,
                "extracted": True,
                "released": False,
                "extracted_at": tick,
            },
        ),
    )


def release_soul(tag_store: TagStore, entity_id: str) -> None:
    """Libera a alma (na ressurreição). Volta a estado 'vivo'."""
    component.attach(
        tag_store,
        entity_id,
        Component(
            name="Soul",
            tags={"bound": True, "extracted": False, "released": True},
        ),
    )


def has_soul(tag_store: TagStore, entity_id: str) -> bool:
    return component.get(tag_store, entity_id, "Soul") is not None


def is_extracted(tag_store: TagStore, entity_id: str) -> bool:
    """True se a soul foi extraída por um mob killer (esperando resurrection)."""
    soul = component.get(tag_store, entity_id, "Soul")
    if soul is None:
        return False
    return bool(soul.get("extracted", False))


def is_released(tag_store: TagStore, entity_id: str) -> bool:
    """True se a soul foi liberada (mob resurrected, soul voltou ao corpo)."""
    soul = component.get(tag_store, entity_id, "Soul")
    if soul is None:
        return False
    return bool(soul.get("released", False))

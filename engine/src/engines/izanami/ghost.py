"""Ghost state — entidade morta-jogador.

Quando uma entidade morre e tem Soul(extracted=True), ela entra em
ghost state. O ghost:
    - tem um timer (expires_at)
    - não pode atacar (vai ser implementado em v0.2+ via state.silenced)
    - pode falar/ouvir
    - ao expirar, ou é ressuscitado (auto) ou vira "morto permanente"

Padrão de tags (component.Ghost):
    is_ghost: bool
    expires_at: int (tick absoluto)
    original_entity: str (sempre = entity_id)
    entered_at: int
"""
from __future__ import annotations

from yggdrasil import component
from yggdrasil.component import Component
from yggdrasil.tag_store import TagStore


def enter_ghost_state(
    tag_store: TagStore, entity_id: str, *, tick: int, duration: int
) -> None:
    """Coloca a entidade em ghost state por `duration` ticks."""
    component.attach(
        tag_store,
        entity_id,
        Component(
            name="Ghost",
            tags={
                "is_ghost": True,
                "expires_at": tick + duration,
                "entered_at": tick,
                "original_entity": entity_id,
            },
        ),
    )


def exit_ghost_state(tag_store: TagStore, entity_id: str) -> None:
    """Remove o ghost state."""
    component.detach(tag_store, entity_id, "Ghost")


def is_ghost(tag_store: TagStore, entity_id: str) -> bool:
    """True se o mob/player está em estado de ghost (morto mas não esquecido)."""
    ghost = component.get(tag_store, entity_id, "Ghost")
    if ghost is None:
        return False
    return bool(ghost.get("is_ghost", False))


def get_ghost_expires_at(tag_store: TagStore, entity_id: str) -> int:
    """Retorna o tick em que o ghost expira, ou None se não há ghost."""
    ghost = component.get(tag_store, entity_id, "Ghost")
    if ghost is None:
        return 0
    return int(ghost.get("expires_at", 0))


def get_expired_ghosts(tag_store: TagStore, tick: int) -> list[str]:
    """Retorna os entity_ids de ghosts que expiraram neste tick."""
    out: list[str] = []
    for entity_id in tag_store.entities():
        ghost = component.get(tag_store, entity_id, "Ghost")
        if ghost is None or not ghost.get("is_ghost"):
            continue
        if int(ghost.get("expires_at", 0)) <= tick:
            out.append(entity_id)
    return out

"""Position component — onde a entidade está no mundo.

v0.1: a única coisa que guardamos é a room_vnum. Componentes Position
servem tanto pra player quanto pra mob — qualquer um pode ter.

Padrão de tag (component.Position):
    room: str (VNUM da sala)
    entered_at: int (tick em que entrou)
"""
from __future__ import annotations

from yggdrasil import component
from yggdrasil.component import Component
from yggdrasil.tag_store import TagStore


def set_position(tag_store: TagStore, entity_id: str, room_vnum: str, tick: int = 0) -> None:
    """Define a posição (room) atual de uma entidade."""
    component.attach(
        tag_store,
        entity_id,
        Component(name="Position", tags={"room": room_vnum, "entered_at": tick}),
    )


def get_position(tag_store: TagStore, entity_id: str) -> str | None:
    """Retorna a room_vnum da entidade, ou None se não tem Position."""
    pos = component.get(tag_store, entity_id, "Position")
    if pos is None:
        return None
    room = pos.get("room")
    return str(room) if room else None


def has_position(tag_store: TagStore, entity_id: str) -> bool:
    return component.has(tag_store, entity_id, "Position")

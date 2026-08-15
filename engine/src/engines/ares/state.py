"""Estados de combate (stunned, prone, silenced, bleeding).

Cada estado tem:
- duração em ticks (no tag `component.States.<state>_ticks`)
- presença (no tag `component.States.<state>` como sentinel True)

Padrão de tag:
    component.States.stunned = True
    component.States.stunned_ticks = 5

Isso permite query rápida (`has_state`) sem precisar carregar o componente inteiro.
"""
from __future__ import annotations

from dataclasses import dataclass

from yggdrasil.tag_store import TagStore

# Importamos os nomes canônicos de damage.py pra evitar drift.
from .damage import (
    ALL_STATES,
    STATE_BLEEDING,
    STATE_PRONE,
    STATE_SILENCED,
    STATE_STUNNED,
)


@dataclass(frozen=True)
class StateSpec:
    """Especificação de quanto um estado dura por default."""
    name: str
    default_duration: int


DEFAULT_STATE_DURATIONS: dict[str, int] = {
    STATE_STUNNED: 3,
    STATE_PRONE: 2,
    STATE_SILENCED: 4,
    STATE_BLEEDING: 5,
}


def _key(state: str) -> str:
    return f"component.States.{state}"


def _ticks_key(state: str) -> str:
    return f"component.States.{state}_ticks"


def apply_state(
    tag_store: TagStore,
    entity_id: str,
    state: str,
    duration: int | None = None,
) -> None:
    """Aplica um estado. Se já existir, pega o max entre duração atual e nova (Vitalia affect_join)."""
    if state not in ALL_STATES:
        raise ValueError(f"estado desconhecido: {state!r}")
    if duration is None:
        duration = DEFAULT_STATE_DURATIONS[state]
    if duration < 1:
        raise ValueError(f"duração do estado deve ser >= 1, recebi {duration}")

    current = tag_store.get(entity_id, _ticks_key(state), 0)
    tag_store.set(entity_id, _key(state), True)
    tag_store.set(entity_id, _ticks_key(state), max(current, duration))


def remove_state(tag_store: TagStore, entity_id: str, state: str) -> None:
    """Remove um estado completamente."""
    tag_store.delete(entity_id, _key(state))
    tag_store.delete(entity_id, _ticks_key(state))


def has_state(tag_store: TagStore, entity_id: str, state: str) -> bool:
    """True se o estado está ativo."""
    return tag_store.has(entity_id, _key(state))


def get_state_ticks(tag_store: TagStore, entity_id: str, state: str) -> int:
    """Retorna quantos ticks faltam pro estado expirar."""
    return int(tag_store.get(entity_id, _ticks_key(state), 0))


def tick_states(tag_store: TagStore, entity_id: str) -> list[str]:
    """Decrementa a duração de cada estado. Retorna os estados que expiraram.

    Side effect: atualiza tags. Quem chama decide o que fazer com os expirados
    (ex: emitir state_change com value=False).
    """
    expired: list[str] = []
    for state in ALL_STATES:
        if not has_state(tag_store, entity_id, state):
            continue
        ticks = get_state_ticks(tag_store, entity_id, state)
        ticks -= 1
        if ticks <= 0:
            remove_state(tag_store, entity_id, state)
            expired.append(state)
        else:
            tag_store.set(entity_id, _ticks_key(state), ticks)
    return expired

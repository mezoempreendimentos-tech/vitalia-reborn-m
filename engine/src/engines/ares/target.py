"""Seleção e validação de alvos.

v0.1: stubs simples. O alvo é sempre passado via evento `attack` (payload
{attacker_id, defender_id}), então `select_target` raramente é chamado.
Validação de range também é deferida — assumimos que o atacante e defensor
estão no mesmo "espaço" (mesma room).

v0.2+: integrar com Jörð (range) e Athena (IA escolher alvo).
"""
from __future__ import annotations

from yggdrasil import component
from yggdrasil.tag_store import TagStore

from .damage import STATE_STUNNED


def select_target(
    tag_store: TagStore,
    attacker_id: str,
    candidates: list[str],
) -> str | None:
    """Escolhe o melhor alvo entre os candidatos.

    Critérios v0.1 (em ordem):
    1. Atacante stunned? → não pode escolher
    2. Preferir quem está em combate com o atacante (target_id)
    3. Senão, primeiro da lista

    Returns: entity_id ou None.
    """
    if not candidates:
        return None
    if tag_store.has(attacker_id, f"component.States.{STATE_STUNNED}"):
        return None

    combat = component.get(tag_store, attacker_id, "Combat")
    if combat is not None:
        current = combat.get("target_id")
        if current in candidates:
            return current

    return candidates[0]


def in_range(
    tag_store: TagStore,
    attacker_id: str,
    defender_id: str,
) -> bool:
    """True se atacante pode alcançar o defensor.

    v0.1: retorna True sempre (assume mesma room). v0.2+ vai checar
    componente Position, range da arma, line-of-sight, etc.
    """
    return True

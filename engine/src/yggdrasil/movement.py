"""Regras canônicas de deslocamento de entidades vivas.

O módulo mantém stamina fora dos handlers de comando para que ``go``,
``flee`` e futuras movimentações usem o mesmo contrato. Mobs não gastam a
stamina de jogadores; sua cadência é responsabilidade de Athena.
"""
from __future__ import annotations

import json
from typing import Any

from yggdrasil import component
from yggdrasil.component import Component
from yggdrasil.tag_store import TagStore


DEFAULT_MOVE_COST = 10


def available_stamina(tag_store: TagStore, entity_id: str) -> int | None:
    """Retorna stamina atual, ou ``None`` quando a entidade não a utiliza."""
    stamina = component.get(tag_store, entity_id, "Stamina")
    return int(stamina.get("stamina", 0)) if stamina is not None else None


def spend_stamina(tag_store: TagStore, entity_id: str, amount: int) -> tuple[bool, int, int]:
    """Debita stamina sem permitir valores negativos.

    Entidades sem componente de stamina (por exemplo, mobs) permanecem livres
    deste limite e retornam sucesso para não criar uma regra paralela de IA.
    """
    stamina = component.get(tag_store, entity_id, "Stamina")
    if stamina is None:
        return True, 0, 0
    cost = max(0, int(amount))
    current = max(0, int(stamina.get("stamina", 0)))
    maximum = max(1, int(stamina.get("max_stamina", 100)))
    if current < cost:
        return False, current, maximum
    stamina.tags["stamina"] = current - cost
    component.attach(tag_store, entity_id, stamina)
    return True, current - cost, maximum


def recover_stamina(tag_store: TagStore, entity_id: str) -> tuple[int, int] | None:
    """Recupera stamina em repouso, sem exceder o teto do componente."""
    stamina = component.get(tag_store, entity_id, "Stamina")
    if stamina is None:
        return None
    maximum = max(1, int(stamina.get("max_stamina", 100)))
    current = max(0, int(stamina.get("stamina", 0)))
    regen = max(0, int(stamina.get("regen", 1)))
    if current >= maximum or regen <= 0:
        return current, maximum
    stamina.tags["stamina"] = min(maximum, current + regen)
    component.attach(tag_store, entity_id, stamina)
    return int(stamina.tags["stamina"]), maximum


def movement_cost(destination: dict | None) -> int:
    """Lê o custo declarativo do destino, com custo seguro padrão."""
    if not isinstance(destination, dict):
        return DEFAULT_MOVE_COST
    return max(1, int(destination.get("movement_stamina_cost", DEFAULT_MOVE_COST)))


def traversal_modes(tag_store: TagStore, entity_id: str) -> set[str]:
    """Retorna os modos ativos de travessia sem supor que todo ator possa voar."""
    traversal = component.get(tag_store, entity_id, "Traversal")
    if traversal is None:
        return set()
    raw = traversal.get("active", "")
    try:
        return {str(mode).casefold() for mode in json.loads(raw or "[]")}
    except (TypeError, ValueError, json.JSONDecodeError):
        return set()


def set_traversal_mode(tag_store: TagStore, entity_id: str, mode: str, enabled: bool) -> set[str]:
    """Ativa ou desativa um modo de travessia no componente persistente do ator."""
    modes = traversal_modes(tag_store, entity_id)
    normalized = str(mode).casefold()
    if enabled:
        modes.add(normalized)
    else:
        modes.discard(normalized)
    traversal = component.get(tag_store, entity_id, "Traversal")
    if traversal is None:
        traversal = Component(name="Traversal", tags={})
    traversal.tags["active"] = json.dumps(sorted(modes), ensure_ascii=False)
    component.attach(tag_store, entity_id, traversal)
    return modes


def passage_status(
    tag_store: TagStore, entity_id: str, destination: dict[str, Any] | None,
) -> tuple[bool, str]:
    """Avalia os requisitos declarados do destino.

    O destino pode declarar ``travel_requirements`` com ``all_of`` e/ou
    ``any_of``. Os requisitos são modos de travessia: ``fly``, ``dive``,
    ``swim`` ou ``boat``. A regra evita flags narrativas nos comandos.
    """
    if not isinstance(destination, dict):
        return False, "O destino não pode ser alcançado agora."
    requirements = destination.get("travel_requirements", {})
    if not isinstance(requirements, dict):
        return True, ""
    modes = traversal_modes(tag_store, entity_id)
    all_of = {str(mode).casefold() for mode in requirements.get("all_of", [])}
    any_of = {str(mode).casefold() for mode in requirements.get("any_of", [])}
    missing = sorted(all_of - modes)
    if missing:
        return False, requirements.get("message", f"A passagem exige: {', '.join(missing)}.")
    if any_of and not (any_of & modes):
        return False, requirements.get("message", f"A passagem exige um destes meios: {', '.join(sorted(any_of))}.")
    return True, ""


__all__ = ["DEFAULT_MOVE_COST", "available_stamina", "movement_cost", "recover_stamina", "spend_stamina", "passage_status", "set_traversal_mode", "traversal_modes"]

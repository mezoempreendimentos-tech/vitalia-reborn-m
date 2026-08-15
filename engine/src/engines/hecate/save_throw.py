"""Save Throws — 5 tipos, d100 vs save.

Vitalia pattern (cap 18):
    save = saving_throws(class, type, level) + GET_SAVE(ch, type) + modifier
    d100 < save → save success (resist)
    d100 >= save → save fails (full effect)
    MAX(1, save) garante que save=0 nunca é auto-fail

Slice 4 simplification (v0.2):
    - 5 save types: para, rod, petri, breath, spell
    - base_save = target_level (placeholder; v0.3+ usa class × level table)
    - personal_save = 0 (v0.3+ adiciona gear/resist buffs)
    - target_level é lido do Health.hp / Mob.level / Character.level

API:
    SAVE_TYPES = ('para', 'rod', 'petri', 'breath', 'spell')
    saving_throw(target, save_type, modifier=0) -> bool
    compute_save(target, save_type, modifier=0) -> int
"""
from __future__ import annotations

import logging
import random
from typing import Any

log = logging.getLogger("yggdrasil.engines.hecate.save_throw")

# 5 tipos de save (D&D-like, simplificado)
SAVE_TYPES = ("para", "rod", "petri", "breath", "spell")


def _read_target_level(target: Any) -> int:
    """Lê o level do target. Suporta dict (mob blueprint), PlayerSession, ou component-based entity_id.

    Returns: level (default 1 se não achar).
    """
    # Caso 1: dict com campo "level"
    if isinstance(target, dict):
        return int(target.get("level", 1))
    # Caso 2: PlayerSession-like com ._tag_store
    if hasattr(target, "_tag_store") and hasattr(target, "entity_id"):
        return _read_level_from_tag_store(target._tag_store, target.entity_id)
    # Caso 3: entity_id (string)
    if isinstance(target, str):
        return _read_level_from_tag_store(None, target)
    return 1


def _read_level_from_tag_store(tag_store: Any, entity_id: str) -> int:
    """Lê level de Character.level ou Mob.level do tag_store."""
    if tag_store is None:
        return 1
    from yggdrasil import component as component_mod
    # Tenta Character primeiro (player)
    char = component_mod.get(tag_store, entity_id, "Character")
    if char is not None:
        return int(char.get("level", 1))
    # Tenta Mob
    mob = component_mod.get(tag_store, entity_id, "Mob")
    if mob is not None:
        return int(mob.get("level", 1))
    return 1


def compute_save(target: Any, save_type: str, modifier: int = 0) -> int:
    """Calcula o save do target.

    target pode ser:
        - dict com campo "level"
        - entity_id (string) — busca no tag_store (precisa do tag_store global ou injetar)
        - tuple (tag_store, entity_id)
    v0.2: save = target_level + modifier.
    v0.3+: save = base_save[class][level] + personal_save[save_type] + modifier.
    """
    if save_type not in SAVE_TYPES:
        log.warning("save_type inválido: %s", save_type)
        return 0
    level = _read_target_level(target)
    save = int(level) + int(modifier)
    return max(0, save)


def compute_save_with_tag_store(
    tag_store: Any,
    entity_id: str,
    save_type: str,
    modifier: int = 0,
) -> int:
    """Versão que aceita (tag_store, entity_id) explicitamente pra lookups."""
    if save_type not in SAVE_TYPES:
        log.warning("save_type inválido: %s", save_type)
        return 0
    level = _read_level_from_tag_store(tag_store, entity_id)
    save = int(level) + int(modifier)
    return max(0, save)


def saving_throw(
    target: Any,
    save_type: str,
    modifier: int = 0,
    rng: random.Random | None = None,
) -> bool:
    """Rola save throw. Retorna True se save SUCCESS (target resistiu).

    `rng` opcional pra tests determinísticos.
    """
    save = compute_save(target, save_type, modifier)
    roll = (rng or random).randint(1, 100)
    success = roll > save  # Vitalia: `MAX(1, save) < rand_number(0, 99)` → save success
    # Adaptação pra d100 1-100: roll > save → success
    log.debug(
        "save_throw: target=%s type=%s modifier=%d save=%d roll=%d success=%s",
        target, save_type, modifier, save, roll, success,
    )
    return success


def saving_throw_with_tag_store(
    tag_store: Any,
    entity_id: str,
    save_type: str,
    modifier: int = 0,
    rng: random.Random | None = None,
) -> bool:
    """Versão que aceita (tag_store, entity_id) explicitamente."""
    save = compute_save_with_tag_store(tag_store, entity_id, save_type, modifier)
    roll = (rng or random).randint(1, 100)
    success = roll > save
    log.debug(
        "save_throw: %s vs %s save=%d roll=%d success=%s",
        entity_id, save_type, save, roll, success,
    )
    return success


def apply_save_to_damage(damage: int, saved: bool) -> int:
    """Aplica save a um damage. save=True → halve."""
    if saved:
        return damage // 2
    return damage

"""Character — level, XP, remort do char.

Padrão:
    component.Character.level        = int (1-100, depois remort zera e soma +1 ao remort_count)
    component.Character.xp           = float (XP acumulado)
    component.Character.remort_count = int (quantas vezes já remortou)
    component.Character.ascension_points = int (ganho por remort, gasta em perks futuros)

XP de mob kill (do mob blueprint `xp_reward`) vai pro char XP.
"""
from __future__ import annotations

from typing import Any

from yggdrasil.tag_store import TagStore

CHAR_LEVEL_MAX = 100
XP_BASE = 80  # XP para level 1→2


def xp_required(level: int) -> int:
    """Curva suave no início e exponencial moderada após o nível 20."""
    normalized = max(1, int(level))
    return int(XP_BASE * normalized * (1.0 + normalized / 35.0))


def init_character(tag_store: TagStore, entity_id: str) -> None:
    """Inicializa o componente Character (level=1, xp=0, xp_to_next=100)."""
    from yggdrasil.component import Component
    from yggdrasil import component as component_mod

    component_mod.attach(
        tag_store, entity_id,
        Component(name="Character", tags={
            "level": 1,
            "xp": 0.0,
            "remort_count": 0,
            "ascension_points": 0,
        }),
    )


def _get(tag_store: TagStore, entity_id: str) -> dict[str, Any] | None:
    from yggdrasil import component as component_mod
    ch = component_mod.get(tag_store, entity_id, "Character")
    if ch is None:
        return None
    return dict(ch.tags)


def _save(tag_store: TagStore, entity_id: str, data: dict[str, Any]) -> None:
    from yggdrasil.component import Component
    from yggdrasil import component as component_mod
    component_mod.attach(
        tag_store, entity_id,
        Component(name="Character", tags=data),
    )


def get_level(tag_store: TagStore, entity_id: str) -> int:
    ch = _get(tag_store, entity_id)
    if ch is None:
        return 1
    return int(ch.get("level", 1))


def get_xp(tag_store: TagStore, entity_id: str) -> float:
    ch = _get(tag_store, entity_id)
    if ch is None:
        return 0.0
    return float(ch.get("xp", 0))


def get_xp_to_next(tag_store: TagStore, entity_id: str) -> int:
    """XP necessário para o próximo level na curva progressiva do mundo."""
    lvl = get_level(tag_store, entity_id)
    if lvl >= CHAR_LEVEL_MAX:
        return 0
    return xp_required(lvl)


def get_xp_progress(tag_store: TagStore, entity_id: str) -> float:
    """Progresso 0.0 a 1.0 no nível atual."""
    ch = _get(tag_store, entity_id)
    if ch is None:
        return 0.0
    lvl = int(ch.get("level", 1))
    if lvl >= CHAR_LEVEL_MAX:
        return 1.0
    needed = xp_required(lvl)
    if needed <= 0:
        return 1.0
    return min(1.0, float(ch.get("xp", 0)) / needed)


def add_xp(tag_store: TagStore, entity_id: str, amount: int) -> tuple[bool, bool]:
    """Adiciona XP. Retorna (subiu_de_nivel, atingiu_cap).

    - subiu_de_nivel: True se level++
    - atingiu_cap: True se level chegou a 100 (player pode remortar)
    """
    ch = _get(tag_store, entity_id)
    if ch is None:
        return False, False
    from engines.izanami.spheres import get_sphere_bonuses
    xp_multiplier = 1.0 + float(get_sphere_bonuses(entity_id).get("xp_gain", 0.0))
    amount = max(0, int(round(int(amount) * xp_multiplier)))
    lvl = int(ch.get("level", 1))
    if lvl >= CHAR_LEVEL_MAX:
        return False, False
    ch["xp"] = float(ch.get("xp", 0)) + amount
    leveled = False
    capped = False
    while lvl < CHAR_LEVEL_MAX:
        needed = xp_required(lvl)
        if ch["xp"] >= needed:
            ch["xp"] -= needed
            lvl += 1
            leveled = True
        else:
            break
    ch["level"] = lvl
    if lvl >= CHAR_LEVEL_MAX:
        capped = True
    _save(tag_store, entity_id, ch)
    return leveled, capped


def remort(tag_store: TagStore, entity_id: str) -> dict[str, Any] | None:
    """Zera o level (volta pra 1), soma +1 ao remort_count, dá 1 ascension point.

    Retorna o state novo, ou None se não pode remortar (level < 100).
    """
    ch = _get(tag_store, entity_id)
    if ch is None:
        return None
    if int(ch.get("level", 1)) < CHAR_LEVEL_MAX:
        return None
    ch["level"] = 1
    ch["xp"] = 0.0
    ch["remort_count"] = int(ch.get("remort_count", 0)) + 1
    ch["ascension_points"] = int(ch.get("ascension_points", 0)) + 1
    _save(tag_store, entity_id, ch)
    return ch

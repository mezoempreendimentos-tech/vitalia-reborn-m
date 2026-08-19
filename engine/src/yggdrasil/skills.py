"""Skills — sistema de perícias do char (gather, mine, skin, forge, cook, etc).

Padrão:
    component.Skills.<skill_name>     = int (nível 0-100)
    component.Skills.xp_<skill_name>  = float (XP acumulado na skill)

XP de skill é separado do XP de char (level). Level ganha XP de mob kill, skill ganha
XP de uso bem-sucedido da própria skill.

Skills reservadas (v0.1): gather, mine, skin, cook, forge, fish, tan, smelt, butcher, carve.
"""
from __future__ import annotations

from typing import Any

from yggdrasil.tag_store import TagStore


ALL_SKILLS: tuple[str, ...] = (
    "gather", "mine", "skin", "cook", "forge",
    "fish", "tan", "smelt", "butcher", "carve",
    "weapon_mastery", "arcana", "alchemy", "survival", "tactics", "bountycraft",
)


def init_skills(tag_store: TagStore, entity_id: str) -> None:
    """Inicializa todas as skills conhecidas em 0 + XP zerado + recipes vazias."""
    from yggdrasil.component import Component
    from yggdrasil import component as component_mod

    tags: dict[str, Any] = {}
    for skill in ALL_SKILLS:
        tags[skill] = 0
        tags[f"xp_{skill}"] = 0
    tags["recipes_known"] = ""  # JSON-serialized list; tag_store não suporta list
    tags["craft_styles_known"] = ""
    component_mod.attach(
        tag_store, entity_id,
        Component(name="Skills", tags=tags),
    )


def _get(tag_store: TagStore, entity_id: str) -> dict[str, Any] | None:
    from yggdrasil import component as component_mod
    sk = component_mod.get(tag_store, entity_id, "Skills")
    if sk is None:
        return None
    data = dict(sk.tags)
    # Deserializa listas de conhecimento (tag_store só aceita primitivos).
    import json as _json
    for key in ("recipes_known", "craft_styles_known"):
        raw = data.get(key, "")
        if isinstance(raw, str):
            if not raw:
                data[key] = []
            else:
                try:
                    parsed = _json.loads(raw)
                    data[key] = parsed if isinstance(parsed, list) else []
                except (ValueError, TypeError):
                    data[key] = []
    return data


def _save(tag_store: TagStore, entity_id: str, data: dict[str, Any]) -> None:
    from yggdrasil.component import Component
    from yggdrasil import component as component_mod
    # Serializa listas/dicts como JSON string (tag_store so aceita primitivos)
    import json as _json
    safe: dict[str, Any] = {}
    for k, v in data.items():
        if isinstance(v, (list, dict)):
            safe[k] = _json.dumps(v, ensure_ascii=False)
        else:
            safe[k] = v
    component_mod.attach(
        tag_store, entity_id,
        Component(name="Skills", tags=safe),
    )


def get_level(tag_store: TagStore, entity_id: str, skill: str) -> int:
    sk = _get(tag_store, entity_id)
    if sk is None:
        return 0
    return int(sk.get(skill, 0))


def get_xp(tag_store: TagStore, entity_id: str, skill: str) -> float:
    sk = _get(tag_store, entity_id)
    if sk is None:
        return 0.0
    return float(sk.get(f"xp_{skill}", 0))


def add_xp(tag_store: TagStore, entity_id: str, skill: str, amount: int) -> bool:
    """Adiciona XP e sobe nível se cap atingido. Retorna True se subiu de nível."""
    sk = _get(tag_store, entity_id)
    if sk is None:
        return False
    from engines.izanami.spheres import get_sphere_bonuses
    xp_multiplier = 1.0 + float(get_sphere_bonuses(entity_id).get("xp_gain", 0.0))
    amount = max(0, int(round(int(amount) * xp_multiplier)))
    if skill not in ALL_SKILLS:
        return False
    current_lvl = int(sk.get(skill, 0))
    if current_lvl >= 100:
        return False  # cap
    sk[f"xp_{skill}"] = float(sk.get(f"xp_{skill}", 0)) + amount
    # Curva: xp_para_avançar = max(5, 100 - current_lvl)
    # Nível 0: precisa 100xp pra chegar em 1
    # Nível 50: precisa 50xp pra chegar em 51
    # Nível 99: precisa 1xp (cap floor 5)
    # Como não é integral, melhor: 100/100 = 1xp/1% — mas queremos 5xp mínimo
    # Vou usar: precisa 5xp por nível, com bonus nos primeiros 20
    new_lvl = current_lvl
    while new_lvl < 100:
        xp_needed = 5 if new_lvl < 20 else 10 if new_lvl < 50 else 15 if new_lvl < 80 else 25
        if sk[f"xp_{skill}"] >= xp_needed:
            sk[f"xp_{skill}"] -= xp_needed
            new_lvl += 1
        else:
            break
    if new_lvl != current_lvl:
        sk[skill] = new_lvl
        _save(tag_store, entity_id, sk)
        return True
    _save(tag_store, entity_id, sk)
    return False


def knows_recipe(tag_store: TagStore, entity_id: str, recipe_vnum: str) -> bool:
    sk = _get(tag_store, entity_id)
    if sk is None:
        return False
    return recipe_vnum in sk.get("recipes_known", [])


def learn_recipe(tag_store: TagStore, entity_id: str, recipe_vnum: str) -> bool:
    """Adiciona o VNUM canônico de uma receita ao conhecimento do jogador."""
    sk = _get(tag_store, entity_id)
    if sk is None:
        return False
    known = list(sk.get("recipes_known", []))
    if recipe_vnum in known:
        return False
    known.append(recipe_vnum)
    sk["recipes_known"] = known
    _save(tag_store, entity_id, sk)
    return True


def list_known_recipes(tag_store: TagStore, entity_id: str) -> list[str]:
    """Retorna a lista (cópia) de VNUMs de receita conhecidos."""
    sk = _get(tag_store, entity_id)
    if sk is None:
        return []
    return list(sk.get("recipes_known", []))


def knows_craft_style(tag_store: TagStore, entity_id: str, style_id: str) -> bool:
    """Informa se o jogador conhece um estilo adicional de fabricação."""
    sk = _get(tag_store, entity_id)
    return bool(sk and style_id in sk.get("craft_styles_known", []))


def learn_craft_style(tag_store: TagStore, entity_id: str, style_id: str) -> bool:
    """Registra um estilo adicional que pode ser escolhido em receitas compatíveis."""
    sk = _get(tag_store, entity_id)
    if sk is None:
        return False
    known = list(sk.get("craft_styles_known", []))
    if style_id in known:
        return False
    known.append(style_id)
    sk["craft_styles_known"] = known
    _save(tag_store, entity_id, sk)
    return True


def list_known_craft_styles(tag_store: TagStore, entity_id: str) -> list[str]:
    """Retorna estilos adicionais conhecidos, sem incluir o padrão da receita."""
    sk = _get(tag_store, entity_id)
    return list(sk.get("craft_styles_known", [])) if sk else []

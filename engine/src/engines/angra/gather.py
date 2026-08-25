"""Gather — coleta de materials de nodes e skin de corpses.

Gather de node:
    - O node precisa ter `gather` config no blueprint
    - Player precisa ter skill >= skill_min
    - Player precisa ter level >= level_min
    - Player precisa ter tool (se tool_required) — ou station tem a tool
    - Cooldown per-source (per-node vnum) — angra_tick do último gather
    - Skill check d100
    - Sucesso: gera 1+ material, consome 1 de current_resource, +XP
    - Falha: consome 1 de current_resource à toa, 0 XP

Skin de corpse:
    - Corpse tem `of` (vnum do mob original)
    - Mob blueprint tem `gather_on_corpse.skin` config
    - Mesmas regras de tool/skill/level/cooldown
    - Sucesso: gera materials (yields, com chance)
"""
from __future__ import annotations

import random
from typing import Any, Callable

from yggdrasil.tag_store import TagStore
from yggdrasil import inventory as inv_mod
from yggdrasil import skills as skills_mod


def _gather_cooldown_key(node_vnum: str) -> str:
    return f"angra_gather_{node_vnum}"


# Skill roll modifier (em cima do qty_per_use base)
GATHER_QTY_MULTIPLIER_CRITICAL = 2  # critical = 2x material
GATHER_QTY_BONUS_NARROW = 1         # narrow = base + 1 extra


def try_gather(
    tag_store: TagStore,
    entity_id: str,
    node_vnum: str,
    *,
    node_loader,
    material_loader,
    object_loader,
    skill_check_fn: Callable,
    xp_per_success: int,
    xp_per_critical: int,
    xp_per_narrow: int,
    current_tick: int = 0,
    jordh: Any = None,
) -> dict[str, Any]:
    """Tenta coletar de um node. Retorna dict com resultado.

    Args:
        jordh: engine Jordh (opcional). Se fornecido, consulta fase das
            luas pra aplicar yield_modifier (Slice E3: Dusca new → +15%).
    """
    if node_loader is None:
        return {"ok": False, "reason": "no_node_loader"}

    # 1. Verifica node
    node = node_loader.get(node_vnum)
    if node is None:
        return {"ok": False, "reason": "no_node"}
    gather_cfg = node.get("gather") or {}
    infinite_mats = node.get("infinite_materials") or {}
    # Aceita node se tem gather.enabled OU infinite_materials (fontes infinitas como forno)
    is_gatherable = bool(gather_cfg.get("enabled") or infinite_mats)
    if not is_gatherable:
        return {"ok": False, "reason": "not_gatherable"}
    # Configs efetivas: infinite_mats tem prioridade se presente (não tem cooldown/resource)
    use_infinite = bool(infinite_mats)

    # 2. Verifica level
    from yggdrasil import character as char_mod
    char_lvl = char_mod.get_level(tag_store, entity_id)
    level_min = int(gather_cfg.get("level_min", 1))
    if char_lvl < level_min:
        return {
            "ok": False,
            "reason": "level_too_low",
            "level": level_min,
        }

    # 3. Verifica skill
    skill_name = gather_cfg.get("skill_required", "gather")
    skill_lvl = skills_mod.get_level(tag_store, entity_id, skill_name)
    skill_min = int(gather_cfg.get("skill_min", 0))
    if skill_lvl < skill_min:
        return {
            "ok": False,
            "reason": "skill_too_low",
            "skill": skill_name,
            "level": skill_min,
        }

    # 3.5 Lê difficulty do config (default 1 = trivial)
    difficulty = int(gather_cfg.get("difficulty", 1))

    # 4. Verifica cooldown (per-source) — só se NÃO for infinite
    # cooldown_seconds: tempo mínimo entre tentativas (em segundos reais).
    if not use_infinite:
        cd = float(gather_cfg.get("cooldown_ticks", 0))
        last = float(tag_store.get(entity_id, _gather_cooldown_key(node_vnum), 0))
        if cd > 0 and last > 0 and current_tick - last < cd:
            return {"ok": False, "reason": "cooldown"}
        tag_store.set(entity_id, _gather_cooldown_key(node_vnum), current_tick)

    # 5. Verifica tool (player OU station)
    tool_required = gather_cfg.get("tool_required")
    if tool_required:
        if not _has_tool_in_inventory(tag_store, entity_id, tool_required, object_loader):
            # Verifica station
            from yggdrasil import position as pos_mod
            room = pos_mod.get_position(tag_store, entity_id)
            if not room or not _station_has_tool(node_loader, room, tool_required):
                return {
                    "ok": False,
                    "reason": "no_tool",
                    "tool": tool_required,
                }

    # 6. Verifica current_resource do node — só se NÃO for infinite
    if not use_infinite:
        current_res = int(node.get("current_resource", 0))
        if current_res <= 0:
            return {"ok": False, "reason": "empty"}

    # 7. Skill check (com difficulty do node)
    result, roll = skill_check_fn(skill_lvl, difficulty)

    # 8. Consome recurso (só se não for infinite)
    if not use_infinite:
        current_res = int(node.get("current_resource", 0))
        new_res = max(0, current_res - 1)
        node["current_resource"] = new_res
        _save_node_in_json(node_loader, node_vnum, node)  # best-effort, não bloqueia

    if result == "fail":
        return {
            "ok": False,
            "reason": "fail",
            "roll": roll,
        }

    # 9. Sucesso (critical, success, narrow): gera material
    if use_infinite:
        # Pega o PRIMEIRO material da infinite_mats (pode ter varios)
        material_vnum = list(infinite_mats.keys())[0]
        qty_per_use = 1
    else:
        material_vnum = gather_cfg.get("material_vnum", "")
        qty_per_use = int(gather_cfg.get("material_qty_per_use", 1))
    # Skill roll modifier: critical = 2x, narrow = +1 extra
    if result == "critical":
        qty = qty_per_use * GATHER_QTY_MULTIPLIER_CRITICAL
    elif result == "narrow":
        qty = qty_per_use + GATHER_QTY_BONUS_NARROW
    else:
        qty = qty_per_use
    # Slice E3: moon_modifier (Dusca new → +15% yield)
    moon_modifier = 1.0
    if jordh is not None:
        try:
            moon = jordh.get_moon_state(current_tick)
            if moon and moon.get("dusca", {}).get("is_new"):
                moon_modifier = 1.15
        except (AttributeError, Exception):
            pass
    if moon_modifier != 1.0:
        qty = max(1, int(round(qty * moon_modifier)))
    from engines.izanami.spheres import get_sphere_bonuses
    sphere_bonuses = get_sphere_bonuses(entity_id)
    gather_multiplier = 1.0 + float(sphere_bonuses.get("gather_yield", 0.0))
    if gather_multiplier != 1.0:
        qty = max(1, int(round(qty * gather_multiplier)))

    # 10. Adiciona ao inventário
    is_stackable = True  # materials são sempre stackable
    added = inv_mod.Inventory.add_item(
        tag_store, entity_id, material_vnum, qty,
        is_stackable=is_stackable, target_container=None,
        object_loader=object_loader,
    )
    if not added:
        return {"ok": False, "reason": "no_space"}

    # 11. XP
    if result == "critical":
        xp = xp_per_critical
    elif result == "narrow":
        xp = xp_per_narrow
    else:
        xp = xp_per_success
    leveled = skills_mod.add_xp(tag_store, entity_id, skill_name, xp)

    return {
        "ok": True,
        "reason": result,
        "roll": roll,
        "material_vnum": material_vnum,
        "qty": qty,
        "xp_gained": xp,
        "leveled_up": leveled,
        "remaining_resource": -1 if use_infinite else new_res,  # -1 = infinito
        "moon_modifier": moon_modifier,
        "sphere_gather_multiplier": round(gather_multiplier, 3),
    }


def try_skin(
    tag_store: TagStore,
    entity_id: str,
    mob_vnum: str,
    *,
    corpse_id: str = "",
    mob_loader,
    material_loader,
    object_loader,
    skill_check_fn: Callable,
    xp_per_success: int,
    xp_per_critical: int,
    xp_per_narrow: int,
    current_tick: int = 0,
) -> dict[str, Any]:
    """Tenta esfolar um mob morto.

    Args:
        corpse_id: entity_id do corpse específico sendo esfolado (binding
            2026-08-24). Cada corpse tem `skin_remaining` no componente
            Corpse. Quando 0, retorna "empty" (esfolado até o último
            retalho). Sem corpse_id, não há contador — fallback de
            compatibilidade.
    """
    if mob_loader is None:
        return {"ok": False, "reason": "no_loader"}

    bp = mob_loader.get(mob_vnum)
    if bp is None:
        return {"ok": False, "reason": "no_mob"}
    gather = bp.get("gather_on_corpse", {})
    if not gather.get("enabled"):
        return {"ok": False, "reason": "not_skinable"}

    # Skin counter: lê do corpse, bloqueia se esgotado (binding 2026-08-24).
    from yggdrasil import component as component_mod
    corpse_skin_key = f"corpse_skin_{corpse_id}"
    corpse_comp = None
    if corpse_id:
        corpse_comp = component_mod.get(tag_store, corpse_id, "Corpse")
        if corpse_comp is None:
            return {"ok": False, "reason": "no_corpse"}
        remaining = int(corpse_comp.get("skin_remaining", 0))
        if remaining <= 0:
            return {"ok": False, "reason": "empty", "remaining": 0}

    # Acha a config de skin
    skin_cfg = None
    for action in gather.get("actions", []):
        if action.get("command") == "skin":
            skin_cfg = action
            break
    if skin_cfg is None:
        return {"ok": False, "reason": "no_skin"}

    # Cooldown
    cd = int(skin_cfg.get("cooldown_ticks", 5))
    last = tag_store.get(entity_id, _gather_cooldown_key(mob_vnum), 0)
    if current_tick - last < cd:
        return {"ok": False, "reason": "cooldown"}
    tag_store.set(entity_id, _gather_cooldown_key(mob_vnum), current_tick)

    # Level
    from yggdrasil import character as char_mod
    char_lvl = char_mod.get_level(tag_store, entity_id)
    if char_lvl < int(skin_cfg.get("level_min", 1)):
        return {
            "ok": False,
            "reason": "level_too_low",
            "level": int(skin_cfg.get("level_min", 1)),
        }

    # Skill
    skill_name = skin_cfg.get("skill_required", "skin")
    skill_lvl = skills_mod.get_level(tag_store, entity_id, skill_name)
    if skill_lvl < int(skin_cfg.get("skill_min", 0)):
        return {
            "ok": False,
            "reason": "skill_too_low",
            "skill": skill_name,
            "level": int(skin_cfg.get("skill_min", 0)),
        }

    # Tool
    tool_required = skin_cfg.get("tool_required")
    if tool_required and not _has_tool_in_inventory(tag_store, entity_id, tool_required, object_loader):
        return {
            "ok": False,
            "reason": "no_tool",
            "tool": tool_required,
        }

    # Skill check
    result, roll = skill_check_fn(skill_lvl)
    if result == "fail":
        return {"ok": False, "reason": "fail", "roll": roll}

    # Yields (com chance cada)
    yields_got = []
    for y in skin_cfg.get("yields", []):
        vnum_y = y.get("vnum", "")
        qty_y = int(y.get("qty", 1))
        chance = float(y.get("chance", 1.0))
        from engines.izanami.spheres import get_sphere_bonuses
        chance = min(1.0, chance + float(get_sphere_bonuses(entity_id).get("drop_rarity", 0.0)))
        if random.random() <= chance:
            added = inv_mod.Inventory.add_item(
                tag_store, entity_id, vnum_y, qty_y,
                is_stackable=True, target_container=None,
                object_loader=object_loader,
            )
            if added:
                yields_got.append({"vnum": vnum_y, "qty": qty_y})

    if not yields_got:
        return {"ok": False, "reason": "no_yield", "roll": roll}

    # XP
    if result == "critical":
        xp = xp_per_critical
    elif result == "narrow":
        xp = xp_per_narrow
    else:
        xp = xp_per_success
    leveled = skills_mod.add_xp(tag_store, entity_id, skill_name, xp)

    # Decrementa skin_remaining do corpse (binding 2026-08-24).
    remaining_after = -1
    if corpse_comp is not None and corpse_id:
        new_remaining = max(0, int(corpse_comp.get("skin_remaining", 0)) - 1)
        # atualiza o componente Corpse no tag store
        from yggdrasil.component import Component
        existing = corpse_comp
        if existing is not None:
            component_mod.attach(
                tag_store, corpse_id,
                Component(name="Corpse", tags={**existing.tags, "skin_remaining": new_remaining}),
            )
        remaining_after = new_remaining

    return {
        "ok": True,
        "reason": result,
        "roll": roll,
        "yields": yields_got,
        "xp_gained": xp,
        "leveled_up": leveled,
        "remaining": remaining_after,
    }


def _has_tool_in_inventory(
    tag_store: TagStore, entity_id: str, tool: str, object_loader
) -> bool:
    """Verifica se player tem um object com `tool: tool` no inventário (body + containers)."""
    inv = inv_mod.Inventory._inv(tag_store, entity_id)
    if inv is None or object_loader is None:
        return False
    for it in inv.get("items", []):
        bp = object_loader.get(it.get("vnum", ""))
        if bp is not None and bp.get("tool") == tool:
            return True
    return False


def _station_has_tool(node_loader, room_vnum: str, tool: str) -> bool:
    """Verifica se há um node-station na sala com `tools_provided` incluindo a tool."""
    if node_loader is None:
        return False
    for node in node_loader.get_in_room(room_vnum):
        if node.get("kind") == "station" and tool in (node.get("tools_provided") or []):
            return True
    return False


def _save_node_in_json(node_loader, node_vnum: str, node: dict) -> None:
    """Best-effort: salva o node no JSON. Não bloqueia o gather se falhar."""
    try:
        # _vnum_to_path é método do NodeLoader — não precisa importar.
        path = node_loader._vnum_to_path(node_vnum)
        if path is None or not path.exists():
            return
        import json
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
        nodes = data.get("nodes", {})
        if node_vnum in nodes:
            nodes[node_vnum]["current_resource"] = int(node.get("current_resource", 0))
            tmp = path.with_suffix(".json.tmp")
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
            tmp.replace(path)
    except Exception as e:  # noqa: BLE001
        log.warning("gather: best-effort save falhou para %s: %s", node_vnum, e)

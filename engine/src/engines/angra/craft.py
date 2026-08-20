"""Craft — combina materials em objects via recipe.

Fluxo (stateful, gerenciado pelo server/PlayerSession):
    1. Player: `craft` → entra em modo forja
    2. Angra: lista recipes conhecidas
    3. Player: `craft <recipe_vnum>` ou nome
    4. Angra: lista inputs por slot, pede cada um
    5. Player: nome/numero do material
    6. Angra: valida, pede confirmação
    7. Player: sim → executa
    8. Skill check, consome inputs, gera output

Esta função `try_craft` faz o PASSO 7 apenas — os passos 1-6 são
gerenciados pelo PlayerSession.cmd_craft.

EFFECTS DINÂMICOS (per-slot weight + quality_bonus):
    O output é o MESMO vnum (ex: O010101010004 — torta de frutas), mas
    os effects finais (hp_bonus, mp_bonus, etc) variam com os ingredientes
    e com o peso configurado por slot na recipe:

        final_effects = base_effects (do blueprint de output)
                      + Σ (material.effects × slot_weight)
                        para cada slot escolhido

    O `slot_weight` é definido em cada `inputs[i].weight` da recipe —
    slots mais importantes pesam mais. Por exemplo, em fruit_tart:
        grain_1         weight 0.1
        primary_fruit   weight 1.0
        secondary_fruit weight 0.5

    OPCIONALMENTE a recipe define `quality_bonus` por slot, e cada material
    tem um campo `quality` (int). O peso efetivo do slot vira:
        effective_weight = weight * (1 + quality_bonus * quality)
    Quando o motor de qualidade nascer, basta setar `quality` nos materials
    e o bônus se aplica automaticamente (sem mudar a engine).

    O resultado é salvo em CraftedItems component com crafted_id único.
    Quando o player come (cmd_eat), lê os effects de CraftedItems
    (não do blueprint).
"""
from __future__ import annotations

import re
import uuid
import random
from typing import Any, Callable

from yggdrasil.tag_store import TagStore
from yggdrasil import inventory as inv_mod
from yggdrasil import skills as skills_mod
from yggdrasil import character as char_mod
from .quality import BY_KEY, apply_quality_to_recipe_effects, claim_masterpiece, decorate_name, quality_metadata, select_crafted_quality


def compute_dynamic_effects(
    base_effects: dict,
    slot_choices: dict,
    slot_weights: dict[str, float],
    material_loader,
    slot_quality_bonus: dict[str, float] | None = None,
) -> dict:
    """Combina effects do blueprint de output com os dos materiais, por slot.

    Cada slot tem um peso (definido pela recipe em `inputs[i].weight`).
    Os effects de cada material escolhido são somados, multiplicados pelo
    peso do slot. Slots sem `weight` definido são ignorados (peso = 0).

    Opcionalmente, a recipe define `quality_bonus` por slot, e cada material
    tem um campo `quality` (int). O peso efetivo do slot vira:
        effective_weight = weight * (1 + quality_bonus * quality)
    Quando o motor de qualidade nascer, basta setar `quality` nos materials
    e o bônus se aplica automaticamente (sem mudar a engine).

    Args:
        base_effects: effects do blueprint de output (ex: {hp_bonus: 10}).
        slot_choices: {slot_name: material_vnum}.
        slot_weights: {slot_name: peso} (configurado pela recipe).
        material_loader: loader de materials.
        slot_quality_bonus: {slot_name: bonus_per_quality_grade} (opcional).
            Ex: {"primary_fruit": 0.2} -> +20% por grade de quality.
            Material com quality=0 -> sem bonus (retrocompat).

    Returns:
        Dict com effects somados. Apenas keys com valor != 0 são retornadas.
    """
    final: dict = dict(base_effects)  # cópia
    if material_loader is None:
        return final
    for slot, vnum in slot_choices.items():
        weight = float(slot_weights.get(slot, 0.0))
        if weight <= 0:
            continue
        mat = material_loader.get(vnum)
        if mat is None:
            continue
        # Quality bonus (stub pro motor futuro: le o campo `quality` do material)
        quality = float(mat.get("quality", 0))
        q_bonus = float((slot_quality_bonus or {}).get(slot, 0.0))
        effective_weight = weight * (1.0 + q_bonus * quality)
        if effective_weight <= 0:
            continue
        for k, v in (mat.get("effects") or {}).items():
            try:
                v_num = float(v)
            except (TypeError, ValueError):
                continue
            final[k] = float(final.get(k, 0)) + v_num * effective_weight
    # Efeitos de ingredientes podem ter peso fracionário. Arredondar cada
    # contribuição ao inteiro apagava, por exemplo, um ligante com peso 0,25.
    # Mantemos o valor composto; inteiros exatos continuam serializados como int
    # para conservar a retrocompatibilidade de consumidores existentes.
    normalized: dict[str, int | float] = {}
    for key, value in final.items():
        if value == 0:
            continue
        # ``round`` pode devolver ``int`` quando o resultado não tem parte
        # fracionária; ``int`` não expõe ``is_integer``, então convertemos
        # explicitamente para ``float`` antes de testar.
        rounded = float(round(value, 4))
        normalized[key] = int(rounded) if rounded.is_integer() else rounded
    return normalized


def apply_craft_style(effects: dict, style: dict | None) -> dict:
    """Aplica modificadores declarativos de um estilo sobre efeitos compostos.

    O material continua contribuindo primeiro; o estilo só multiplica os
    efeitos já calculados e adiciona seus próprios ajustes explícitos.
    """
    if not style:
        return dict(effects)
    multipliers = style.get("effect_multipliers") or {}
    styled: dict[str, float] = {}
    for key, value in effects.items():
        try:
            styled[key] = float(value) * float(multipliers.get(key, 1.0))
        except (TypeError, ValueError):
            continue
    for key, value in (style.get("effects") or {}).items():
        try:
            styled[key] = styled.get(key, 0.0) + float(value)
        except (TypeError, ValueError):
            continue
    normalized: dict[str, int | float] = {}
    for key, value in styled.items():
        if value == 0:
            continue
        rounded = round(value, 4)
        normalized[key] = int(rounded) if rounded.is_integer() else rounded
    return normalized


def try_craft(
    tag_store: TagStore,
    entity_id: str,
    recipe_ref: str,
    slot_choices: dict[str, str],
    current_room: str,
    style_id: str | None = None,
    *,
    node_loader,
    recipe_loader,
    material_loader,
    object_loader,
    skill_check_fn: Callable,
    xp_per_success: int,
    xp_per_critical: int,
    xp_per_narrow: int,
    quality_rng: Callable[[], float] = random.random,
    creator_name: str | None = None,
    quality_enabled: bool = True,
    masterpiece_enabled: bool = True,
) -> dict[str, Any]:
    """Tenta craftar uma recipe. slot_choices: {slot_name: material_vnum}.

    Retorna dict com resultado completo.
    """
    if recipe_loader is None:
        return {"ok": False, "reason": "no_loader"}

    recipe = recipe_loader.get(recipe_ref)
    if recipe is None:
        return {"ok": False, "reason": "no_recipe"}

    styles = recipe.get("styles") or {}
    default_style_id = str(recipe.get("default_style") or "")
    selected_style_id = str(style_id or default_style_id)
    selected_style = styles.get(selected_style_id) if selected_style_id else None
    if styles and selected_style is None:
        return {"ok": False, "reason": "bad_style", "style_id": selected_style_id}
    if (
        selected_style_id
        and selected_style_id != default_style_id
        and not skills_mod.knows_craft_style(tag_store, entity_id, selected_style_id)
    ):
        return {"ok": False, "reason": "style_not_known", "style_id": selected_style_id}

    # 1. Verifica level
    char_lvl = char_mod.get_level(tag_store, entity_id)
    if char_lvl < int(recipe.get("level_min", 1)):
        return {
            "ok": False,
            "reason": "level_too_low",
            "level": int(recipe.get("level_min", 1)),
        }

    # 2. Verifica skill
    skill_name = recipe.get("skill_required")
    if not skill_name:
        return {
            "ok": False,
            "reason": "no_skill_required",
        }
    skill_lvl = skills_mod.get_level(tag_store, entity_id, skill_name)
    if skill_lvl < int(recipe.get("skill_min", 0)):
        return {
            "ok": False,
            "reason": "skill_too_low",
            "skill": skill_name,
            "level": int(recipe.get("skill_min", 0)),
        }

    # 2.5 Lê difficulty do config (default 1 = trivial)
    difficulty = int(recipe.get("difficulty", 1))

    # 3. Verifica station (se requerida)
    station_vnum = recipe.get("station_required")
    if station_vnum:
        if not _room_has_station(node_loader, current_room, station_vnum):
            return {
                "ok": False,
                "reason": "no_station",
                "station": station_vnum,
            }

    # 4. Verifica tool (player OU station)
    tool_required = recipe.get("tool_required")
    if tool_required:
        if not _has_tool_in_inventory(tag_store, entity_id, tool_required, object_loader):
            if not _station_has_tool(node_loader, current_room, tool_required):
                return {
                    "ok": False,
                    "reason": "no_tool",
                    "tool": tool_required,
                }

    # 5. Verifica que tem todos os inputs no inventário OU na station
    inputs = recipe.get("inputs", [])
    if not inputs:
        return {"ok": False, "reason": "no_inputs"}

    # Coleta os vnums de infinite_materials das stations na sala atual.
    # Esses materials podem ser usados SEM consumir do inventário (são "infinitos").
    station_infinite: set[str] = _get_room_station_infinite_materials(node_loader, current_room)

    # Valida slot_choices (deve ter um material_vnum pra cada slot)
    primary_slot = recipe.get("primary_slot")
    slot_from_station: dict[str, bool] = {}  # slot -> True se vem da station
    # Agregado de vnum → qty total necessária (múltiplos slots podem usar o mesmo vnum).
    # Sem isso, "1 tangerina" passaria a validação pra primary E secondary e o craft
    # consumiria o mesmo item 2x (consumindo 0 na segunda chamada por stock negativo).
    needed_by_vnum: dict[str, int] = {}
    vnum_to_bp: dict[str, dict] = {}
    for inp in inputs:
        slot = inp.get("slot")
        if slot not in slot_choices:
            return {
                "ok": False,
                "reason": "missing_slot",
                "slot": slot,
            }
        chosen_vnum = slot_choices[slot]
        if material_loader is None or material_loader.get(chosen_vnum) is None:
            return {
                "ok": False,
                "reason": "bad_material",
                "vnum": chosen_vnum,
            }
        # A origem do material é narrativa e econômica, não um bloqueio de
        # fabricação: qualquer recurso do mundo que satisfaça a categoria do
        # slot pode preencher a receita.
        cat = inp.get("category", "any")
        bp = material_loader.get(chosen_vnum)
        if cat != "any" and bp.get("category") != cat:
            return {
                "ok": False,
                "reason": "wrong_category",
                "vnum": chosen_vnum,
                "cat": cat,
            }
        # Agrega qty
        qty_needed = int(inp.get("qty", 1))
        needed_by_vnum[chosen_vnum] = needed_by_vnum.get(chosen_vnum, 0) + qty_needed
        vnum_to_bp[chosen_vnum] = bp
        from_station = chosen_vnum in station_infinite
        slot_from_station[slot] = from_station

    # Valida agregado (não por slot!) — cada material deve estar disponível na
    # qty TOTAL exigida pela recipe, não por slot.
    for vnum, total_qty in needed_by_vnum.items():
        from_station = vnum in station_infinite
        if from_station:
            continue  # vem da station, não consome do inv
        have = inv_mod.Inventory.count_item(tag_store, entity_id, vnum)
        if have < total_qty:
            bp = vnum_to_bp[vnum]
            return {
                "ok": False,
                "reason": "missing_material",
                "qty": total_qty,
                "name": bp.get("name", {}).get("pt", vnum),
            }

    # 6. Skill check (com difficulty da recipe)
    result, roll = skill_check_fn(skill_lvl, difficulty)

    # 7. Consome inputs (sempre, mesmo em falha). Materials da station NÃO são
    #    consumidos (a station reabastece sozinha — spawn instantâneo).
    used: list[tuple[str, int]] = []  # (vnum, qty)
    for inp in inputs:
        slot = inp.get("slot")
        qty = int(inp.get("qty", 1))
        chosen_vnum = slot_choices[slot]
        if slot_from_station.get(slot):
            # Material vem da station — não consome do inventário
            used.append((chosen_vnum, 0))  # 0 = não consumido do inv
        else:
            removed = inv_mod.Inventory.remove_item(tag_store, entity_id, chosen_vnum, qty)
            used.append((chosen_vnum, removed))

    if result == "fail":
        # Em fail, devolve os materiais (pra permitir grind sem perder tudo)
        for vnum, qty in used:
            inv_mod.Inventory.add_item(
                tag_store, entity_id, vnum, qty, is_stackable=True,
                object_loader=object_loader,
            )
        # Dá XP parcial (1/3) pra permitir grindar skill
        skills_mod.add_xp(tag_store, entity_id, skill_name, max(1, xp_per_narrow // 3))
        return {
            "ok": False,
            "reason": "fail",
            "roll": roll,
            "used": used,
        }

    # 8. Determina output vnum e nome
    output_cfg = recipe.get("output", {})
    output_vnum = output_cfg.get("vnum", "")
    output_qty = int(output_cfg.get("qty", 1))

    # 9. Renderiza nome dinâmico (se name_template existir)
    primary_material = slot_choices.get(primary_slot) if primary_slot else None
    output_name = None
    if primary_material and material_loader:
        primary_name = material_loader.get(primary_material).get("name", {})
    else:
        primary_name = None
    name_template = recipe.get("name_template", {})
    if primary_name and name_template:
        out_name = name_template.get("pt", recipe.get("name", {}).get("pt", "Item"))
        # Substitui {<slot>} pelo nome do material de cada slot
        if material_loader:
            for slot, vnum in slot_choices.items():
                mat = material_loader.get(vnum)
                if mat:
                    mat_pt = mat.get("name", {}).get("pt", "")
                    out_name = out_name.replace("{" + slot + "}", mat_pt)
        # Dedup: se duas frutas iguais caíram no template (ex: "Torta de
        # morango e morango"), colapsa pra forma singular.
        if primary_slot and primary_name:
            primary_pt = primary_name.get("pt", "")
            if primary_pt:
                out_name = out_name.replace(
                    f"{primary_pt} e {primary_pt}", primary_pt
                )
        output_name = out_name
    else:
        output_name = recipe.get("name", {}).get("pt", "Item")

    # 10. Renderiza description_template
    desc_template = recipe.get("description_template", {}).get("pt", "")
    output_description = ""
    if desc_template:
        # Resolve cada {slot} pro nome do material
        slot_to_name = {}
        for slot, vnum in slot_choices.items():
            if material_loader:
                mat = material_loader.get(vnum)
                if mat:
                    slot_to_name[slot] = mat.get("name", {}).get("pt", vnum)
        output_description = desc_template
        for slot, name in slot_to_name.items():
            output_description = output_description.replace("{" + slot + "}", name)
        # Dedup igual ao nome: se a mesma fruta cai em dois slots, evita
        # "morango e morango" na descrição também.
        for slot_a in slot_to_name:
            name_a = slot_to_name[slot_a]
            for slot_b in slot_to_name:
                if slot_a == slot_b:
                    continue
                if slot_to_name[slot_b] == name_a:
                    output_description = output_description.replace(
                        f"{name_a} e {name_a}", name_a
                    )
        # Remove chaves não substituídas
        output_description = re.sub(r"\{[^}]+\}", "", output_description).strip()

    # 11. Cria o output no inventário
    if object_loader is None:
        return {"ok": False, "reason": "no_object_loader"}
    is_stackable = object_loader.get(output_vnum)
    is_stackable = bool(is_stackable and is_stackable.get("is_stackable", True))

    # 11.5 Efeitos da receita compostos pelos ingredientes (peso por slot).
    # `recipe.effects` é o efeito base do ofício; o blueprint é o fallback
    # retrocompatível para receitas antigas que ainda não o declaram.
    output_blueprint = object_loader.get(output_vnum) or {}
    base_effects = dict(recipe.get("effects") or output_blueprint.get("effects", {}))
    # Lê peso e quality_bonus de cada slot do recipe.
    slot_weights: dict[str, float] = {}
    slot_quality_bonus: dict[str, float] = {}
    for inp in inputs:
        s = inp.get("slot")
        if not s:
            continue
        if "weight" in inp:
            slot_weights[s] = float(inp.get("weight", 0.0))
        qb = inp.get("quality_bonus")
        if qb is not None:
            slot_quality_bonus[s] = float(qb)
    dynamic_effects = compute_dynamic_effects(
        base_effects=base_effects,
        slot_choices=slot_choices,
        slot_weights=slot_weights,
        material_loader=material_loader,
        slot_quality_bonus=slot_quality_bonus or None,
    )
    dynamic_effects = apply_craft_style(dynamic_effects, selected_style)

    # A qualidade amplifica somente os atributos de origem da receita; efeitos
    # de material e estilo continuam com sua própria identidade.
    from engines.angra.quality import bias_quality_roll
    from engines.izanami.spheres import get_sphere_bonuses
    forging_bonus = float(get_sphere_bonuses(entity_id).get("quality_chance", 0.0))

    def sphere_quality_rng() -> float:
        """Desloca o sorteio para qualidade maior, preservando a tabela canônica."""
        return bias_quality_roll(quality_rng, forging_bonus)

    quality = BY_KEY["common"] if not quality_enabled else select_crafted_quality(
        recipe_vnum=str(recipe.get("vnum") or recipe_ref), rng=sphere_quality_rng,
        allow_masterpiece=masterpiece_enabled and result == "critical",
    )
    dynamic_effects = apply_quality_to_recipe_effects(dynamic_effects, base_effects, quality.multiplier)
    output_name = decorate_name(output_name, quality)

    if selected_style:
        suffix = selected_style.get("name_suffix", "")
        if suffix:
            output_name = f"{output_name} {suffix}".strip()
        description_append = selected_style.get("description_append", {})
        if isinstance(description_append, dict):
            description_append = description_append.get("pt", "")
        if description_append:
            output_description = f"{output_description} {description_append}".strip()

    # 11.6 Gera ID único e salva metadata no CraftedItems.
    # Se a recipe é "food", inclui food/satiety/bonus_ticks no metadata
    # pra que cmd_eat saiba que é uma comida cozida (com effects + bonus).
    crafted_id = f"craf_{uuid.uuid4().hex[:12]}"
    recipe_vnum = str(recipe.get("vnum") or recipe.get("id") or recipe_ref)
    crafted_metadata: dict = {
        "recipe_id": recipe_vnum,
        "recipe_vnum": recipe_vnum,
        "recipe_legacy_ids": list(recipe.get("legacy_ids") or []),
        "style_id": selected_style_id or None,
        "style": {"id": selected_style_id, "name": (selected_style or {}).get("name", {})} if selected_style_id else None,
        "ingredient_policy": dict(recipe.get("ingredient_policy", {})),
        "ingredients": [
            {
                "slot": inp.get("slot", ""),
                "role": inp.get("role", inp.get("slot", "")),
                "vnum": slot_choices.get(inp.get("slot", ""), ""),
                "category": inp.get("category", "any"),
                "origin": vnum_to_bp.get(slot_choices.get(inp.get("slot", ""), ""), {}).get("origin"),
            }
            for inp in inputs
        ],
        "quality": quality_metadata(quality, source="craft", creator_id=entity_id, creator_name=creator_name or entity_id),
    }
    if recipe.get("food"):
        crafted_metadata["food"] = True
        crafted_metadata["satiety"] = int(recipe.get("satiety", 100))
        crafted_metadata["bonus_ticks"] = int(recipe.get("bonus_ticks", 0))
    inv_mod.Inventory.add_crafted_item(
        tag_store, entity_id,
        crafted_id=crafted_id,
        vnum=output_vnum,
        name=output_name,
        description=output_description,
        effects=dynamic_effects,
        qty=output_qty,
        metadata=crafted_metadata or None,
    )

    # 11.7 Adiciona ao inventário referenciando o crafted_id (não empilha!)
    added = inv_mod.Inventory.add_item(
        tag_store, entity_id, output_vnum, output_qty,
        is_stackable=is_stackable, target_container=None,
        object_loader=object_loader, crafted_id=crafted_id,
    )
    if not added:
        # Rollback do CraftedItems
        inv_mod.Inventory.remove_crafted_item(
            tag_store, entity_id, crafted_id, output_qty
        )
        return {"ok": False, "reason": "no_space"}

    if quality.key == "masterpiece":
        # Não há awaits entre seleção, entrada no inventário e claim: no loop
        # único do mundo a primeira criação vencedora é a única registrada.
        if not claim_masterpiece(recipe_vnum, entity_id, creator_name or entity_id, crafted_id):
            # Uma defesa adicional caso um processo externo tenha registrado a
            # receita: mantém o item, mas rebaixa sua qualidade de metadado.
            crafted = inv_mod.Inventory.get_crafted_item(tag_store, entity_id, crafted_id) or {}
            metadata = dict(crafted.get("metadata") or {})
            metadata["quality"] = quality_metadata(
                select_crafted_quality(recipe_vnum, lambda: 0.0, allow_masterpiece=False),
                source="craft", creator_id=entity_id, creator_name=creator_name or entity_id,
            )
            crafted["metadata"] = metadata

    # 12. XP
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
        "output_vnum": output_vnum,
        "output_name": output_name,
        "output_description": output_description,
        "output_qty": output_qty,
        "used": used,
        "xp_gained": xp,
        "leveled_up": leveled,
        "effects": dynamic_effects,
        "crafted_id": crafted_id,
        "recipe_id": recipe_vnum,
        "recipe_vnum": recipe_vnum,
        "style_id": selected_style_id or None,
        "quality": quality.key,
        "quality_label": quality.label,
    }


def _room_has_station(node_loader, room_vnum: str, station_ref: str) -> bool:
    """Verifica se há uma station na sala que case com `station_ref`.

    Aceita dois formatos:
      - vnum (ex: "N010101010003") — match exato no vnum do node
      - tag simbólica (ex: "oven") — match em qualquer tag do node

    A tag simbólica é o jeito recomendado: se o vnum da station mudar,
    a receita não quebra.
    """
    if node_loader is None:
        return False
    for node in node_loader.get_in_room(room_vnum):
        if node.get("kind") != "station":
            continue
        if _station_matches(node, station_ref):
            return True
    return False


def _station_matches(node: dict, station_ref: str) -> bool:
    """True se o node casa com a referência da station (vnum OU tag)."""
    if not station_ref:
        return False
    # Match exato por vnum (legado)
    if node.get("vnum") == station_ref:
        return True
    # Match por tag simbólica (preferido)
    for tag in (node.get("tags") or []):
        if str(tag).lower() == station_ref.lower():
            return True
    return False


def _get_room_station_infinite_materials(node_loader, room_vnum: str) -> set[str]:
    """Retorna o conjunto de vnums de materials disponíveis como infinite_materials
    em stations (kind="station") presentes na sala. Esses materials podem ser
    usados em craft sem consumir do inventário (a station reabastece sozinha).

    Exemplo: o forno (com tag "oven") tem infinite_materials: {farinha: 999}.
    Quando o player crafte uma receita de grain no forno, a farinha vem
    direto do forno — não precisa estar no inventário.
    """
    out: set[str] = set()
    if node_loader is None or not room_vnum:
        return out
    for node in node_loader.get_in_room(room_vnum):
        if node.get("kind") != "station":
            continue
        for mat_vnum in (node.get("infinite_materials") or {}).keys():
            out.add(str(mat_vnum))
    return out


def _has_tool_in_inventory(
    tag_store: TagStore, entity_id: str, tool: str, object_loader
) -> bool:
    inv = inv_mod.Inventory._inv(tag_store, entity_id)
    if inv is None or object_loader is None:
        return False
    for it in inv.get("items", []):
        bp = object_loader.get(it.get("vnum", ""))
        if bp is not None and bp.get("tool") == tool:
            return True
    return False


def _station_has_tool(node_loader, room_vnum: str, tool: str) -> bool:
    if node_loader is None:
        return False
    for node in node_loader.get_in_room(room_vnum):
        if node.get("kind") == "station" and tool in (node.get("tools_provided") or []):
            return True
    return False

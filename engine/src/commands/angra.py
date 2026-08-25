"""Comandos de Angra (gather, skin, craft, study, inventory, recipes).

Craft é stateful: o PlayerSession tem um `craft_state` dict que mantém
o estado entre comandos.
"""
from __future__ import annotations

import time
from typing import TYPE_CHECKING

from yggdrasil import inventory as inv_mod
from yggdrasil import skills as skills_mod
from commands.registry import CommandRegistry
from yggdrasil.mob_spawn import is_mob_alive

if TYPE_CHECKING:
    from yggdrasil.engine_host import EngineHost


def _get_angra(host):
    return host.get("angra") if host is not None else None


def _pluralize_pt(word: str) -> str:
    """Plural PT heurístico. Cobre ~80% dos nomes de item (1-3 tokens).

    Regras (binding input 2026-08-23 — fallback quando `name_plural` e
    `short_plural` não existem):
    - termina em "a" / "á" / "ã" → troca por "as" (faca → facas)
    - termina em "o" / "ó" / "õ" → troca por "os" (escudo → escudos)
    - termina em "e" / "é" / "ê" → troca por "es" (capuz → capuzes? não — vê)
    - termina em "l" → troca por "is" (anel → anéis, papel → papéis)
    - termina em "r" / "s" / "z" → troca por "es" (pão → pães? não — vê)
    - termina em "m" → troca por "ns" (homem → homens)
    - senão → sufixo "s" (couro → couros, item → itens, espada → espadas)

    Pluralização PT é cheia de exceções. Esta heurística cobre o
    vocabulário usado em items de Limbo/Valedouro, não pretende ser
    completa. Para palavras fora do padrão, o autor do blueprint deve
    preencher `name_plural` ou `short_plural`.
    """
    if not word:
        return word
    # Pluraliza só a PRIMEIRA palavra (substantivo principal).
    # "faca de cozinha" → "facas de cozinha" (só "faca" pluraliza).
    parts = word.split(" ", 1)
    head = parts[0]
    tail = (" " + parts[1]) if len(parts) > 1 else ""
    lower = head.lower()
    if lower.endswith(("a", "á", "ã")):
        new_head = head[:-1] + "as"
    elif lower.endswith(("o", "ó", "õ")):
        new_head = head[:-1] + "os"
    elif lower.endswith(("e", "é", "ê")):
        # "capuz" → "capuzes", "noite" → "noites" — sufixo es
        new_head = head + "s"
    elif lower.endswith("l"):
        # "papel" → "papeis", "anzol" → "anzóis" — simplificado pra "is"
        new_head = head[:-1] + "is"
    elif lower.endswith(("r", "s", "z")):
        new_head = head + "es"
    elif lower.endswith("m"):
        # "homem" → "homens"
        new_head = head[:-1] + "ns"
    else:
        new_head = head + "s"
    return new_head + tail


# Materials de station (infinite_materials) são renderizados com qty alta
# suficiente pra nunca falhar a checagem de "tem o suficiente?".
INFINITE_MATERIAL_QTY = 999


def _craft_error_message(session, result: dict) -> str:
    """Traduz o `reason` retornado pelo try_craft() via session.t().

    O craft.py não tem acesso ao i18n (não tem session/lang), então retorna
    só o `reason` (string) + params. Esta função monta a mensagem bilíngue.
    Fallback: se a key não existe, usa `result.get("message")` ou um genérico.
    """
    return _i18n_reason_message(session, "craft", result)


def _i18n_reason_message(session, domain: str, result: dict) -> str:
    """Traduz um `result` com `reason` (e params) via session.t().

    domain: "craft" | "gather" | "skin" — vira "<domain>.error.<reason>"
    Fallback: se a key não existe, usa `result.get("message")` ou um genérico.
    """
    reason = result.get("reason", "unknown")
    key = f"{domain}.error.{reason}"
    template = session.t(key)
    if not template or template == "":
        legacy = result.get("message")
        if legacy:
            return legacy
        return session.t("commands.error")
    try:
        return template.format(**{k: v for k, v in result.items() if k not in ("ok", "reason", "used", "roll")})
    except (KeyError, IndexError):
        return template


def _is_gatherable(node: dict) -> bool:
    """True se o node pode ser alvo de `gather`.

    Critérios:
        - kind == "gatherable" (legado)
        - gather.enabled (novo)
        - infinite_materials (estação com materiais infinitos, ex: forno com farinha)
    """
    if node.get("kind") == "gatherable":
        return True
    if node.get("gather", {}).get("enabled"):
        return True
    if node.get("infinite_materials"):
        return True
    return False


def _find_gatherable(node_loader, room_vnum, query):
    """Encontra um node gatherable na sala por nome/alias. Sem query → primeiro."""
    gatherables = [n for n in node_loader.get_in_room(room_vnum) if _is_gatherable(n)]
    if not gatherables:
        return None
    if not query:
        return gatherables[0]
    query = query.lower()
    for n in gatherables:
        names = [
            n.get("name", {}).get("pt", "").lower(),
            n.get("name", {}).get("en", "").lower(),
        ]
        aliases = [a.lower() for a in n.get("aliases", [])]
        if query in names or query in aliases:
            return n
    return None


def _match_recipe(recipes: list[dict], query: str) -> dict | None:
    """Acha uma recipe por VNUM, índice numérico, alias legado ou nome PT/EN.

    - "1" → recipes[0] (índice 1-based)
    - "E010101010001" → VNUM canônico
    - "fruit_tart" → alias legado de compatibilidade
    - "torta" → match em name.pt ou name.en
    """
    if not query:
        return None
    # Índice numérico
    if query.isdigit():
        idx = int(query) - 1
        if 0 <= idx < len(recipes):
            return recipes[idx]
        return None
    # Match por VNUM canônico ou alias legado
    for r in recipes:
        refs = [r.get("vnum", ""), r.get("id", ""), *(r.get("legacy_ids") or [])]
        if any(isinstance(ref, str) and ref.lower() == query for ref in refs):
            return r
    # Match por nome (substring, em PT ou EN)
    q = query.lower()
    for r in recipes:
        for lang in ("pt", "en"):
            name = r.get("name", {}).get(lang, "").lower()
            if name and q in name:
                return r
    return None


def _available_craft_styles(session, recipe: dict) -> list[dict]:
    """Lista o padrão e os estilos adicionais conhecidos para uma receita."""
    styles = recipe.get("styles") or {}
    default_id = recipe.get("default_style")
    available: list[dict] = []
    for style_id, style in styles.items():
        if style_id == default_id or skills_mod.knows_craft_style(session._tag_store, session.entity_id, style_id):
            available.append({"id": style_id, **style})
    return available


def _match_craft_style(styles: list[dict], query: str) -> dict | None:
    query = query.strip()
    if not query:
        return None
    if query.isdigit():
        index = int(query) - 1
        return styles[index] if 0 <= index < len(styles) else None
    lowered = query.lower()
    for style in styles:
        refs = [style.get("id", ""), *(style.get("aliases") or [])]
        name = style.get("name", {})
        refs.extend([name.get("pt", ""), name.get("en", "")])
        if any(isinstance(ref, str) and (ref.lower() == lowered or lowered in ref.lower()) for ref in refs):
            return style
    return None


async def _craft_ask_for_style(session, recipe: dict) -> None:
    styles = _available_craft_styles(session, recipe)
    await session.write_line("Escolha o estilo de fabricação:")
    for index, style in enumerate(styles, 1):
        name = session.pick(style.get("name", {}), session.lang)
        await session.write_line(f"  {index}. {name} [{style.get('id', '')}]")


async def _craft_state_machine(session, eng, args):
    """Gerencia o modo forja stateful.

    Assume `eng is not None` (chamador é cmd_craft, que já checa). Defensivo
    contra chamada externa adicionando early-return se angra sumiu.
    """
    if eng is None:
        session.craft_state = None
        return await session.write_line(session.t("angra.unavailable"))
    state = getattr(session, "craft_state", None)
    if state is None:
        recipes = eng.list_recipes(session.entity_id)
        if not recipes:
            return await session.write_line(session.t("craft.no_recipes"))
        if not args:
            # Sem args: lista recipes numeradas e deixa state em "select_recipe"
            await session.write_line(session.t("craft.list_header"))
            for i, r in enumerate(recipes, 1):
                name = session.pick(r.get("name", {}), session.lang)
                await session.write_line(
                    session.t("craft.list_line", num=i, name=name, id=r.get("vnum", r.get("id", "")))
                )
            await session.write_line(session.t("craft.list_prompt"))
            session.craft_state = {"step": "select_recipe"}
            return
        query = " ".join(args).lower()
        chosen = _match_recipe(recipes, query)
        if chosen is None:
            return await session.write_line(session.t("craft.recipe_not_found", query=query))
        session.craft_state = {
            "step": "select_slot",
            "recipe_vnum": chosen.get("vnum", chosen["id"]),
            "slot_index": 0,
            "slot_choices": {},
        }
        return await _craft_ask_for_slot(session, eng, chosen)

    if args and args[0].lower() in ("cancelar", "cancel", "sair"):
        session.craft_state = None
        return await session.write_line(session.t("craft.cancelled"))

    if state["step"] == "select_recipe":
        query = " ".join(args).lower() if args else ""
        recipes = eng.list_recipes(session.entity_id)
        chosen = _match_recipe(recipes, query)
        if chosen is None:
            session.craft_state = None
            return await session.write_line(session.t("craft.recipe_not_found", query=query))
        state["recipe_vnum"] = chosen.get("vnum", chosen["id"])
        state["step"] = "select_slot"
        state["slot_index"] = 0
        state["slot_choices"] = {}
        return await _craft_ask_for_slot(session, eng, chosen)

    if state["step"] == "select_slot":
        if session._recipe_loader is None:
            session.craft_state = None
            return await session.write_line(session.t("commands.error"))
        recipe_ref = state.get("recipe_vnum", state.get("recipe_id", ""))
        recipe = session._recipe_loader.get(recipe_ref)
        if recipe is None:
            session.craft_state = None
            return await session.write_line(session.t("craft.recipe_not_found", query=recipe_ref))
        inputs = recipe.get("inputs", [])
        idx = state["slot_index"]
        if idx >= len(inputs):
            state["step"] = "confirm"
            return await _craft_show_summary(session, eng, recipe, state["slot_choices"])
        slot = inputs[idx]["slot"]
        cat = inputs[idx].get("category", "any")
        qty = int(inputs[idx].get("qty", 1))
        candidates = _list_craft_candidates(session, cat)
        if not candidates:
            session.craft_state = None
            return await session.write_line(session.t("craft.no_materials_in_category", cat=cat))
        query = " ".join(args) if args else ""
        chosen_mat = None
        if query.isdigit():
            n = int(query) - 1
            if 0 <= n < len(candidates):
                chosen_mat = candidates[n]
        elif query:
            # Só tenta match se query não-vazia. Senão Enter vazio escolheria
            # o primeiro material (porque "" é substring de qualquer string).
            q = query.lower()
            for c in candidates:
                nm = c.get("name", {}).get("pt", "").lower()
                nm_en = c.get("name", {}).get("en", "").lower()
                if q == nm or q == nm_en or q in nm or q in nm_en:
                    chosen_mat = c; break
        if chosen_mat is None:
            # Mensagem contextual: query vazia = "precisa escolher" vs "não achei"
            if query:
                return await session.write_line(session.t("craft.bad_material_choice", query=query))
            return await session.write_line(session.t("craft.ask_slot_pick", slot=slot, qty=qty))
        # Material de station (∞) é sempre suficiente. Inventário precisa checar qty.
        if not chosen_mat.get("_from_station") and int(chosen_mat.get("qty", 0)) < qty:
            return await session.write_line(
                session.t("craft.not_enough",
                          have=chosen_mat.get("qty", 0), need=qty,
                          name=chosen_mat.get("name", {}).get("pt", ""))
            )
        state["slot_choices"][slot] = chosen_mat["vnum"]
        if chosen_mat.get("_from_station"):
            state.setdefault("slot_sources", {})[slot] = True
        state["slot_index"] += 1
        if state["slot_index"] >= len(inputs):
            styles = _available_craft_styles(session, recipe)
            if len(styles) > 1:
                state["step"] = "select_style"
                return await _craft_ask_for_style(session, recipe)
            state["style_id"] = recipe.get("default_style")
            state["step"] = "confirm"
            return await _craft_show_summary(session, eng, recipe, state["slot_choices"])
        return await _craft_ask_for_slot(session, eng, recipe)

    if state["step"] == "select_style":
        if session._recipe_loader is None:
            session.craft_state = None
            return await session.write_line(session.t("commands.error"))
        recipe_ref = state.get("recipe_vnum", state.get("recipe_id", ""))
        recipe = session._recipe_loader.get(recipe_ref)
        if recipe is None:
            session.craft_state = None
            return await session.write_line(session.t("craft.recipe_not_found", query=recipe_ref))
        chosen_style = _match_craft_style(
            _available_craft_styles(session, recipe), " ".join(args).strip()
        )
        if chosen_style is None:
            return await _craft_ask_for_style(session, recipe)
        state["style_id"] = chosen_style["id"]
        state["step"] = "confirm"
        return await _craft_show_summary(session, eng, recipe, state["slot_choices"])

    if state["step"] == "confirm":
        query = " ".join(args).lower() if args else ""
        if query not in ("sim", "s", "yes", "y"):
            session.craft_state = None
            return await session.write_line(session.t("craft.cancelled"))
        if session._recipe_loader is None:
            session.craft_state = None
            return await session.write_line(session.t("commands.error"))
        recipe_ref = state.get("recipe_vnum", state.get("recipe_id", ""))
        recipe = session._recipe_loader.get(recipe_ref)
        if recipe is None:
            session.craft_state = None
            return await session.write_line(session.t("craft.recipe_not_found", query=recipe_ref))
        result = eng.craft(
            session.entity_id, recipe_ref, state["slot_choices"], session.current_room, state.get("style_id"),
        )
        session.craft_state = None
        if not result.get("ok"):
            return await session.write_line(_craft_error_message(session, result))
        await eng.emit_result(
            "craft_success", session.entity_id, result,
            context={"recipe_id": recipe_ref, "recipe_vnum": recipe_ref, "room": session.current_room},
        )
        out_name = result.get("output_name", "item")
        await session.write_line(session.t("craft.success", name=out_name))
        if result.get("output_description"):
            await session.write_line(session.t("craft.output_description", desc=result["output_description"]))
        if result.get("leveled_up"):
            skill_name = recipe.get("skill_required", "")
            if skill_name:
                lv = skills_mod.get_level(session._tag_store, session.entity_id, skill_name)
                await session.write_line(session.t("craft.skill_levelup", skill=skill_name, level=lv))


async def _craft_ask_for_slot(session, eng, recipe):
    inputs = recipe.get("inputs", [])
    idx = session.craft_state["slot_index"]
    inp = inputs[idx]
    slot = inp.get("slot", "?")
    cat = inp.get("category", "any")
    qty = int(inp.get("qty", 1))
    label = inp.get(f"label_{session.lang}", inp.get("label_pt", slot))
    candidates = _list_craft_candidates(session, cat)
    if not candidates:
        session.craft_state = None
        return await session.write_line(session.t("craft.no_materials_in_category", cat=cat))
    await session.write_line(session.t("craft.ask_slot", slot=slot, label=label, qty=qty))
    for i, c in enumerate(candidates, 1):
        nm = session.pick(c.get("name", {}), session.lang)
        if c.get("_from_station"):
            # Sufixo "(do forno)" pra materials de station — material com qty infinita
            from_label = session.t("craft.from_station")
            await session.write_line(f"    {i}. {nm} {from_label}\r\n")
        else:
            await session.write_line(session.t("craft.option_line", num=i, name=nm, qty=c.get("qty", 0)))


def _list_craft_candidates(session, category: str) -> list[dict]:
    """Lista candidatos de material: inventário do player + infinite_materials das stations na sala.

    Materials vindos de stations são marcados com `_from_station=True` e têm
    qty infinita (renderizada como "do forno" / "from the oven" no output).
    O try_craft detecta via `_get_room_station_infinite_materials` se o material
    vem da station e pula a checagem de inventário + o consumo.
    """
    candidates = list(inv_mod.Inventory.list_all_by_category(
        session._tag_store, session.entity_id, category,
        object_loader=session._object_loader,
        material_loader=session._material_loader,
    ))
    # Acumula infinite_materials das stations na sala atual
    if session._node_loader is not None and session._material_loader is not None:
        for node in session._node_loader.get_in_room(session.current_room):
            if node.get("kind") != "station":
                continue
            for mat_vnum in (node.get("infinite_materials") or {}).keys():
                # Evita duplicar se o player já tem no inventário
                if any(c.get("vnum") == mat_vnum for c in candidates):
                    continue
                mat_bp = session._material_loader.get(mat_vnum)
                if mat_bp is None:
                    continue
                if mat_bp.get("category") != category:
                    continue
                candidates.append({
                    "vnum": mat_vnum,
                    "qty": INFINITE_MATERIAL_QTY,
                    "name": mat_bp.get("name", {}),
                    "name_plural": mat_bp.get("name_plural", {}),
                    "_from_station": True,
                })
    return candidates


async def _craft_show_summary(session, eng, recipe, slot_choices):
    inputs = recipe.get("inputs", [])
    await session.write_line(session.t("craft.summary_header"))
    for inp in inputs:
        slot = inp.get("slot", "?")
        label = inp.get(f"label_{session.lang}", inp.get("label_pt", slot))
        vnum = slot_choices.get(slot, "?")
        bp = session._material_loader.get(vnum) if session._material_loader else None
        nm = session.pick(bp.get("name", {}), session.lang) if bp else vnum
        await session.write_line(session.t("craft.summary_line", label=label, name=nm))
    await session.write_line(session.t("craft.confirm_prompt"))


def register(registry: CommandRegistry, host: "EngineHost | None" = None) -> None:
    """Registra os comandos do Angra: gather, skin, craft, study, inventory, recipes."""
    async def cmd_gather(session, args):
        """Coleta recursos de um node gatherable na sala. Chama `try_gather()` do engine."""
        eng = _get_angra(host)
        if eng is None:
            return await session.write_line(session.t("angra.unavailable"))
        query = args[0] if args else ""
        node = _find_gatherable(session._node_loader, session.current_room, query)
        if node is None:
            return await session.write_line(session.t("gather.nothing_here"))
        # Usa tempo real (segundos) pra cooldown funcionar entre chamadas
        current_tick = time.time()
        result = eng.gather(session.entity_id, node.get("vnum", ""), current_tick=current_tick)
        if not result.get("ok"):
            return await session.write_line(_i18n_reason_message(session, "gather", result))
        await eng.emit_result(
            "gather_success", session.entity_id, result, tick=int(current_tick),
            context={"node_vnum": node.get("vnum", ""), "room": session.current_room},
        )
        corruption_cfg = node.get("angra_corruption") or {}
        if isinstance(corruption_cfg, dict):
            corruption = eng.apply_corruption(
                session.entity_id,
                amount=int(corruption_cfg.get("amount", 0) or 0),
                duration_seconds=int(corruption_cfg.get("duration_seconds", 0) or 0),
                source=str(corruption_cfg.get("source", node.get("vnum", "resource"))),
                now=current_tick,
            )
            if corruption.get("applied"):
                await eng.emit_corruption(
                    session.entity_id,
                    corruption,
                    tick=int(current_tick),
                    context={"node_vnum": node.get("vnum", ""), "room": session.current_room},
                )
                await session.write_line("Uma corrupção fria se prende à sua pele.\r\n")
        mat_vnum = result.get("material_vnum", "")
        qty = result.get("qty", 1)
        mat_bp = session._material_loader.get(mat_vnum) if session._material_loader else None
        if mat_bp is not None:
            mat_name = session.pick(mat_bp.get("name", {}), session.lang)
            plural_name = session.pick(mat_bp.get("name_plural", {}), session.lang)
            name_to_show = plural_name if qty > 1 else mat_name
            await session.write_line(session.t("gather.success", qty=qty, name=name_to_show))
        if result.get("leveled_up"):
            lv = skills_mod.get_level(session._tag_store, session.entity_id, "gather")
            await session.write_line(session.t("gather.skill_levelup", level=lv))

    async def cmd_skin(session, args):
        """Esfola um cadáver de mob morto (yield: couro, meat, etc., via `try_skin`).

        Resolução (binding input 2026-08-24):
          1. Se query casa com um mob vivo da sala → "must_kill_first".
          2. Se query casa com um mob morto da sala (sem corpse) → skin direto.
          3. Se query casa com um corpse → puxa o mob_vnum do corpse.of e skina.
          4. Sem query → primeiro mob morto OU corpse da sala.
        """
        eng = _get_angra(host)
        if eng is None:
            return await session.write_line(session.t("angra.unavailable"))
        query = args[0] if args else ""

        from engines.izanami.corpse import corpse_metadata, get_corpse_in_room

        def _resolve_corpse(needle: str) -> tuple[str, str] | None:
            """Tenta achar um corpse na sala cujo conjunto de aliases
            (cadáver, nome do mob, aliases do mob) case com `needle`.
            Retorna (mob_vnum, corpse_id) ou None."""
            if not needle:
                return None
            from commands._helpers import parse_ordinal
            from yggdrasil import component as component_mod
            ordinal, word = parse_ordinal(needle)
            word = word.casefold()
            matches: list[tuple[str, str]] = []
            for cid in get_corpse_in_room(session._tag_store, session.current_room):
                corpse = corpse_metadata(session._tag_store, cid) or {}
                fallen = str(corpse.get("of", ""))
                mob_comp = component_mod.get(session._tag_store, fallen, "Mob")
                if mob_comp is None:
                    continue
                fallen_vnum = str(mob_comp.get("vnum", fallen))
                blueprint = session._mob_loader.get(fallen_vnum) if session._mob_loader else None
                bp_name = (blueprint or {}).get("name", {})
                names = [str(bp_name.get("pt", "")), str(bp_name.get("en", ""))] if isinstance(bp_name, dict) else [str(bp_name)]
                aliases = [
                    "cadáver", "cadaver", "corpse", "corpo",
                    *(f"cadáver de {n}" for n in names if n),
                    *(f"cadaver de {n}" for n in names if n),
                    *names,
                    *[str(a) for a in (blueprint or {}).get("aliases", [])],
                ]
                if any(word == v.casefold() or (v and word in v.casefold()) for v in aliases if v):
                    matches.append((fallen_vnum, cid))
            if len(matches) >= ordinal:
                return matches[ordinal - 1]
            return None

        mob_vnum: str | None = None
        corpse_id: str = ""
        # 1) query casa com mob vivo da sala? (mostra must_kill_first)
        if query and session._mob_loader is not None:
            mob_bp = session._mob_loader.find_by_name(session.current_room, query)
            if mob_bp is not None:
                v = str(mob_bp.get("vnum", ""))
                if is_mob_alive(session._tag_store, v):
                    return await session.write_line(session.t("skin.must_kill_first"))
                mob_vnum = v
        # 2) query casa com um corpse? (sem hardcode por corpo — usa o mob.of)
        if mob_vnum is None and query:
            resolved = _resolve_corpse(query)
            if resolved is not None:
                mob_vnum, corpse_id = resolved
        # 3) sem query → primeiro corpse da sala, ou primeiro mob morto
        if mob_vnum is None:
            corpses = get_corpse_in_room(session._tag_store, session.current_room)
            if corpses:
                # Pega o mob_vnum do primeiro corpse
                first = corpse_metadata(session._tag_store, corpses[0]) or {}
                fallen = str(first.get("of", ""))
                from yggdrasil import component as component_mod
                mob_comp = component_mod.get(session._tag_store, fallen, "Mob")
                if mob_comp is not None:
                    mob_vnum = str(mob_comp.get("vnum", fallen))
                    corpse_id = corpses[0]
            else:
                # Sem corpses → cai pro mob morto direto
                for m in (session._mob_loader.get_in_room(session.current_room) if session._mob_loader else []):
                    if m.get("vnum") and not is_mob_alive(session._tag_store, m.get("vnum", "")):
                        mob_vnum = str(m.get("vnum", "")); break
        if mob_vnum is None:
            return await session.write_line(session.t("skin.nothing_here"))
        # Se o mob está morto mas não tem corpse na sala (morto sem ter virado
        # corpse — fallback), tenta achar o corpse pelo of
        if not corpse_id:
            from yggdrasil import component as component_mod
            for cid in get_corpse_in_room(session._tag_store, session.current_room):
                corpse = corpse_metadata(session._tag_store, cid) or {}
                if str(corpse.get("of", "")) == mob_vnum or str(corpse.get("of", "")).endswith(mob_vnum):
                    corpse_id = cid
                    break
        result = eng.skin(session.entity_id, mob_vnum, current_tick=time.time(), corpse_id=corpse_id)
        if not result.get("ok"):
            return await session.write_line(_i18n_reason_message(session, "skin", result))
        await eng.emit_result(
            "skin_success", session.entity_id, result,
            context={"mob_vnum": mob_vnum, "room": session.current_room},
        )
        if result.get("yields"):
            for y in result["yields"]:
                bp_y = session._material_loader.get(y["vnum"]) if session._material_loader else None
                if bp_y is not None:
                    nm = session.pick(bp_y.get("name", {}), session.lang)
                    await session.write_line(session.t("skin.got_yield", qty=y["qty"], name=nm))

    async def cmd_craft(session, args):
        """Inicia o state machine de craft (escolher receita, ver slots, confirmar, executar)."""
        eng = _get_angra(host)
        if eng is None:
            return await session.write_line(session.t("angra.unavailable"))
        await _craft_state_machine(session, eng, args)

    async def cmd_study(session, args):
        """Estuda uma recipe scroll — adiciona a receita às skills conhecidas do player."""
        if not args:
            return await session.write_line(session.t("study.no_target"))
        query = " ".join(args)
        inv = inv_mod.Inventory._inv(session._tag_store, session.entity_id)
        if inv is None:
            return await session.write_line(session.t("study.nothing"))
        for it in inv.get("items", []):
            vnum = it.get("vnum", "")
            bp = session._object_loader.get(vnum) if session._object_loader else None
            if bp is None or not (bp.get("is_recipe") or bp.get("is_craft_style")):
                continue
            name_pt = bp.get("name", {}).get("pt", "").lower()
            name_en = bp.get("name", {}).get("en", "").lower()
            if query.lower() in name_pt or query.lower() in name_en or query.lower() == vnum.lower():
                if bp.get("is_craft_style"):
                    style_id = bp.get("craft_style_id", "")
                    learned = style_id and skills_mod.learn_craft_style(session._tag_store, session.entity_id, style_id)
                    label = session.pick(bp.get("name", {}), session.lang)
                    if learned:
                        return await session.write_line(f"Você aprendeu o estilo {label}.")
                    return await session.write_line(f"Você já conhece o estilo {label}.")
                recipe_ref = bp.get("recipe_vnum") or bp.get("recipe_id", "")
                if recipe_ref and session._recipe_loader is not None:
                    recipe = session._recipe_loader.get(recipe_ref)
                    if recipe is not None:
                        # Usa nome da RECEITA (não do pergaminho)
                        recipe_name = session.pick(recipe.get("name", {}), session.lang)
                        recipe_vnum = str(recipe.get("vnum") or recipe_ref)
                        learned = skills_mod.learn_recipe(session._tag_store, session.entity_id, recipe_vnum)
                        if learned:
                            return await session.write_line(
                                session.t("study.learned", name=recipe_name, id=recipe_vnum)
                            )
                        return await session.write_line(
                            session.t("study.already_known", name=recipe_name, id=recipe_vnum)
                        )
        await session.write_line(session.t("study.not_found", query=query))

    async def cmd_inventory(session, args):
        """Mostra inventário do player: itens, contêineres, peso, slots."""
        inv = inv_mod.Inventory._inv(session._tag_store, session.entity_id)
        if inv is None:
            return await session.write_line(session.t("inv.empty"))
        body_slots = int(inv.get("body_slots", 10))
        used = inv_mod.Inventory.body_used_slots(session._tag_store, session.entity_id)
        total = inv_mod.Inventory.body_total_slots(session._tag_store, session.entity_id, session._object_loader)
        weight_cur = inv_mod.Inventory.body_used_weight(session._tag_store, session.entity_id, session._object_loader)
        weight_max = inv_mod.Inventory.body_max_weight(session._tag_store, session.entity_id)
        await session.write_line(session.t("inv.header"))
        await session.write_line(session.t("inv.slots", used=used, total=total, base=body_slots))
        await session.write_line(session.t("inv.weight", current=weight_cur, max=weight_max))
        items = inv_mod.Inventory.get_items(session._tag_store, session.entity_id, None)
        containers = inv_mod.Inventory.list_containers_in(session._tag_store, session.entity_id, None)
        if items:
            await session.write_line(session.t("inv.items_header"))
            for it in items:
                vnum = it.get("vnum", "")
                qty = int(it.get("qty", 1))
                bp = None
                if session._object_loader:
                    bp = session._object_loader.get(vnum)
                if bp is None and session._material_loader:
                    bp = session._material_loader.get(vnum)
                if bp is not None:
                    # Nome: dinâmico (crafted) ou blueprint.
                    # Binding input 2026-08-23: o inventário usa `short` (1-3 palavras,
                    # sem artigo) em vez de `name` (que vem com "um/uma" e é verbose
                    # pra listagem). Fallback: `name` (legado).
                    crafted_id = it.get("crafted_id")
                    name = None
                    if crafted_id:
                        crafted = inv_mod.Inventory.get_crafted_item(
                            session._tag_store, session.entity_id, crafted_id,
                        )
                        if crafted and crafted.get("name"):
                            name = crafted["name"]
                    if name is None:
                        # Prioriza `short` (sem artigo). Se não tiver, cai pro `name` legado.
                        short_dict = bp.get("short")
                        if short_dict and session.pick(short_dict, session.lang):
                            name = session.pick(short_dict, session.lang)
                        else:
                            name = session.pick(bp.get("name", {}), session.lang)
                    # Plural: tenta `name_plural` legado, depois `short_plural`, depois
                    # heurística simples PT (sufixo s).
                    plural = session.pick(bp.get("name_plural", {}), session.lang) or ""
                    if not plural and qty > 1:
                        short_plural_dict = bp.get("short_plural")
                        if short_plural_dict and session.pick(short_plural_dict, session.lang):
                            plural = session.pick(short_plural_dict, session.lang)
                    if not plural and qty > 1:
                        plural = _pluralize_pt(name)
                    nm = plural if (qty > 1 and plural) else name
                    if it.get("_is_container"):
                        await session.write_line(session.t("inv.container_line", name=nm, slots=bp.get("slot_count", 0)))
                    else:
                        await session.write_line(session.t("inv.item_line", qty=qty, name=nm))
        for c in containers:
            eid = c.get("entity_id", "")
            cont_items = inv_mod.Inventory.get_items(session._tag_store, session.entity_id, eid)
            cont_slots = int(c.get("slot_count", 0))
            used_cont = len(cont_items)
            bp = session._object_loader.get(c.get("vnum", "")) if session._object_loader else None
            cname = session.pick(bp.get("name", {}), session.lang) if bp else "container"
            await session.write_line(session.t("inv.container_summary", name=cname, used=used_cont, total=cont_slots))
        if not items and not containers:
            await session.write_line(session.t("inv.empty_body"))

    async def cmd_recipes(session, args):
        """Lista as receitas que o player conhece (aprendidas via scrolls/estudo)."""
        known = skills_mod.list_known_recipes(session._tag_store, session.entity_id)
        if not known:
            return await session.write_line(session.t("recipes.none"))
        await session.write_line(session.t("recipes.header", count=len(known)))
        for i, recipe_ref in enumerate(known, 1):
            r = session._recipe_loader.get(recipe_ref) if session._recipe_loader else None
            if r is None: continue
            name = session.pick(r.get("name", {}), session.lang)
            await session.write_line(session.t("recipes.line", num=i, name=name, id=r.get("vnum", recipe_ref)))

    registry.register("gather", cmd_gather, aliases=["gather"], domain="angra")
    registry.register("skin", cmd_skin, aliases=["skin"], domain="angra")
    registry.register("craft", cmd_craft, aliases=["craft"], domain="angra")
    registry.register("study", cmd_study, aliases=["study"], domain="angra")
    registry.register("inventory", cmd_inventory, aliases=["inventory"], domain="items")
    registry.register("recipes", cmd_recipes, aliases=["recipes"], domain="angra")


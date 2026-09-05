"""Comandos de look / examine."""
from __future__ import annotations

import json
from typing import TYPE_CHECKING, Any

from yggdrasil import component as component_mod
from shared.live_state import load_json
from yggdrasil import inventory as inv_mod
from commands.registry import CommandRegistry
from yggdrasil.mob_spawn import is_mob_alive
from commands._helpers import find_mob_in_room, find_npc_in_room, live_mobs_in_room, live_npcs_in_room, parse_ordinal

if TYPE_CHECKING:
    from yggdrasil.engine_host import EngineHost


def _describe_text(bp: dict[str, Any]) -> dict[str, str]:
    """Resolve a descrição de examine com prioridade (binding 2026-08-24):

    1. `long description` (PT) — prosa nova primária
    2. `flavor` (PT) — override custom opcional
    3. `long` (legado, dict i18n)
    4. `description` (legado, dict i18n)

    Retorna sempre um dict {lang: text} (possivelmente vazio).
    """
    if not isinstance(bp, dict):
        return {}
    long_desc = bp.get("long description")
    if isinstance(long_desc, dict) and (long_desc.get("pt") or long_desc.get("en")):
        return long_desc
    flavor = bp.get("flavor")
    if isinstance(flavor, dict) and (flavor.get("pt") or flavor.get("en")):
        return flavor
    long = bp.get("long")
    if isinstance(long, dict) and (long.get("pt") or long.get("en")):
        return long
    desc = bp.get("description")
    if isinstance(desc, dict):
        return desc
    return {}


def _find_inventory_item(session, query: str) -> dict | None:
    """Procura um item no inventário do player (body + containers) por nome/alias.

    Returns um dict com bp (blueprint), vnum, qty, is_crafted, is_stackable,
    name_dict (usa crafted_name se for crafted), desc_dict.
    """
    if not query or session._object_loader is None:
        return None
    from yggdrasil import inventory as inv
    from yggdrasil import component as component_mod
    import json as _json
    inv_data = inv.Inventory._inv(session._tag_store, session.entity_id)
    if inv_data is None:
        return None
    # Carrega CraftedItems pra nome dinâmico
    crafted_map: dict[str, dict] = {}
    ci_comp = component_mod.get(session._tag_store, session.entity_id, "CraftedItems")
    if ci_comp is not None:
        try:
            for ci in _json.loads(ci_comp.tags.get("items", "") or "[]"):
                cid = ci.get("crafted_id", "")
                if cid:
                    crafted_map[cid] = ci
        except Exception:
            pass
    ordinal, needle = parse_ordinal(query)
    q = needle.lower()
    matches: list[dict] = []
    for it in inv_data.get("items", []):
        vnum = it.get("vnum", "")
        bp_obj = session._object_loader.get(vnum)
        bp_mat = None
        if bp_obj is None and session._material_loader is not None:
            bp_mat = session._material_loader.get(vnum)
        bp = bp_obj or bp_mat
        if bp is None:
            continue
        crafted_id = it.get("crafted_id")
        crafted = crafted_map.get(crafted_id) if crafted_id else None
        if crafted and crafted.get("name"):
            cn = crafted["name"]
            name_dict = cn if isinstance(cn, dict) else {"en": str(cn), "pt": str(cn)}
        else:
            name_dict = bp.get("name", {})
        if isinstance(name_dict, dict):
            name_en = name_dict.get("en", "").lower()
            name_pt = name_dict.get("pt", "").lower()
        else:
            name_en = str(name_dict).lower()
            name_pt = ""
        aliases = [a.lower() for a in bp.get("aliases", [])]
        if (q == name_en or q == name_pt or q == vnum.lower() or q in aliases
                or (name_en and q in name_en)
                or (name_pt and q in name_pt)):
            if crafted and crafted.get("description"):
                cd = crafted["description"]
                desc_dict = cd if isinstance(cd, dict) else {"en": str(cd), "pt": str(cd)}
            else:
                desc_dict = bp.get("description", {})
            matches.append({"bp": bp, "vnum": vnum, "qty": int(it.get("qty", 1)),
                            "is_crafted": bool(crafted_id), "crafted_id": crafted_id,
                            "entry": dict(it), "is_stackable": it.get("is_stackable", True),
                            "name_dict": name_dict, "desc_dict": desc_dict,
                            "quality": ((crafted or {}).get("metadata") or {}).get("quality", {})})
    return matches[ordinal - 1] if len(matches) >= ordinal else None


def _corpse_contents(session: Any, corpse: dict[str, Any]) -> list[str]:
    """Converte os pertences remanescentes de um cadáver em nomes legíveis."""
    try:
        possessions = json.loads(str(corpse.get("possessions", "") or "{}"))
    except (TypeError, json.JSONDecodeError):
        possessions = {}
    if not isinstance(possessions, dict):
        return []

    def entries(group: str) -> list[dict[str, Any]]:
        tags = possessions.get(group, {})
        if not isinstance(tags, dict):
            return []
        try:
            decoded = json.loads(str(tags.get("items", "") or "[]"))
        except (TypeError, json.JSONDecodeError):
            return []
        return [item for item in decoded if isinstance(item, dict)] if isinstance(decoded, list) else []

    def item_name(item: dict[str, Any], *, crafted: bool) -> str:
        raw_name = item.get("name") if crafted else None
        if isinstance(raw_name, dict):
            name = session.pick(raw_name, session.lang)
        else:
            name = str(raw_name or "")
        if name:
            return name
        vnum = str(item.get("vnum", ""))
        blueprint = session._object_loader.get(vnum) if getattr(session, "_object_loader", None) else None
        if blueprint is None and getattr(session, "_material_loader", None) is not None:
            blueprint = session._material_loader.get(vnum)
        if blueprint is not None:
            # Prefer `short` (inline display) → fallback to `name`
            return session.pick(blueprint.get("short", blueprint.get("name", {})), session.lang) or "objeto sem nome"
        return "objeto desconhecido"

    content: list[str] = []
    for item in entries("inventory"):
        if item.get("crafted_id"):
            continue
        quantity = max(1, int(item.get("qty", 1) or 1))
        label = item_name(item, crafted=False)
        content.append(f"{label} ×{quantity}" if quantity > 1 else label)
    for item in entries("crafted"):
        quantity = max(1, int(item.get("qty", 1) or 1))
        label = item_name(item, crafted=True)
        content.append(f"{label} ×{quantity}" if quantity > 1 else label)
    return content


def _describe_target(session, room_vnum: str, query: str):
    if not query:
        return None
    # Personagem: outro player na mesma sala (resolve ANTES de mob pra
    # permitir examinar o personagem por nome/alias).
    if getattr(session, "_session_registry", None) is not None:
        from yggdrasil import position as position_mod
        ordinal, needle = parse_ordinal(query)
        q = needle.casefold()
        others = [
            s for s in session._session_registry.in_room(room_vnum)
            if s.entity_id != session.entity_id
            and position_mod.get_position(session._tag_store, s.entity_id) == room_vnum
        ]
        for other in others:
            other_name = (getattr(other, "_character_name", None) or other.entity_id or "").casefold()
            if q == other_name or q in other_name:
                health = component_mod.get(session._tag_store, other.entity_id, "Health")
                return {
                    "type": "player",
                    "vnum": other.entity_id,
                    "name": {"pt": getattr(other, "_character_name", other.entity_id),
                             "en": getattr(other, "_character_name", other.entity_id)},
                    "description": {},  # personagens não têm descrição estática
                    "flavor": {},
                    "hp": int(health.get("hp", 0)) if health else 0,
                    "max_hp": int(health.get("max_hp", 0)) if health else 0,
                }
    if session._mob_loader is not None:
        bp = find_mob_in_room(session, room_vnum, query)
        if bp is not None:
            entity_id = str(bp.get("entity_id", ""))
            health = component_mod.get(session._tag_store, entity_id, "Health")
            # `name` no target = SHORT (inline listing) — fallback pra `name` legado.
            # `description` no target = LONG (examine) — fallback pra `description` legado.
            return {
                "type": "mob", "vnum": entity_id,
                "name": bp.get("short", bp.get("name", {})),
                "description": _describe_text(bp),
                "flavor": bp.get("flavor", {}),
                "hp": int(health.get("hp", 0)) if health else 0,
                "max_hp": int(health.get("max_hp", 0)) if health else 0,
                "is_hostile": bool(component_mod.get(session._tag_store, entity_id, "Mob") and component_mod.get(session._tag_store, entity_id, "Mob").get("is_hostile", True)),
            }
    if session._node_loader is not None:
        bp = session._node_loader.find_by_name(room_vnum, query)
        if bp is not None:
            return {
                "type": "node", "vnum": bp.get("vnum", ""),
                "name": bp.get("short", bp.get("name", {})),
                "description": _describe_text(bp),
                "flavor": bp.get("flavor", {}),
                "kind": bp.get("kind", ""),
                "resource": bp.get("resource", ""),
            }
    # Cadáveres são entidades físicas na sala. Aceita "cadáver" e as mesmas
    # palavras-chave que resolviam a criatura enquanto ela estava viva.
    from engines.izanami.corpse import corpse_metadata, get_corpse_in_room
    ordinal, needle = parse_ordinal(query)
    needle = needle.casefold()
    corpse_matches: list[dict[str, Any]] = []
    for corpse_id in get_corpse_in_room(session._tag_store, room_vnum):
        corpse = corpse_metadata(session._tag_store, corpse_id) or {}
        fallen = str(corpse.get("of", "criatura"))
        mob = component_mod.get(session._tag_store, fallen, "Mob")
        fallen_vnum = str(mob.get("vnum", fallen)) if mob is not None else fallen
        fallen_name = session._mob_display_name(fallen_vnum)
        blueprint = session._mob_loader.get(fallen_vnum) if session._mob_loader is not None else None
        bp_name = (blueprint or {}).get("name", {})
        names = [str(bp_name.get("pt", "")), str(bp_name.get("en", ""))] if isinstance(bp_name, dict) else [str(bp_name)]
        aliases = ["cadáver", "cadaver", f"cadáver de {fallen_name}", f"cadaver de {fallen_name}", fallen_name, *names, *[str(alias) for alias in (blueprint or {}).get("aliases", [])]]
        if any(needle == value.casefold() or needle in value.casefold() for value in aliases if value):
            corpse_matches.append({
                "type": "corpse", "vnum": corpse_id,
                "name": {"pt": fallen_name, "en": fallen_name},
                "description": {"pt": f"Os restos de {fallen_name} repousam aqui."},
                "corpse": corpse,
                "loot_query": query,
            })
    if len(corpse_matches) >= ordinal:
        return corpse_matches[ordinal - 1]
    # Inventário: mob/node não acharam, tenta no inv do player
    found = _find_inventory_item(session, query)
    if found is not None:
        bp = found["bp"]
        # Se _find_inventory_item retornou name_dict/desc_dict (de crafted), usa.
        # Senão, usa o blueprint.
        return {
            "type": "item", "vnum": found["vnum"],
            "name": found.get("name_dict") or bp.get("name", {}),
            "description": found.get("desc_dict") or bp.get("description", {}),
            "flavor": bp.get("flavor", {}),
            "category": bp.get("category", "?"),
            "is_crafted": found["is_crafted"],
            "qty": found["qty"],
            "quality": found.get("quality", {}),
        }
    return None


def _format_ground_lore(session, item: dict, blueprint: dict | None, vnum: str) -> str:
    """Gera linha narrativa por item no chão (substitui o formato lista antigo).

    Prioridade (binding input 2026-08-24 — mold unificado):
      1. `short description` (PT) — lore inline escrita (procedural por padrão).
      2. `flavor` (PT) — override custom (só itens icônicos).
      3. Procedural — `look.ground.lore.{f|m}.sg` por categoria/kind.
      4. Fallback simples — `look.ground.{f|m}.{sg|pl}` ("jaz esquecida aqui").

    A escolha entre f/m é feita por heurística na primeira palavra do
    `short` (termina em -a → feminino; -o/-e → masculino; sem pista → "um").
    Pluralização: qty > 1 ou `is_stackable` + qty > 1.
    """
    qty = int(item.get("qty", 1) or 1)
    # Nome display: short (1-3 palavras) → name → vnum
    if blueprint is not None:
        name = session.pick(blueprint.get("short") or blueprint.get("name", {}), session.lang) or vnum
        # short description (PT) — nova lore inline primária
        short_desc = blueprint.get("short description")
        short_desc_text = session.pick(short_desc, session.lang) if isinstance(short_desc, dict) else ""
        # flavor (PT) — override custom opcional
        flavor = blueprint.get("flavor")
        if isinstance(flavor, dict):
            flavor_text = session.pick(flavor, session.lang)
        else:
            flavor_text = ""
    else:
        name = vnum
        short_desc_text = ""
        flavor_text = ""

    # Prioridade 1: short description (lore inline padrão)
    if short_desc_text:
        return session.t("look.ground.flavor", flavor=short_desc_text)
    # Prioridade 2: flavor (override custom pra itens icônicos)
    if flavor_text:
        return session.t("look.ground.flavor", flavor=flavor_text)

    # Gênero: heurística simples na primeira palavra
    first_word = name.split(" ")[0].lower() if name else ""
    # Terminações comuns em PT: -a (faca, espada, tocha, adaga, capa, moca)
    #                       -o (escudo, anel, martelo, pao, capuz, grimorio, colar)
    #                       -e (pode ser ambos)
    if first_word.endswith("a") or first_word.endswith("ã") or first_word.endswith("eira") \
            or first_word in {"adaga", "capa", "mão", "faca", "tocha", "lanterna", "espada",
                              "lâmina", "lança", "machadinha", "frigideira", "panela", "frigideira"}:
        gender = "f"
    else:
        gender = "m"

    plural = qty > 1
    if plural:
        return session.t(f"look.ground.{gender}.pl", qty=qty, name=name)
    # Singular com verbo procedural (escolhe verbo pela categoria + gênero)
    if blueprint is not None:
        cat = str(blueprint.get("category", "")).lower()
        kind = str(blueprint.get("kind", "")).lower()
        # verb_map[f|m]: cada categoria tem o verbo concordando com o gênero.
        # Verbos adverbiais (brilha discretamente, ilumina o chão) são iguais
        # pros dois gêneros.
        # Sub-kind overrides (binding input 2026-08-23): shield NUNCA é "jaz
        # dobrado" (escudo não se dobra — fica pendurado num gancho).
        # Verbos mais específicos primeiro.
        if kind == "shield":
            verb = "pendurada num gancho aqui" if gender == "f" else "pendurado num gancho aqui"
        elif kind == "cloak":
            verb = "cai dobrada sobre uma pedra" if gender == "f" else "cai dobrado sobre uma pedra"
        else:
            verb_map = {
                "food":      {"f": "descansa por aqui",          "m": "descansa por aqui"},
                "tool":      {"f": "foi largada por aqui",       "m": "foi largado por aqui"},
                "weapon":    {"f": "está encostada na parede",   "m": "está encostado na parede"},
                "armor":     {"f": "jaz dobrada no chão",        "m": "jaz dobrado no chão"},
                "trinket":   {"f": "brilha discretamente aqui",  "m": "brilha discretamente aqui"},
                "light":     {"f": "ilumina o chão ao redor",    "m": "ilumina o chão ao redor"},
                "recipe":    {"f": "espera ser lida por alguém", "m": "espera ser lido por alguém"},
                "provision": {"f": "descansa por aqui",          "m": "descansa por aqui"},
                "flavor":    {"f": "jaz por aqui",               "m": "jaz por aqui"},
                "utility":   {"f": "jaz por aqui",               "m": "jaz por aqui"},
            }
            verb = verb_map.get(cat, {}).get(gender, "jaz por aqui")
    else:
        verb = "jaz por aqui"
    return session.t(f"look.ground.lore.{gender}.sg", name=name, verb=verb)


async def _look_room(session):
    """Descreve a sala atual.

    Ordem canônica (binding input do usuário — 2026-08-21):
    1. Título
    2. Descrição
    3. Saídas (exits)
    4. Nós (nodes de coleta)
    5. Itens no chão
    6. Cadáveres
    7. Mobs

    Clima/hora ficam junto com a descrição (linha neutra) por causa da
    densidade visual — ver a emissão após o bloco.
    """
    room_data = session._room_loader.get(session.current_room)
    if room_data is None:
        await session.write_line(session.t("room.not_found"))
        return
    name = session.pick(room_data.get("name", {}), session.lang)
    desc = session.pick(room_data.get("description", {}), session.lang)
    await session.write_line(session.t("look.header", name=name))
    await session.write_line(session.t("look.body", description=desc))
    # 3. Saídas (movido pra cá — antes dos nós, itens, cadáveres, mobs)
    phase = str(session._tag_store.get("WORLD", "kairos.phase", "dawn"))
    unlocked = getattr(session, "_secret_passages", set())
    reputation = load_json("tyr/reputation.json", {}).get(session.entity_id, {})
    civic_state = load_json("citadel/sarn.json", {})
    exits = {
        direction: target for direction, target in session._room_loader.available_exits(room_data).items()
        if session._room_loader.access_status(
            target, phase=phase, unlocked=unlocked, reputation=reputation, civic_state=civic_state
        )[0]
    }
    if exits:
        exit_names = [session.t(f"direction.{d}") for d in sorted(exits.keys())]
        await session.write_line(f"{session.t('exits.label')} {', '.join(exit_names)}")
    else:
        await session.write_line(session.t("exits.none"))
    # 4. Nodes — short (1-3 palavras, sem artigo) em vez de name (binding
    # input 2026-08-23 — mesmo padrão de mobs/itens).
    if session._node_loader is not None:
        for n in session._node_loader.get_in_room(session.current_room):
            short_dict = n.get("short")
            if short_dict and session.pick(short_dict, session.lang):
                nname = session.pick(short_dict, session.lang)
            else:
                nname = session.pick(n.get("name", {}), session.lang)
            await session.write_line(session.t("look.node_line", name=nname))
    # 5. Itens no chão — linha narrativa procedural por item (não lista)
    ground_id = f"GROUND::{session.current_room}"
    ground = inv_mod.Inventory._inv(session._tag_store, ground_id)
    if isinstance(ground, dict):
        for item in ground.get("items", []):
            vnum = str(item.get("vnum", ""))
            blueprint = (session._object_loader.get(vnum) if session._object_loader else None)
            if blueprint is None and session._material_loader is not None:
                blueprint = session._material_loader.get(vnum)
            await session.write_line(_format_ground_lore(session, item, blueprint, vnum))
    # 6. Cadáveres (entidade física de Izanami)
    from engines.izanami.corpse import corpse_metadata, get_corpse_in_room
    corpse_counts: dict[str, int] = {}
    for corpse_id in get_corpse_in_room(session._tag_store, session.current_room):
        corpse = corpse_metadata(session._tag_store, corpse_id)
        fallen = str(corpse.get("of", "criatura"))
        mob = component_mod.get(session._tag_store, fallen, "Mob")
        vnum = str(mob.get("vnum", fallen)) if mob is not None else fallen
        name = session._mob_display_name(vnum)
        key = name.casefold()
        corpse_counts[key] = corpse_counts.get(key, 0) + 1
        selector = name if corpse_counts[key] == 1 else f"{corpse_counts[key]}.{name}"
        # Cadáver em bold bright red — destaque visual.
        await session.write_line(session.t("look.corpse_jaz", name=name, selector=selector))
    # 6b. Outros personagens na sala (só listing — usar `look <nome>` ou
    # `examine <nome>` pra ver detalhes e equipamento)
    if getattr(session, "_session_registry", None) is not None:
        from yggdrasil import position as position_mod
        for other in session._session_registry.in_room(session.current_room):
            if other.entity_id == session.entity_id:
                continue
            if position_mod.get_position(session._tag_store, other.entity_id) != session.current_room:
                continue
            other_name = getattr(other, "_character_name", None) or other.entity_id
            await session.write_line(f"  • {other_name} está aqui.")
    # 7. NPCs (imortais, com história) — listados ANTES dos mobs.
    # Slice 3 (2026-09-05): NPC não é matável; usa descrição curta (sem HP).
    if session._npc_loader is not None:
        for npc_bp in live_npcs_in_room(session, session.current_room):
            npc_name = session.pick(npc_bp.get("short", npc_bp.get("name", {})), session.lang)
            await session.write_line(
                session.t("look.npc_line", name=npc_name)
            )
    # 8. Mobs (sempre por último — é o que decide o combate)
    if session._mob_loader is not None:
        for mob_bp in live_mobs_in_room(session, session.current_room):
            entity_id = str(mob_bp.get("entity_id", ""))
            # SHORT pra listagem inline na sala (caí em `name` se o mob
            # ainda não migrou pro padrão short/long).
            mob_name = session.pick(mob_bp.get("short", mob_bp.get("name", {})), session.lang)
            health = component_mod.get(session._tag_store, entity_id, "Health")
            hp = int(health.get("hp", 0)) if health is not None else 0
            max_hp = int(health.get("max_hp", 1)) if health is not None else 1
            await session.write_line(
                session.t("look.mob_line", name=mob_name, hp=hp, max_hp=max_hp)
            )
    # 8. Env / clima (rodapé neutro)
    # NOTA: o equipamento do próprio jogador NÃO aparece no `look` da
    # sala — pra ver o que está vestido, use o comando `equipment` (alias
    # `eq`/`slots`/`skin`). Ao olhar PRA outro personagem (examine ou
    # look com alvo), o equipamento dele é mostrado junto.
    env = component_mod.get(session._tag_store, session.current_room, "Environment")
    if env and "weather" in env.tags:
        await session.write_line(session.t("look.weather", weather=env.tags["weather"]))
    else:
        await session.write_line(session.t("look.no_weather"))


def register(registry: CommandRegistry, host: "EngineHost | None" = None) -> None:
    """Registra os comandos de observação: look (sala), examine (alvo)."""
    async def cmd_look(session, args):
        """Descreve a sala atual: nome, descrição, saídas, mobs, nodes, corpses, players."""
        if args:
            return await cmd_examine(session, args)
        return await _look_room(session)

    async def cmd_examine(session, args):
        """Examina um alvo da sala (mob, node, item, player) com detalhe extra."""
        if not args:
            await session.write_line(session.t("examine.no_target"))
            return
        query = " ".join(args)
        target = _describe_target(session, session.current_room, query)
        if target is None:
            await session.write_line(session.t("examine.not_found", query=query))
            return
        tname = session.pick(target.get("name", {}), session.lang)
        # `long` é a descrição completa (examine). Fallback pra `description`
        # (legado) caso o item ainda não tenha sido migrado.
        tdesc = session.pick(target.get("long", target.get("description", {})), session.lang)
        tflavor = session.pick(target.get("flavor", {}), session.lang)
        if target["type"] == "mob":
            await session.write_line(session.t("examine.mob_header", name=tname))
            await session.write_line(session.t("examine.mob_body", description=tdesc))
            await session.write_line(
                session.t("examine.mob_status", hp=target.get("hp", 0), max_hp=target.get("max_hp", 1))
            )
            if target.get("is_hostile"):
                await session.write_line(session.t("examine.mob_hostile"))
        elif target["type"] == "player":
            # Outro personagem — nome, HP, e o que ele tem vestido.
            await session.write_line(f"Você vê {tname}.")
            hp = target.get("hp", 0)
            max_hp = target.get("max_hp", 0)
            if max_hp:
                await session.write_line(f"  HP: {hp}/{max_hp}")
            from yggdrasil.equipment import format_equipment_block
            block = format_equipment_block(
                session._tag_store, target["vnum"],
                object_loader=session._object_loader, lang=session.lang,
            )
            for line in block.split("\n"):
                await session.write_line(line)
        elif target["type"] == "item":
            # Item do inventário
            crafted_tag = " (crafted)" if target.get("is_crafted") else ""
            await session.write_line(session.t("examine.item_header", name=tname, qty=target.get("qty", 1)) + crafted_tag)
            if tdesc:
                await session.write_line(session.t("examine.item_body", description=tdesc))
            # Categoria + vnum (debug info)
            cat = target.get("category", "?")
            vnum = target.get("vnum", "")
            await session.write_line(session.t("examine.item_meta", category=cat, vnum=vnum))
            quality = target.get("quality", {})
            if quality:
                await session.write_line(f"Qualidade: {quality.get('label', quality.get('key', 'Comum'))} · bônus ×{quality.get('multiplier', 1)}")
                if quality.get("creator_name"):
                    await session.write_line(f"Criador: {quality['creator_name']}")
        elif target["type"] == "corpse":
            corpse = target.get("corpse", {})
            loot_query = str(target.get("loot_query", "cadáver") or "cadáver")
            await session.write_line(f"Cadáver de {tname}")
            await session.write_line(tdesc or "Restos mortais aguardam ser vasculhados.")
            if corpse.get("looted"):
                await session.write_line("O cadáver já foi completamente saqueado.")
            else:
                contents = _corpse_contents(session, corpse)
                if contents:
                    await session.write_line("Conteúdo restante:")
                    for item in contents:
                        await session.write_line(f"  - {item}")
                    await session.write_line(f"Use 'saquear tudo {loot_query}' para recolher o que couber.")
                else:
                    await session.write_line("O cadáver não contém itens restantes.")
        else:
            await session.write_line(session.t("examine.node_header", name=tname))
            await session.write_line(session.t("examine.node_body", description=tdesc))
            kind_text = session.t(f"examine.kind_{target.get('kind', 'unknown')}")
            if target.get("resource"):
                await session.write_line(
                    session.t("examine.node_resource", kind=kind_text, resource=target["resource"])
                )
        if tflavor:
            await session.write_line(session.t("examine.flavor", flavor=tflavor))

    registry.register("look", cmd_look, aliases=["look", "olhar", "olha", "l"], domain="info")
    registry.register(
        "examine", cmd_examine,
        aliases=["examine", "examinar", "exam", "exa", "observar", "observa", "inspecionar", "inspeciona", "ver", "x", "check", "ck"],
        domain="info",
    )


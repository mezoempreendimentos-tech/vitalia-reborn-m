"""Comandos — helpers compartilhados."""
from __future__ import annotations

import logging
from typing import Any

from yggdrasil import component as component_mod
from yggdrasil.mob_spawn import despawn_mob, is_mob_alive, mob_instances_in_room, spawn_mob
from yggdrasil.npc_spawn import spawn_npc

log = logging.getLogger("yggdrasil.commands.helpers")


def parse_ordinal(query: str) -> tuple[int, str]:
    """Separa o seletor MUD ``2.alvo`` em índice humano e texto do alvo."""
    raw = str(query or "").strip()
    prefix, dot, remainder = raw.partition(".")
    if dot and prefix.isdigit() and int(prefix) > 0 and remainder.strip():
        return int(prefix), remainder.strip()
    return 1, raw


def live_mobs_in_room(session: Any, room_vnum: str, query: str = "", *, include_dead: bool = False) -> list[dict]:
    """Resolve blueprints e instâncias concretas de MOB presentes na sala.

    Slice 3 (2026-09-05): separa MOB (matável) de NPC (imortal). Esta função
    lista só MOB. Para listar NPC, use ``live_npcs_in_room``.
    """
    loader = getattr(session, "_mob_loader", None)
    if loader is None:
        return []
    needle = query.lower().strip()
    result: list[dict] = []
    for entity_id in mob_instances_in_room(session._tag_store, room_vnum):
        mob = component_mod.get(session._tag_store, entity_id, "Mob")
        if mob is None:
            continue
        # Filtra NPC: NPC tem kind='npc' ou is_attackable=False no Mob component
        if str(mob.get("kind", "")) == "npc":
            continue
        if mob.get("is_attackable") is False:
            continue
        vnum = str(mob.get("vnum", "")) if mob else ""
        blueprint = loader.get(vnum)
        if blueprint is None or (not include_dead and not is_mob_alive(session._tag_store, entity_id)):
            continue
        candidates = [
            str(blueprint.get("name", {}).get("pt", "")).lower(),
            str(blueprint.get("name", {}).get("en", "")).lower(), vnum.lower(),
            *[str(alias).lower() for alias in blueprint.get("aliases", [])],
        ]
        if needle and not any(needle == candidate or (candidate and needle in candidate) for candidate in candidates):
            continue
        result.append({**blueprint, "entity_id": entity_id})
    return result


def live_npcs_in_room(session: Any, room_vnum: str, query: str = "") -> list[dict]:
    """Resolve blueprints de NPC (imortais) presentes na sala.

    Espelho de ``live_mobs_in_room``. O entity_id é o VNUM (NPC único).
    """
    loader = getattr(session, "_npc_loader", None)
    if loader is None:
        return []
    needle = query.lower().strip()
    result: list[dict] = []
    for entity_id in mob_instances_in_room(session._tag_store, room_vnum):
        mob = component_mod.get(session._tag_store, entity_id, "Mob")
        if mob is None:
            continue
        # Só NPC: kind='npc' ou is_attackable=False
        if str(mob.get("kind", "")) != "npc" and mob.get("is_attackable") is not False:
            continue
        vnum = str(mob.get("vnum", ""))
        blueprint = loader.get(vnum)
        if blueprint is None:
            continue
        candidates = [
            str(blueprint.get("name", {}).get("pt", "")).lower(),
            str(blueprint.get("name", {}).get("en", "")).lower(), vnum.lower(),
            *[str(alias).lower() for alias in blueprint.get("aliases", [])],
        ]
        if needle and not any(needle == candidate or (candidate and needle in candidate) for candidate in candidates):
            continue
        result.append({**blueprint, "entity_id": entity_id})
    return result


def find_mob_in_room(session: Any, room_vnum: str, query: str, *, include_dead: bool = False) -> dict | None:
    """Acha uma instância viva de MOB, aceitando o seletor ordinal ``2.alvo``."""
    ordinal, needle = parse_ordinal(query)
    found = live_mobs_in_room(session, room_vnum, needle, include_dead=include_dead)
    return found[ordinal - 1] if len(found) >= ordinal else None


def find_npc_in_room(session: Any, room_vnum: str, query: str) -> dict | None:
    """Acha um NPC na sala pelo nome/alias. Aceita o seletor ordinal ``2.alvo``."""
    ordinal, needle = parse_ordinal(query)
    found = live_npcs_in_room(session, room_vnum, needle)
    return found[ordinal - 1] if len(found) >= ordinal else None


def find_node_in_room(session: Any, room_vnum: str, query: str) -> dict | None:
    """Acha um node na sala pelo nome. Retorna dict do blueprint ou None."""
    loader = getattr(session, "_node_loader", None)
    if loader is None:
        return None
    if not query:
        nodes = loader.get_in_room(room_vnum)
        return nodes[0] if nodes else None
    return loader.find_by_name(room_vnum, query)


def find_drinkable(session: Any, room_vnum: str) -> dict | None:
    """Acha um node drinkable (com líquido) na sala. Retorna o node ou None."""
    for n in (getattr(session, "_node_loader", None) and
              session._node_loader.get_in_room(room_vnum) or []):
        if n.get("kind") == "drinkable":
            return n
    return None


def find_edible(session: Any, room_vnum: str) -> dict | None:
    """Acha um node edible na sala. Retorna o node ou None."""
    for n in (getattr(session, "_node_loader", None) and
              session._node_loader.get_in_room(room_vnum) or []):
        if n.get("kind") == "edible":
            return n
    return None


def describe_target(session: Any, room_vnum: str, query: str) -> dict | None:
    """Procura um alvo (mob, node, ou item do inventário) por nome/alias.

    Ordem: mob na sala > node na sala > item no inventário do player.
    """
    if not query:
        return None
    if session._mob_loader is not None:
        bp = find_mob_in_room(session, room_vnum, query)
        if bp is not None:
            entity_id = str(bp.get("entity_id", ""))
            health = component_mod.get(
                session._tag_store, entity_id, "Health"
            )
            return {
                "type": "mob",
                "vnum": entity_id,
                "name": bp.get("name", {}),
                "description": bp.get("description", {}),
                "flavor": bp.get("flavor", {}),
                "hp": int(health.get("hp", 0)) if health else 0,
                "max_hp": int(health.get("max_hp", 0)) if health else 0,
                "is_hostile": bool(
                    component_mod.get(session._tag_store, entity_id, "Mob")
                    and component_mod.get(
                        session._tag_store, entity_id, "Mob"
                    ).get("is_hostile", True)
                ),
            }
    if session._node_loader is not None:
        bp = session._node_loader.find_by_name(room_vnum, query)
        if bp is not None:
            return {
                "type": "node",
                "vnum": bp.get("vnum", ""),
                "name": bp.get("name", {}),
                "description": bp.get("description", {}),
                "flavor": bp.get("flavor", {}),
                "kind": bp.get("kind", ""),
                "resource": bp.get("resource", ""),
            }
    # Inventário: mob/node não acharam, tenta no inv do player
    if session._object_loader is not None:
        from yggdrasil import inventory as inv_mod
        inv_data = inv_mod.Inventory._inv(session._tag_store, session.entity_id)
        if inv_data is not None:
            # Carrega também CraftedItems (pra nome dinâmico de crafted)
            crafted_map: dict[str, dict] = {}
            try:
                ci_comp = component_mod.get(
                    session._tag_store, session.entity_id, "CraftedItems"
                )
                if ci_comp is not None:
                    import json as _json
                    for ci in _json.loads(ci_comp.tags.get("items", "") or "[]"):
                        cid = ci.get("crafted_id", "")
                        if cid:
                            crafted_map[cid] = ci
            except Exception:
                pass
            ordinal, q = parse_ordinal(query)
            q = q.lower()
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
                # Nome: usa o crafted_name se for crafted, senão o blueprint
                crafted_id = it.get("crafted_id")
                crafted = crafted_map.get(crafted_id) if crafted_id else None
                if crafted and crafted.get("name"):
                    cn = crafted["name"]
                    # crafted.name é string (renderizada) ou dict
                    if isinstance(cn, dict):
                        name_dict = cn
                    else:
                        # Wrap em dict pra pick() funcionar no handler
                        name_dict = {"en": str(cn), "pt": str(cn)}
                else:
                    name_dict = bp.get("name", {})
                if isinstance(name_dict, dict):
                    name_en = name_dict.get("en", "").lower()
                    name_pt = name_dict.get("pt", "").lower()
                else:
                    name_en = str(name_dict).lower()
                    name_pt = ""
                aliases = [a.lower() for a in bp.get("aliases", [])]
                if (q == name_en or q == name_pt or q == vnum.lower()
                        or q in aliases
                        or (name_en and q in name_en)
                        or (name_pt and q in name_pt)):
                    # Descrição: crafted se tiver, senão blueprint
                    if crafted and crafted.get("description"):
                        cd = crafted["description"]
                        if isinstance(cd, dict):
                            desc_dict = cd
                        else:
                            desc_dict = {"en": str(cd), "pt": str(cd)}
                    else:
                        desc_dict = bp.get("description", {})
                    matches.append({
                        "type": "item",
                        "vnum": vnum,
                        "name": name_dict,
                        "description": desc_dict,
                        "flavor": bp.get("flavor", {}),
                        "category": bp.get("category", "?"),
                        "is_crafted": bool(crafted_id),
                        "qty": int(it.get("qty", 1)),
                    })
            if len(matches) >= ordinal:
                return matches[ordinal - 1]
    return None


def pick_localized(text: dict, lang: str) -> str:
    """Pick um dict bilíngue (en/pt) usando o lang do session. Wrapper de session.pick."""
    from yggdrasil.i18n import pick
    return pick(text, lang)


def spawn_mobs_in_room(mob_loader, tag_store, room_vnum, tick=0):
    """Spawna todos os mobs que devem estar na sala.

    A partir de 2026-08-10, o `room` vem do manifesto de spawn (zone.json)
    via `mob_loader.get_in_room()`. Não precisa mais passar room pro
    `spawn_mob` — ele já vem do manifesto.

    IMPORTANTE: NÃO destruir o corpse de um mob morto. Se a entidade tem
    Health mas está morta, deixa o corpse do Izanami intacto. O respawn é
    responsabilidade do Izanami (via `izanami.soul_respawn.*` schedule),
    não desta função.
    """
    created = []
    for bp, quantity in mob_loader.spawn_entries_in_room(room_vnum):
        vnum = str(bp.get("vnum", ""))
        existing = set(mob_instances_in_room(tag_store, room_vnum, vnum))
        for index in range(1, quantity + 1):
            # NPC único é uma única entidade no mundo, não uma cópia por
            # entrada de sala. Se está vivo, mantém. Se está morto (Izanami
            # tem o corpse), preserva o corpse — não respawn aqui.
            if quantity == 1:
                if component_mod.has(tag_store, vnum, "Health"):
                    # Vivo ou morto: nunca destruir/recriar aqui. Izanami
                    # controla o ciclo de vida.
                    continue
                entity_id = vnum
            else:
                entity_id = f"{vnum}@{room_vnum[-4:]}-{index}"
            if entity_id in existing:
                continue
            eid = spawn_mob(tag_store, bp, room=room_vnum, tick=tick, entity_id=entity_id)
            if eid:
                created.append(eid)
    return created


def spawn_npcs_in_room(npc_loader, tag_store, room_vnum, tick=0):
    """Spawna todos os NPCs que devem estar na sala.

    Espelho de ``spawn_mobs_in_room`` mas para NPCs (imortais).

    NPC é sempre único: a entity_id é o próprio VNUM, sem sufixo de sala
    ou índice. Se o NPC já tem Position (já está em alguma sala), não
    duplica — a movimentação de NPC é responsabilidade do Omoikane
    (motor de agência narrativa) ou do Athena (civic agenda).
    """
    from yggdrasil.npc_spawn import spawn_npc as _spawn_npc
    created = []
    for bp, quantity in npc_loader.spawn_entries_in_room(room_vnum):
        vnum = str(bp.get("vnum", ""))
        if not vnum:
            continue
        # NPC é único — uma única entidade no mundo
        eid = _spawn_npc(tag_store, bp, room=room_vnum, tick=tick, entity_id=vnum)
        if eid:
            created.append(eid)
    return created


__all__ = [
    "find_mob_in_room", "find_npc_in_room", "find_node_in_room",
    "find_drinkable", "find_edible", "live_mobs_in_room", "live_npcs_in_room",
    "parse_ordinal",
    "describe_target", "pick_localized", "spawn_mobs_in_room", "spawn_npcs_in_room",
]

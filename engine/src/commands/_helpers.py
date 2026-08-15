"""Comandos — helpers compartilhados."""
from __future__ import annotations

import logging
from typing import Any

from yggdrasil import component as component_mod
from yggdrasil.mob_spawn import is_mob_alive

log = logging.getLogger("yggdrasil.commands.helpers")


def find_mob_in_room(session: Any, room_vnum: str, query: str) -> dict | None:
    """Acha um mob vivo na sala pelo nome (PT/EN). Retorna entity_id ou None."""
    loader = getattr(session, "_mob_loader", None)
    if loader is None:
        return None
    if not query:
        for m in loader.get_in_room(room_vnum):
            if m.get("vnum"):
                return m
        return None
    return loader.find_by_name(room_vnum, query)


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
        bp = session._mob_loader.find_by_name(room_vnum, query)
        if bp is not None and is_mob_alive(session._tag_store, bp.get("vnum", "")):
            health = component_mod.get(
                session._tag_store, bp.get("vnum", ""), "Health"
            )
            return {
                "type": "mob",
                "vnum": bp.get("vnum", ""),
                "name": bp.get("name", {}),
                "description": bp.get("description", {}),
                "flavor": bp.get("flavor", {}),
                "hp": int(health.get("hp", 0)) if health else 0,
                "max_hp": int(health.get("max_hp", 0)) if health else 0,
                "is_hostile": bool(
                    component_mod.get(session._tag_store, bp.get("vnum", ""), "Mob")
                    and component_mod.get(
                        session._tag_store, bp.get("vnum", ""), "Mob"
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
            q = query.lower()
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
                    return {
                        "type": "item",
                        "vnum": vnum,
                        "name": name_dict,
                        "description": desc_dict,
                        "flavor": bp.get("flavor", {}),
                        "category": bp.get("category", "?"),
                        "is_crafted": bool(crafted_id),
                        "qty": int(it.get("qty", 1)),
                    }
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
    """
    from yggdrasil.mob_spawn import spawn_mob
    created = []
    for bp in mob_loader.get_in_room(room_vnum):
        eid = spawn_mob(tag_store, bp, room=room_vnum, tick=tick)
        if eid:
            created.append(eid)
    return created


__all__ = [
    "find_mob_in_room", "find_node_in_room",
    "find_drinkable", "find_edible",
    "describe_target", "pick_localized", "spawn_mobs_in_room",
]

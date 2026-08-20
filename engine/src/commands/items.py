"""Comandos de itens; saque de cadáveres usa Inventário e Izanami canônicos."""
from __future__ import annotations

import json
from typing import TYPE_CHECKING, Any

from commands._base import stub
from yggdrasil import component as component_mod
from yggdrasil.inventory import Inventory
from commands._helpers import parse_ordinal

if TYPE_CHECKING:
    from yggdrasil.engine_host import EngineHost


_ITEMS_ALIASES: dict[str, list[str]] = {
    "get": ["pegar", "pega", "agarrar", "apanhar", "get", "take"],
    "drop": ["largar", "soltar", "drop", "abandonar", "abandona"],
    "put": ["colocar", "guardar", "put", "meter"],
    "give": ["dar", "entregar", "give", "oferecer", "oferece"],
    "wear": ["vestir", "equipar", "wear", "pôr", "por"],
    "wield": ["empunhar", "embainhar", "wield", "brandir", "sacou"],
    "hold": ["segurar", "hold", "carregar"],
    "grab": ["agarrar", "grab", "tomar"],
    "remove": ["tirar", "desequipar", "remove", "despir"],
    "sip": ["sorver", "provar", "sip", "golfar"],
    "taste": ["provar", "degustar", "taste", "lambar"],
    "pour": ["despejar", "verter", "pour", "esvaziar"],
    "fill": ["encher", "fill", "abastecer"],
    "quaff": ["tomar poção", "tomar pocao", "beber poção", "beber pocao", "quaff"],
    "recite": ["recitar", "recite", "ler pergaminho", "usar pergaminho"],
    "use": ["usar", "use", "utilizar"],
    "sacrifice": ["sacrificar", "sacrifice", "oferecer sacrifício", "oferecer sacrificio"],
    "junk": ["jogar fora", "junk", "descartar", "lixo"],
    "donate": ["doar", "donate", "doação", "doacao"],
    "envenom": ["envenenar", "envenom", "intoxicar", "tóxica", "toxica"],
    "taint": ["contaminar", "taint", "corromper"],
}

_ITEM_TO_MOTOR: dict[str, str] = {
    "get": "yggdrasil", "drop": "yggdrasil", "put": "yggdrasil", "give": "yggdrasil",
    "wear": "yggdrasil", "wield": "yggdrasil", "hold": "yggdrasil", "grab": "yggdrasil",
    "remove": "yggdrasil", "sip": "interactions", "taste": "interactions", "pour": "interactions",
    "fill": "interactions", "quaff": "hecate", "recite": "hecate", "use": "hecate",
    "envenom": "hecate", "taint": "hecate", "junk": "yggdrasil", "donate": "hermes",
    "sacrifice": "yggdrasil",
}


def _display_corpse(session: Any, corpse: dict[str, Any]) -> str:
    fallen = str(corpse.get("of", "criatura"))
    mob = component_mod.get(session._tag_store, fallen, "Mob")
    return session._mob_display_name(str(mob.get("vnum", fallen))) if mob is not None else fallen


def _corpse_keywords(session: Any, corpse: dict[str, Any]) -> list[str]:
    """Retorna os mesmos termos com que o mob vivo podia ser encontrado."""
    fallen = str(corpse.get("of", "criatura"))
    mob = component_mod.get(session._tag_store, fallen, "Mob")
    vnum = str(mob.get("vnum", fallen)) if mob is not None else fallen
    blueprint = session._mob_loader.get(vnum) if getattr(session, "_mob_loader", None) else None
    name = _display_corpse(session, corpse)
    aliases = [str(alias) for alias in (blueprint or {}).get("aliases", [])]
    bp_name = (blueprint or {}).get("name", {})
    names = [str(bp_name.get("pt", "")), str(bp_name.get("en", ""))] if isinstance(bp_name, dict) else [str(bp_name)]
    return ["cadáver", "cadaver", f"cadáver de {name}", f"cadaver de {name}", name, *names, *aliases]


def _matches_corpse(session: Any, corpse: dict[str, Any], needle: str) -> bool:
    query = needle.casefold().strip()
    if not query:
        return True
    return any(query == term.casefold() or query in term.casefold() for term in _corpse_keywords(session, corpse) if term)


def _decode_items(tags: dict[str, Any] | None) -> list[dict[str, Any]]:
    try:
        return json.loads((tags or {}).get("items", "") or "[]")
    except (TypeError, json.JSONDecodeError):
        return []


def register(registry: Any, host: "EngineHost | None") -> None:
    """Registra itens e o saque físico de cadáveres."""
    DOMAIN = "items"

    async def cmd_loot(session: Any, args: list[str]) -> None:
        from engines.izanami.corpse import corpse_metadata, get_corpse_in_room

        candidates = [(corpse_id, corpse_metadata(session._tag_store, corpse_id)) for corpse_id in get_corpse_in_room(session._tag_store, session.current_room)]
        if not candidates:
            await session.write_line("Não há cadáveres aqui para saquear.")
            return
        raw_query = " ".join(args).strip()
        loot_everything = raw_query.casefold() == "tudo" or raw_query.casefold().startswith("tudo ")
        if loot_everything:
            # Aceita `saquear tudo` e, quando houver vários corpos,
            # `saquear tudo 2.espectro` sem expor identificadores técnicos.
            raw_query = raw_query[4:].strip()
        ordinal, query = parse_ordinal(raw_query)
        if query:
            candidates = [
                pair for pair in candidates
                if _matches_corpse(session, pair[1], query)
            ]
        if not candidates:
            await session.write_line("Nenhum cadáver correspondente está aqui.")
            return
        if len(candidates) < ordinal:
            await session.write_line("Nenhum cadáver correspondente está aqui.")
            return
        corpse_id, corpse = candidates[ordinal - 1]
        try:
            possessions = json.loads(str(corpse.get("possessions", "") or "{}"))
        except json.JSONDecodeError:
            possessions = {}
        normal_tags = possessions.get("inventory") if isinstance(possessions.get("inventory"), dict) else {}
        crafted_tags = possessions.get("crafted") if isinstance(possessions.get("crafted"), dict) else {}
        normal_items = _decode_items(normal_tags)
        crafted_items = _decode_items(crafted_tags)
        remaining_normal: list[dict[str, Any]] = []
        remaining_crafted: list[dict[str, Any]] = []
        taken = 0

        for item in normal_items:
            if not isinstance(item, dict) or item.get("crafted_id"):
                continue
            vnum = str(item.get("vnum", ""))
            qty = max(1, int(item.get("qty", 1) or 1))
            if vnum and Inventory.add_item(session._tag_store, session.entity_id, vnum, qty, is_stackable=True, object_loader=session._object_loader):
                taken += qty
            else:
                remaining_normal.append(item)
        for item in crafted_items:
            if not isinstance(item, dict):
                continue
            vnum = str(item.get("vnum", ""))
            crafted_id = str(item.get("crafted_id", ""))
            qty = max(1, int(item.get("qty", 1) or 1))
            fits, _ = Inventory.can_fit(session._tag_store, session.entity_id, vnum, qty, is_stackable=False, object_loader=session._object_loader)
            if not vnum or not crafted_id or not fits:
                remaining_crafted.append(item)
                continue
            Inventory.add_crafted_item(session._tag_store, session.entity_id, crafted_id, vnum, str(item.get("name", vnum)), str(item.get("description", "")), dict(item.get("effects", {})), qty=qty, metadata=dict(item.get("metadata", {})))
            Inventory.add_item(session._tag_store, session.entity_id, vnum, qty, is_stackable=False, object_loader=session._object_loader, crafted_id=crafted_id)
            taken += qty

        normal_tags["items"] = json.dumps(remaining_normal, ensure_ascii=False)
        crafted_tags["items"] = json.dumps(remaining_crafted, ensure_ascii=False)
        possessions["inventory"] = normal_tags
        possessions["crafted"] = crafted_tags
        corpse_comp = component_mod.get(session._tag_store, corpse_id, "Corpse")
        if corpse_comp is not None:
            corpse_comp.tags["possessions"] = json.dumps(possessions, ensure_ascii=False, sort_keys=True)
            corpse_comp.tags["looted"] = not remaining_normal and not remaining_crafted
            component_mod.attach(session._tag_store, corpse_id, corpse_comp)
        if taken:
            verb = "saqueia tudo de" if loot_everything else "saqueia"
            await session.write_line(f"Você {verb} {taken} item(ns) do cadáver de {_display_corpse(session, corpse)}.")
        else:
            await session.write_line("O cadáver não tem nada que caiba em seu inventário.")

    def ground_id(session: Any) -> str:
        return f"GROUND::{session.current_room}"

    def ensure_ground(session: Any) -> str:
        entity_id = ground_id(session)
        if Inventory._inv(session._tag_store, entity_id) is None:
            Inventory.init(session._tag_store, entity_id, body_slots=10_000, body_weight=1_000_000.0)
        return entity_id

    def find_ground_item(session: Any, query: str) -> dict[str, Any] | None:
        """Resolve um item físico da sala, aceitando VNUM, nome, alias e `2.item`."""
        ground = Inventory._inv(session._tag_store, ground_id(session)) or {}
        ordinal, needle = parse_ordinal(query)
        needle = needle.casefold()
        matches: list[dict[str, Any]] = []
        for entry in ground.get("items", []):
            if not isinstance(entry, dict):
                continue
            vnum = str(entry.get("vnum", ""))
            blueprint = session._object_loader.get(vnum) if session._object_loader else None
            if blueprint is None and session._material_loader is not None:
                blueprint = session._material_loader.get(vnum)
            if blueprint is None:
                continue
            name = blueprint.get("name", {})
            names = [str(name.get("pt", "")), str(name.get("en", ""))] if isinstance(name, dict) else [str(name)]
            aliases = [str(alias) for alias in blueprint.get("aliases", [])]
            searchable = [vnum, *names, *aliases]
            if any(needle == value.casefold() or needle in value.casefold() for value in searchable if value):
                matches.append({"entry": dict(entry), "vnum": vnum, "blueprint": blueprint})
        return matches[ordinal - 1] if len(matches) >= ordinal else None

    async def cmd_get(session: Any, args: list[str]) -> None:
        if not args:
            await session.write_line("Uso: pegar <item> — use 2.item quando houver nomes repetidos.")
            return
        source = ensure_ground(session)
        found = find_ground_item(session, " ".join(args))
        if found is None:
            await session.write_line("Você não vê esse item no chão.")
            return
        entry = dict(found["entry"])
        vnum = str(found["vnum"])
        stackable = bool(entry.get("is_stackable", True))
        fits, _ = Inventory.can_fit(session._tag_store, session.entity_id, vnum, 1, is_stackable=stackable, object_loader=session._object_loader)
        if not fits:
            await session.write_line("Seu inventário não tem espaço para esse item.")
            return
        removed = Inventory.remove_entry(session._tag_store, source, entry, qty=1)
        if removed != 1 or not Inventory.add_item(session._tag_store, session.entity_id, vnum, 1, is_stackable=stackable, object_loader=session._object_loader):
            if removed:
                Inventory.add_item(session._tag_store, source, vnum, removed, is_stackable=stackable, object_loader=session._object_loader)
            await session.write_line("Não foi possível pegar esse item agora.")
            return
        name = session.pick(found["blueprint"].get("name", {}), session.lang) or vnum
        await session.write_line(f"Você pega {name}.")

    async def cmd_drop(session: Any, args: list[str]) -> None:
        if not args:
            await session.write_line("Uso: largar <item> — use 2.item quando houver nomes repetidos.")
            return
        from commands.look import _find_inventory_item
        found = _find_inventory_item(session, " ".join(args))
        if found is None:
            await session.write_line("Você não possui esse item.")
            return
        target = ensure_ground(session)
        entry = dict(found.get("entry", {}))
        crafted_id = str(found.get("crafted_id", "") or "")
        if crafted_id:
            moved = Inventory.transfer_crafted_item(
                session._tag_store, session.entity_id, target, crafted_id,
                object_loader=session._object_loader,
            )
            if not moved:
                await session.write_line("Não foi possível largar essa peça fabricada agora.")
                return
        else:
            removed = Inventory.remove_entry(session._tag_store, session.entity_id, entry, qty=1)
            if removed != 1 or not Inventory.add_item(
                session._tag_store, target, str(found["vnum"]), 1,
                is_stackable=bool(found.get("is_stackable", True)), object_loader=session._object_loader,
            ):
                if removed:
                    Inventory.add_item(session._tag_store, session.entity_id, str(found["vnum"]), removed,
                                       is_stackable=bool(found.get("is_stackable", True)), object_loader=session._object_loader)
                await session.write_line("Não foi possível largar esse item agora.")
                return
        name = session.pick(found.get("name_dict", {}), session.lang) or str(found["vnum"])
        await session.write_line(f"Você larga {name} no chão.")

    async def cmd_junk(session: Any, args: list[str]) -> None:
        if not args:
            await session.write_line("Uso: junk <item> — esta ação destrói o item sem retorno.")
            return
        from commands.look import _find_inventory_item
        found = _find_inventory_item(session, " ".join(args))
        if found is None:
            await session.write_line("Você não possui esse item.")
            return
        entry = dict(found.get("entry", {}))
        removed = Inventory.remove_entry(session._tag_store, session.entity_id, entry, qty=1)
        if removed != 1:
            await session.write_line("O item não pôde ser destruído agora.")
            return
        crafted_id = str(found.get("crafted_id", "") or "")
        if crafted_id:
            Inventory.remove_crafted_item(session._tag_store, session.entity_id, crafted_id, removed)
        name = session.pick(found.get("name_dict", {}), session.lang) or str(found["vnum"])
        await session.write_line(f"Você destrói {name}. Não há como recuperá-lo.")

    registry.register("loot", cmd_loot, aliases=["saquear", "pilhar", "vasculhar", "loot"], domain=DOMAIN)
    registry.register("get", cmd_get, aliases=_ITEMS_ALIASES["get"], domain=DOMAIN)
    registry.register("drop", cmd_drop, aliases=_ITEMS_ALIASES["drop"], domain=DOMAIN)
    registry.register("junk", cmd_junk, aliases=_ITEMS_ALIASES["junk"], domain=DOMAIN)
    for cmd_name in _ITEM_TO_MOTOR:
        if cmd_name in {"get", "drop", "junk"}:
            continue
        registry.register(
            cmd_name,
            stub(cmd_name, motor=_ITEM_TO_MOTOR[cmd_name], help_pt=f"Use: {cmd_name} <alvo>. Aguarda motor {_ITEM_TO_MOTOR[cmd_name]}.", help_en=f"Use: {cmd_name} <target>. Awaits {_ITEM_TO_MOTOR[cmd_name]} engine."),
            aliases=_ITEMS_ALIASES[cmd_name], domain=DOMAIN,
        )

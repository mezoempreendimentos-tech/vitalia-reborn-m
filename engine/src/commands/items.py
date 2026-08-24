"""Comandos de itens; saque de cadáveres usa Inventário e Izanami canônicos."""
from __future__ import annotations

import json
from typing import TYPE_CHECKING, Any

from commands._base import stub
from yggdrasil import component as component_mod
from yggdrasil import equipment as equipment_mod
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
    "shield": ["escudo", "broquel", "adarga", "pavise"],
    "light": ["luz", "iluminar", "acender", "light"],
    "grab": ["agarrar", "grab", "tomar"],
    "remove": ["tirar", "desequipar", "remove", "despir"],
    "unwield": ["desempunhar", "unwield", "embainhar"],
    "unwear": ["desvestir", "unwear", "despir", "tirar"],
    "unequip": ["desequipar", "unequip", "remover"],
    "equip": ["equipar", "equip", "skin"],
    "equipment": ["equipment", "eq", "slots", "skin"],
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
    "wear": "yggdrasil", "wield": "yggdrasil", "hold": "yggdrasil", "shield": "yggdrasil",
    "light": "yggdrasil",
    "grab": "yggdrasil",
    "remove": "yggdrasil", "unwield": "yggdrasil", "unwear": "yggdrasil", "unequip": "yggdrasil",
    "equip": "yggdrasil", "equipment": "yggdrasil",
    "sip": "interactions", "taste": "interactions", "pour": "interactions",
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
            await session.write_line("Uso: pegar <item|tudo> — use 2.item quando houver nomes repetidos.")
            return
        # Suporte a "pegar tudo" / "get all": varre o chão e coleta tudo
        # que é pegável (não-container, não-craft) e cabe no inventário.
        query = " ".join(args).strip().casefold()
        if query in {"tudo", "all", "todos", "todas", "*"}:
            await _get_all(session)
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

    async def _get_all(session: Any) -> None:
        """Coleta todos os itens pegáveis do chão que couberem no inventário."""
        source = ensure_ground(session)
        ground = Inventory._inv(session._tag_store, source) or {}
        items = ground.get("items", [])
        if not items:
            await session.write_line("Não há nada pegável no chão.")
            return
        picked = 0
        skipped = 0
        # Itera sobre uma cópia porque vamos mutar o inventário no loop
        for entry in list(items):
            if not isinstance(entry, dict) or entry.get("crafted_id"):
                # Items crafted precisam de saque explícito; pula.
                skipped += 1
                continue
            vnum = str(entry.get("vnum", ""))
            if not vnum:
                continue
            blueprint = session._object_loader.get(vnum) if session._object_loader else None
            if blueprint is None and session._material_loader is not None:
                blueprint = session._material_loader.get(vnum)
            if blueprint is None:
                continue
            stackable = bool(entry.get("is_stackable", True))
            fits, _ = Inventory.can_fit(session._tag_store, session.entity_id, vnum, 1, is_stackable=stackable, object_loader=session._object_loader)
            if not fits:
                skipped += 1
                continue
            removed = Inventory.remove_entry(session._tag_store, source, entry, qty=1)
            if removed != 1:
                skipped += 1
                continue
            if Inventory.add_item(session._tag_store, session.entity_id, vnum, 1, is_stackable=stackable, object_loader=session._object_loader):
                picked += 1
            else:
                # rollback
                Inventory.add_item(session._tag_store, source, vnum, removed, is_stackable=stackable, object_loader=session._object_loader)
                skipped += 1
        if picked == 0:
            await session.write_line("Nada coube no seu inventário.")
        else:
            tail = f" ({skipped} ignorado(s))" if skipped else ""
            await session.write_line(f"Você recolhe {picked} item(ns) do chão{tail}.")

    async def cmd_drop(session: Any, args: list[str]) -> None:
        if not args:
            await session.write_line("Uso: largar <item> | largar tudo — use 2.item quando houver nomes repetidos.")
            return
        # `largar tudo` (ou `drop all`): transfere TUDO do inventário pro chão.
        # Binding input 2026-08-23 — espelha o `pegar tudo`.
        if " ".join(args).strip().lower() in ("tudo", "all"):
            from yggdrasil.inventory import Inventory as _Inv
            inv_items = _Inv.get_items(session._tag_store, session.entity_id, None)
            if not inv_items:
                await session.write_line("Seu inventário está vazio — nada para largar.")
                return
            target = ensure_ground(session)
            dropped = 0
            skipped = 0
            for it in list(inv_items):
                bp_obj = session._object_loader.get(it["vnum"]) if session._object_loader else None
                bp_mat = session._material_loader.get(it["vnum"]) if session._material_loader else None
                bp = bp_obj or bp_mat
                is_stackable = bool(it.get("is_stackable", True))
                ok, _ = _Inv.can_fit(session._tag_store, target, it["vnum"], 1,
                                      is_stackable=is_stackable, object_loader=session._object_loader)
                if not ok:
                    skipped += 1
                    continue
                removed = _Inv.remove_entry(session._tag_store, session.entity_id, dict(it), qty=1)
                if removed != 1 or not _Inv.add_item(session._tag_store, target, it["vnum"], 1,
                                                      is_stackable=is_stackable, object_loader=session._object_loader):
                    if removed:
                        _Inv.add_item(session._tag_store, session.entity_id, it["vnum"], removed,
                                       is_stackable=is_stackable, object_loader=session._object_loader)
                    skipped += 1
                    continue
                dropped += 1
            tail = f" ({skipped} ignorado(s))" if skipped else ""
            await session.write_line(f"Você larga {dropped} item(ns) no chão{tail}.")
            return
        from commands.look import _find_inventory_item
        found = _find_inventory_item(session, " ".join(args))
        if found is None:
            # Mensagem mais útil (binding input 2026-08-23): se o item existe
            # no chão, sugere `pegar X`. Senão, fala que não tem.
            ground_id = f"GROUND::{session.current_room}"
            ground = Inventory._inv(session._tag_store, ground_id) or {}
            needle = " ".join(args).lower()
            for git in ground.get("items", []):
                bp = session._object_loader.get(git["vnum"]) if session._object_loader else None
                if bp is None and session._material_loader:
                    bp = session._material_loader.get(git["vnum"])
                if bp is None:
                    continue
                name_dict = bp.get("name", {})
                if isinstance(name_dict, dict):
                    name_pt = name_dict.get("pt", "").lower()
                    name_en = name_dict.get("en", "").lower()
                else:
                    name_pt = str(name_dict).lower()
                    name_en = ""
                aliases = [a.lower() for a in bp.get("aliases", [])]
                if (needle == name_pt or needle == name_en
                        or any(needle in a for a in aliases)
                        or (name_pt and needle in name_pt)
                        or (name_en and needle in name_en)):
                    await session.write_line(
                        f"Você não tem {needle} — está no chão. Use `pegar {needle}` pra recolher."
                    )
                    return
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

    # --- Equipment commands ----------------------------------------------
    # Helpers compartilhados pelos comandos de equipar/desequipar.
    async def _resolve_inventory_item_for_equip(session: Any, raw_query: str) -> dict[str, Any] | None:
        """Resolve um item do inventário do player, aceitando `2.item` (ordinal)."""
        from commands.look import _find_inventory_item
        return _find_inventory_item(session, raw_query)

    def _item_label(session: Any, found: dict[str, Any]) -> str:
        return session.pick(found.get("name_dict", {}), session.lang) or str(found.get("vnum", "?"))

    async def _do_equip(session: Any, args: list[str], preferred_slot: str | None) -> None:
        """Lógica compartilhada por wear/wield/hold/equip.

        preferred_slot:
        - "main_hand" para wield (força o slot — weapons vão na mão principal)
        - "off_hand"  para hold/shield (força o slot — tocha/escudo na secundária)
        - "light"     para light/luz (força o slot — fonte de luz intrínseca)
        - None        para wear/equip (deixa o slot natural do item vencer)

        Por que `wear`/`equip` NÃO forçam: o verbo "vestir" cobre qualquer
        armadura (cabeça, rosto, tronco, mãos, pés, etc.). Forçar body
        quebraria o caso `vestir capuz → Cabeça`. Para esses verbos, o
        slot natural do blueprint vence, a menos que o jogador tenha
        digitado um slot explícito como primeiro argumento.
        """
        if not args:
            slot_hint = (
                "arma" if preferred_slot == "main_hand"
                else "escudo" if preferred_slot == "off_hand"
                else "luz" if preferred_slot == "light"
                else "item"
            )
            await session.write_line(f"Uso: {slot_hint} <item> [slot opcional].")
            return
        # Suporta sintaxe "wield <slot> <item>" — slot opcional como
        # primeira palavra. Heurística: se a primeira palavra casa com
        # um alias de slot e a query tem mais de uma palavra, usa como
        # target_slot.
        target_slot: str | None = None
        query_words = list(args)
        first = query_words[0].casefold()
        from yggdrasil.equipment import SLOT_ALIASES as _SA
        if first in _SA and len(query_words) > 1:
            target_slot = query_words[0]
            query_words = query_words[1:]
        found = await _resolve_inventory_item_for_equip(session, " ".join(query_words))
        if found is None:
            await session.write_line("Você não possui esse item.")
            return
        vnum = str(found.get("vnum", ""))
        crafted_id = str(found.get("crafted_id", "") or "") or None
        blueprint = session._object_loader.get(vnum) if session._object_loader else None
        if blueprint is None and session._material_loader is not None:
            blueprint = session._material_loader.get(vnum)
        if blueprint is None:
            await session.write_line("Não consegui identificar esse item.")
            return
        if not equipment_mod.is_equippable(blueprint):
            await session.write_line("Este item não pode ser equipado.")
            return
        # `wield`/`hold`/`shield`/`light` forçam o slot do verbo.
        # `wear`/`equip` deixam o slot natural do blueprint vencer.
        target = target_slot or preferred_slot
        # Inventory-aware: o item SAI do inventário ao equipar (libera slot).
        # Se o slot já estava ocupado, o item anterior volta ao inventário
        # (ou ao chão se inventário cheio).
        ok, msg, used_slot = equipment_mod.equip_from_inventory(
            session._tag_store, session.entity_id, vnum, blueprint,
            entry=found.get("entry", {}),
            object_loader=session._object_loader,
            target_slot=target,
            ground_id=f"GROUND::{session.current_room}" if hasattr(session, "current_room") else None,
        )
        if not ok:
            await session.write_line(msg)
            return
        label = _item_label(session, found)
        await session.write_line(f"{label}: {msg}")

    async def cmd_wear(session: Any, args: list[str]) -> None:
        # `vestir` NÃO força slot — armadura tem 10 slots anatômicos
        # (cabeça, tronco, mãos, pés, etc.). O slot natural do blueprint
        # vence. O jogador pode forçar com `vestir cabeça elmo` (slot
        # explícito como primeiro arg).
        await _do_equip(session, args, preferred_slot=None)

    async def cmd_wield(session: Any, args: list[str]) -> None:
        await _do_equip(session, args, preferred_slot="main_hand")

    async def cmd_hold(session: Any, args: list[str]) -> None:
        await _do_equip(session, args, preferred_slot="off_hand")

    async def cmd_shield(session: Any, args: list[str]) -> None:
        """Coloca um escudo (ou similar) na mão secundária (off_hand).

        Funciona como `hold`, mas usa a linguagem de escudo — útil pra
        ficar claro na descrição da sala. Se o item for um escudo grande
        (pavise) sem slot explícito, o engine pode realocar pra `back`.
        """
        await _do_equip(session, args, preferred_slot="off_hand")

    async def cmd_light(session: Any, args: list[str]) -> None:
        """Coloca uma fonte de luz no slot dedicado `light` (não consome off_hand).

        Diferente de `hold` (que põe tocha/lanterna na mão secundária),
        `luz` força o slot dedicado. Ideal para itens mágicos que
        emanam luz sem precisar de mão livre.
        """
        await _do_equip(session, args, preferred_slot="light")

    async def cmd_equip(session: Any, args: list[str]) -> None:
        await _do_equip(session, args, preferred_slot=None)

    async def _do_unequip(session: Any, args: list[str], preferred_slot: str | None) -> None:
        target_slot: str | None = preferred_slot
        if args:
            from yggdrasil.equipment import get_equipped, SLOT_ALIASES as _SA
            # Se o arg casa com alias de slot, desequipa esse slot
            if len(args) == 1 and args[0].casefold() in _SA:
                target_slot = args[0]
            else:
                equipped = get_equipped(session._tag_store, session.entity_id)
                for slot, entry in equipped.items():
                    if entry.get("vnum") and any(args[0].casefold() in v.casefold() for v in [entry["vnum"]]):
                        target_slot = slot
                        break
                if target_slot is None:
                    # tenta resolver por nome no inventário
                    found = await _resolve_inventory_item_for_equip(session, " ".join(args))
                    if found is not None:
                        vnum = str(found.get("vnum", ""))
                        for slot, entry in equipped.items():
                            if entry.get("vnum") == vnum:
                                target_slot = slot
                                break
        if target_slot is None:
            await session.write_line("Você não tem nada equipado (ou slot não especificado).")
            return
        # Inventory-aware: devolve o item AO INVENTÁRIO (ou ao chão se cheio).
        ok, msg, used_slot, prev_vnum = equipment_mod.unequip_to_inventory(
            session._tag_store, session.entity_id,
            target_slot=target_slot,
            object_loader=session._object_loader,
            ground_id=f"GROUND::{session.current_room}" if hasattr(session, "current_room") else None,
        )
        if not ok:
            await session.write_line(msg)
            return
        await session.write_line(msg)

    async def cmd_remove(session: Any, args: list[str]) -> None:
        # "remove" é ambíguo: pode ser "remove armadura" ou "remover item do
        # inventário". Aqui é para desequipar armadura/peça vestida. Para
        # remover do inventário, o jogador usa `largar` ou `junk`.
        await _do_unequip(session, args, preferred_slot=None)

    async def cmd_unwield(session: Any, args: list[str]) -> None:
        await _do_unequip(session, args, preferred_slot="main_hand")

    async def cmd_unwear(session: Any, args: list[str]) -> None:
        # `despir` remove qualquer armadura equipada — sem slot forçado.
        await _do_unequip(session, args, preferred_slot=None)

    async def cmd_unequip(session: Any, args: list[str]) -> None:
        await _do_unequip(session, args, preferred_slot=None)

    async def cmd_equipment(session: Any, args: list[str]) -> None:
        """Mostra todos os 22 slots com os items atualmente equipados.

        Aliases: `eq`, `slots`, `skin`. É o mesmo que `olhar`, mas
        focado só em equipamento (sem descrição da sala).
        """
        block = equipment_mod.format_equipment_block(
            session._tag_store, session.entity_id,
            object_loader=session._object_loader,
            lang=session.lang,
        )
        for line in block.split("\n"):
            await session.write_line(line)

    registry.register("loot", cmd_loot, aliases=["saquear", "pilhar", "vasculhar", "loot"], domain=DOMAIN)
    registry.register("get", cmd_get, aliases=_ITEMS_ALIASES["get"], domain=DOMAIN)
    registry.register("drop", cmd_drop, aliases=_ITEMS_ALIASES["drop"], domain=DOMAIN)
    registry.register("junk", cmd_junk, aliases=_ITEMS_ALIASES["junk"], domain=DOMAIN)
    # Equipment — implementações reais
    registry.register("wear", cmd_wear, aliases=_ITEMS_ALIASES["wear"], domain=DOMAIN)
    registry.register("wield", cmd_wield, aliases=_ITEMS_ALIASES["wield"], domain=DOMAIN)
    registry.register("hold", cmd_hold, aliases=_ITEMS_ALIASES["hold"], domain=DOMAIN)
    registry.register("shield", cmd_shield, aliases=_ITEMS_ALIASES["shield"], domain=DOMAIN)
    registry.register("light", cmd_light, aliases=_ITEMS_ALIASES["light"], domain=DOMAIN)
    registry.register("equip", cmd_equip, aliases=_ITEMS_ALIASES["equip"], domain=DOMAIN)
    registry.register("equipment", cmd_equipment, aliases=_ITEMS_ALIASES["equipment"], domain=DOMAIN)
    registry.register("remove", cmd_remove, aliases=_ITEMS_ALIASES["remove"], domain=DOMAIN)
    registry.register("unwield", cmd_unwield, aliases=_ITEMS_ALIASES["unwield"], domain=DOMAIN)
    registry.register("unwear", cmd_unwear, aliases=_ITEMS_ALIASES["unwear"], domain=DOMAIN)
    registry.register("unequip", cmd_unequip, aliases=_ITEMS_ALIASES["unequip"], domain=DOMAIN)
    for cmd_name in _ITEM_TO_MOTOR:
        if cmd_name in {
            "get", "drop", "junk",
            "wear", "wield", "hold", "shield", "light", "equip", "equipment",
            "remove", "unwield", "unwear", "unequip",
        }:
            continue
        registry.register(
            cmd_name,
            stub(cmd_name, motor=_ITEM_TO_MOTOR[cmd_name], help_pt=f"Use: {cmd_name} <alvo>. Aguarda motor {_ITEM_TO_MOTOR[cmd_name]}.", help_en=f"Use: {cmd_name} <target>. Awaits {_ITEM_TO_MOTOR[cmd_name]} engine."),
            aliases=_ITEMS_ALIASES[cmd_name], domain=DOMAIN,
        )

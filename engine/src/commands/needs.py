"""Comandos de sobrevivência: drink, eat, needs."""
from __future__ import annotations

from typing import TYPE_CHECKING

from yggdrasil import component as component_mod
from yggdrasil import needs as needs_mod
from yggdrasil import character as char_mod
from yggdrasil import inventory as inv_mod
from commands.registry import CommandRegistry
from session.player import _bar_for

if TYPE_CHECKING:
    from yggdrasil.engine_host import EngineHost

DEFAULT_DRINK_AMOUNT = 30
DEFAULT_EAT_AMOUNT = 30


def _bar(session, value: int, max_value: int) -> str:
    return _bar_for(value, max_value, session.lang)


def _find_drinkable(node_loader, room_vnum):
    for node in node_loader.get_in_room(room_vnum):
        if node.get("kind") == "drinkable":
            return node
    return None


def register(registry: CommandRegistry, host: "EngineHost | None" = None) -> None:
    """Registra os comandos de necessidade: drink, eat, needs. Cada handler é definido internamente."""
    async def cmd_drink(session, args):
        """Bebe um node drinkable (poço, rio, etc.) — incrementa thirst."""
        if session._node_loader is None:
            await session.write_line(session.t("drink.no_node"))
            return
        node = _find_drinkable(session._node_loader, session.current_room)
        if node is None:
            await session.write_line(session.t("drink.no_node"))
            return
        eng = host.get("interactions") if host is not None else None
        node_vnum = node.get("vnum", "")
        node_name = session.pick(node.get("name", {}), session.lang)
        current_thirst = needs_mod.get_thirst(session._tag_store, session.entity_id)
        if current_thirst >= 100:
            await session.write_line(session.t("drink.you_are"))
            return
        if eng is not None:
            avail = eng.get_current(node_vnum)
            if avail <= 0:
                await session.write_line(session.t("drink.empty", name=node_name))
                return
            eng.consume(node_vnum, 1)
        needs_mod.drink(session._tag_store, session.entity_id, DEFAULT_DRINK_AMOUNT)
        await session.write_line(session.t("drink.success", name=node_name, amount=DEFAULT_DRINK_AMOUNT))

    async def _eat_cooked_food(session, it, vnum, crafted_id, crafted, meta):
        """Come um item CRAFTED marcado como food (ex: torta cozinhada).

        Aplica:
        - fome cheia (satiety do metadata)
        - effects dinâmicos (HP/MP) do CraftedItem
        - bonus_ticks de pause de fome (capped no max_hunger)
        - remove 1 unidade do inventário E do CraftedItem
        """
        # Nome: dinâmico (crafted) ou blueprint
        if crafted.get("name"):
            food_name = crafted["name"]
        else:
            bp = session._object_loader.get(vnum) if session._object_loader else None
            food_name = session.pick(bp.get("name", {}), session.lang) if bp else vnum
        # Effects do crafted
        effects = crafted.get("effects") or {}
        hp_bonus = int(effects.get("hp_bonus", 0))
        mp_bonus = int(effects.get("mp_bonus", 0))
        # Sacia fome
        satiety = int(meta.get("satiety", 100))
        bonus_ticks = int(meta.get("bonus_ticks", 0))
        needs_mod.eat(session._tag_store, session.entity_id, satiety)
        # Aplica bonus_ticks (pause de fome)
        if bonus_ticks > 0:
            needs_mod.set_hunger_pause(session._tag_store, session.entity_id, bonus_ticks)
        # Aplica effects
        if hp_bonus > 0:
            health = component_mod.get(session._tag_store, session.entity_id, "Health")
            if health is not None:
                new_hp = min(int(health.get("max_hp", 0)), int(health.get("hp", 0)) + hp_bonus)
                component_mod.attach(
                    session._tag_store, session.entity_id,
                    component_mod.Component(name="Health", tags={**health.tags, "hp": new_hp}),
                )
        # Remove do inventário
        inv_mod.Inventory.remove_item(session._tag_store, session.entity_id, vnum, 1)
        inv_mod.Inventory.remove_crafted_item(
            session._tag_store, session.entity_id, crafted_id, 1,
        )
        # Mensagem
        if bonus_ticks > 0:
            await session.write_line(session.t(
                "eat.cooked_success_bonus",
                name=food_name, hp=hp_bonus, mp=mp_bonus, satiety=satiety, bonus=bonus_ticks,
            ))
        else:
            await session.write_line(session.t(
                "eat.cooked_success",
                name=food_name, hp=hp_bonus, mp=mp_bonus, satiety=satiety,
            ))

    async def _eat_raw_food(session, it, vnum, mat_bp):
        """Come um MATERIAL cru com `tags: ["food"]` (ex: tangerina).

        Aplica:
        - fome cheia (satiety do material, default 33)
        - SEM effects (HP/MP) — o user come cru só pra saciar, não pra curar
        - SEM bonus_ticks (sem pause)
        - remove 1 unidade do inventário
        """
        satiety = int(mat_bp.get("satiety", 33))
        food_name = session.pick(mat_bp.get("name", {}), session.lang)
        needs_mod.eat(session._tag_store, session.entity_id, satiety)
        inv_mod.Inventory.remove_item(session._tag_store, session.entity_id, vnum, 1)
        await session.write_line(session.t(
            "eat.raw_success", name=food_name, satiety=satiety,
        ))

    async def _eat_object_food(session, it, vnum, obj_bp):
        """Come um OBJETO com category=food e consumable=true (ex: torta do shop).

        Aplica:
        - fome cheia (default 100, sem metadata dinâmico)
        - effects do blueprint (HP/MP)
        - SEM bonus_ticks (não é crafted)
        - remove 1 unidade do inventário
        """
        food_name = session.pick(obj_bp.get("name", {}), session.lang)
        effects = obj_bp.get("effects", {})
        hp_bonus = int(effects.get("hp_bonus", 0))
        mp_bonus = int(effects.get("mp_bonus", 0))
        needs_mod.eat(session._tag_store, session.entity_id, 100)
        if hp_bonus > 0:
            health = component_mod.get(session._tag_store, session.entity_id, "Health")
            if health is not None:
                new_hp = min(int(health.get("max_hp", 0)), int(health.get("hp", 0)) + hp_bonus)
                component_mod.attach(
                    session._tag_store, session.entity_id,
                    component_mod.Component(name="Health", tags={**health.tags, "hp": new_hp}),
                )
        inv_mod.Inventory.remove_item(session._tag_store, session.entity_id, vnum, 1)
        await session.write_line(session.t(
            "eat.object_success",
            name=food_name, hp=hp_bonus, mp=mp_bonus,
        ))

    async def _try_eat_item(session, it, vnum, crafted_id=None):
        """Tenta comer um item do inventário. Retorna True se comeu.

        3 paths (prioridade):
        1. CRAFTED FOOD: item com crafted_id cuja recipe tem food: true.
        2. RAW FOOD MATERIAL: material com tags: ["food"].
        3. OBJECT FOOD: objeto com category: "food" + consumable: true.
        """
        # 1. CRAFTED FOOD (priority) — usa metadata do CraftedItem
        if crafted_id:
            crafted = inv_mod.Inventory.get_crafted_item(
                session._tag_store, session.entity_id, crafted_id,
            )
            if crafted is not None:
                meta = crafted.get("metadata") or {}
                if meta.get("food"):
                    await _eat_cooked_food(session, it, vnum, crafted_id, crafted, meta)
                    return True
        # 2. RAW FOOD MATERIAL
        if session._material_loader is not None:
            mat_bp = session._material_loader.get(vnum)
            if mat_bp is not None and "food" in (mat_bp.get("tags") or []):
                await _eat_raw_food(session, it, vnum, mat_bp)
                return True
        # 3. OBJECT FOOD
        if session._object_loader is not None:
            obj_bp = session._object_loader.get(vnum)
            if obj_bp is not None and obj_bp.get("category") == "food" and obj_bp.get("consumable"):
                await _eat_object_food(session, it, vnum, obj_bp)
                return True
        return False

    def _item_display_name(it, vnum, session):
        """Retorna o nome display (pt/en) do item pra match de query."""
        if session._material_loader is not None:
            mat_bp = session._material_loader.get(vnum)
            if mat_bp is not None:
                return session.pick(mat_bp.get("name", {}), session.lang).lower()
        if session._object_loader is not None:
            obj_bp = session._object_loader.get(vnum)
            if obj_bp is not None:
                return session.pick(obj_bp.get("name", {}), session.lang).lower()
        return vnum.lower()

    async def cmd_eat(session, args):
        """Eat: come do inventário (cooked food > raw food material > object food).

        Argumentos:
        - sem args: come a primeira food comível do inventário
        - eat <nome>: procura item por nome, come se for food

        Mensagens:
        - inventário vazio/sem food — "não há nada para comer"
        - item específico não achado — "você não tem X"
        - item achado mas não é food — "X não é comível"
        """
        inv = inv_mod.Inventory._inv(session._tag_store, session.entity_id)
        if inv is None or not inv.get("items"):
            await session.write_line(session.t("eat.no_node"))
            return

        query = " ".join(args).strip().lower() if args else ""

        if not query:
            # Sem argumento: come a primeira food que achar (prioridade por path)
            for it in inv.get("items", []):
                vnum = it.get("vnum", "")
                crafted_id = it.get("crafted_id")
                if await _try_eat_item(session, it, vnum, crafted_id):
                    return
            # Inventário tem coisas, mas nenhuma comível
            await session.write_line(session.t("eat.no_node"))
            return

        # Com argumento: filtra por nome
        matches = []
        for it in inv.get("items", []):
            vnum = it.get("vnum", "")
            display = _item_display_name(it, vnum, session)
            if query in display or display in query:
                matches.append((it, vnum))

        if not matches:
            await session.write_line(session.t("eat.not_found", query=query))
            return

        # Tenta comer o(s) match(es)
        for it, vnum in matches:
            crafted_id = it.get("crafted_id")
            if await _try_eat_item(session, it, vnum, crafted_id):
                return

        # Match existe mas não é food
        await session.write_line(session.t("eat.not_food", query=query))

    async def cmd_needs(session, args):
        """Mostra barras de thirst/hunger (HUD minimalista do player)."""
        await session.write_line(session.t("needs.header"))
        thirst = needs_mod.get_thirst(session._tag_store, session.entity_id)
        hunger = needs_mod.get_hunger(session._tag_store, session.entity_id)
        # Health: defensivo (consistente com _eat_cooked_food)
        health = component_mod.get(session._tag_store, session.entity_id, "Health")
        hp = int(health.get("hp", 0)) if health is not None else 0
        max_hp = int(health.get("max_hp", 1)) if health is not None else 1
        lvl = char_mod.get_level(session._tag_store, session.entity_id)
        xp = char_mod.get_xp(session._tag_store, session.entity_id)
        xp_next = char_mod.get_xp_to_next(session._tag_store, session.entity_id)
        await session.write_line(
            session.t("needs.thirst", value=thirst, max=100, bar=_bar(session, thirst, 100))
        )
        await session.write_line(
            session.t("needs.hunger", value=hunger, max=100, bar=_bar(session, hunger, 100))
        )
        await session.write_line(
            session.t("needs.hp", value=hp, max=max_hp, bar=_bar(session, hp, max_hp))
        )
        if xp_next > 0:
            await session.write_line(
                session.t("needs.level", level=lvl, xp=int(xp), next=xp_next)
            )
        # Skills: mostra as principais
        from yggdrasil import skills as skills_mod
        sk = skills_mod.get_level(session._tag_store, session.entity_id, "gather")
        sc = skills_mod.get_level(session._tag_store, session.entity_id, "cook")
        sf = skills_mod.get_level(session._tag_store, session.entity_id, "forge")
        await session.write_line(
            session.t("needs.skills", gather=sk, cook=sc, forge=sf)
        )

    registry.register("drink", cmd_drink, aliases=["drink"], domain="items")
    registry.register("eat", cmd_eat, aliases=["eat"], domain="items")
    registry.register("needs", cmd_needs, aliases=["needs"], domain="util")


"""Comandos de movimento: go, flee, surrender."""
from __future__ import annotations

import random
from typing import TYPE_CHECKING

from yggdrasil import component as component_mod
from yggdrasil import position as position_mod
from yggdrasil import movement as movement_mod
from commands.registry import CommandRegistry
from shared.live_state import load_json

if TYPE_CHECKING:
    from yggdrasil.engine_host import EngineHost


def register(registry: CommandRegistry, host: "EngineHost | None" = None) -> None:
    """Registra os comandos de movimento: go (com direção), flee, surrender."""
    async def cmd_go(session, args):
        """Move o player em uma direção (norte/sul/leste/.../aliases PT-BR). Falha se exit não existe."""
        if not args:
            await session.write_line(session.t("move.no_direction"))
            return
        raw = args[0].lower()
        # Normaliza direção PT/EN/variantes pra canônica em inglês (north, south, ...)
        direction = registry._direction_aliases.get(raw, raw)
        room = session._room_loader.get(session.current_room)
        if room is None:
            await session.write_line(session.t("room.not_found"))
            return
        exits = room.get("exits", {})
        target_vnum = exits.get(direction)
        if not target_vnum:
            await session.write_line(session.t("move.cant"))
            return
        phase = str(session._tag_store.get("WORLD", "kairos.phase", "dawn"))
        unlocked = getattr(session, "_secret_passages", set())
        reputation = load_json("tyr/reputation.json", {}).get(session.entity_id, {})
        civic_state = load_json("citadel/sarn.json", {})
        allowed, reason = session._room_loader.access_status(
            target_vnum, phase=phase, unlocked=unlocked, reputation=reputation, civic_state=civic_state
        )
        if not allowed:
            await session.write_line(reason)
            return
        target_room = session._room_loader.get(target_vnum)
        traversable, travel_reason = movement_mod.passage_status(
            session._tag_store, session.entity_id, target_room
        )
        if not traversable:
            await session.write_line(travel_reason)
            return
        stamina_cost = movement_mod.movement_cost(target_room)
        moved, remaining, maximum = movement_mod.spend_stamina(
            session._tag_store, session.entity_id, stamina_cost
        )
        if not moved:
            await session.write_line(
                f"Você está exausto para seguir adiante ({remaining}/{maximum} de stamina; "
                f"precisa de {stamina_cost}). Descanse alguns pulsos."
            )
            return
        session.current_room = target_vnum
        position_mod.set_position(session._tag_store, session.entity_id, target_vnum, tick=0)
        direction_name = session.t(f"direction.{direction}")
        await session.write_line(session.t("move.you_went", direction=direction_name))
        # Materializa apenas entradas ausentes do manifesto. O helper nunca
        # clona entidades únicas já existentes e preserva mortos/cadáveres.
        from commands._helpers import spawn_mobs_in_room
        if session._mob_loader is not None:
            spawn_mobs_in_room(
                session._mob_loader, session._tag_store, target_vnum, tick=0
            )
        # Auto-look
        from commands.look import _look_room
        await _look_room(session)

    async def cmd_flee(session, args):
        """Tenta fugir do combate. 50% base chance; modificado por skills/condição."""
        from engines.ares.pulse import flee_chance, leave_combat
        combat = component_mod.get(session._tag_store, session.entity_id, "Combat")
        if combat is None or not combat.get("in_combat"):
            await session.write_line(session.t("flee.not_in_combat"))
            return
        if flee_chance(session._tag_store, session.entity_id):
            leave_combat(session._tag_store, session.entity_id)
            await session.write_line(session.t("flee.success"))
            room = session._room_loader.get(session.current_room)
            phase = str(session._tag_store.get("WORLD", "kairos.phase", "dawn"))
            unlocked = getattr(session, "_secret_passages", set())
            reputation = load_json("tyr/reputation.json", {}).get(session.entity_id, {})
            civic_state = load_json("citadel/sarn.json", {})
            exits = {
                direction: target for direction, target in session._room_loader.available_exits(room).items()
                if session._room_loader.access_status(
                    target, phase=phase, unlocked=unlocked, reputation=reputation, civic_state=civic_state
                )[0]
            } if room else {}
            if exits:
                chosen = random.choice(list(exits.keys()))
                target_vnum = exits[chosen]
                target_room = session._room_loader.get(target_vnum)
                stamina_cost = movement_mod.movement_cost(target_room)
                moved, remaining, maximum = movement_mod.spend_stamina(
                    session._tag_store, session.entity_id, stamina_cost
                )
                if not moved:
                    await session.write_line(
                        f"Você encontra uma saída, mas está exausto para fugir "
                        f"({remaining}/{maximum} de stamina)."
                    )
                    return
                session.current_room = target_vnum
                position_mod.set_position(session._tag_store, session.entity_id, target_vnum, tick=0)
                dir_name = session.t(f"direction.{chosen}")
                await session.write_line(session.t("flee.you_ran", direction=dir_name))
                from commands.look import _look_room
                await _look_room(session)
        else:
            # Pega nome do mob pra mensagem
            target_id = combat.get("target_id", "")
            name = target_id
            if session._mob_loader:
                bp = session._mob_loader.get(target_id)
                if bp:
                    name = session.pick(bp.get("name", {}), session.lang)
            await session.write_line(session.t("flee.fail", name=name))

    async def cmd_surrender(session, args):
        """Desiste do combate — entrega-se ao mob atual (encerra o combate)."""
        from engines.ares.pulse import leave_combat
        opponent = leave_combat(session._tag_store, session.entity_id)
        if opponent is None:
            await session.write_line(session.t("surrender.not_in_combat"))
            return
        await session.write_line(session.t("surrender.you_surrender"))

    async def cmd_travel_mode(session, args, mode: str, enabled: bool, text: str):
        movement_mod.set_traversal_mode(session._tag_store, session.entity_id, mode, enabled)
        await session.write_line(text)

    async def cmd_fly(session, args):
        await cmd_travel_mode(session, args, "fly", True, "Você se eleva do chão e passa a voar.")

    async def cmd_land(session, args):
        await cmd_travel_mode(session, args, "fly", False, "Você pousa com cuidado.")

    async def cmd_swim(session, args):
        await cmd_travel_mode(session, args, "swim", True, "Você se prepara para nadar.")

    async def cmd_dive(session, args):
        await cmd_travel_mode(session, args, "dive", True, "Você prende o fôlego e se prepara para mergulhar.")

    async def cmd_surface(session, args):
        movement_mod.set_traversal_mode(session._tag_store, session.entity_id, "dive", False)
        await session.write_line("Você retorna à superfície.")

    async def cmd_board(session, args):
        if not args:
            await session.write_line("Uso: embarcar <barco>.")
            return
        from commands.look import _find_inventory_item
        boat = _find_inventory_item(session, " ".join(args))
        if boat is None or not bool(boat.get("bp", {}).get("flags", {}).get("boat", False)):
            await session.write_line("Você precisa carregar uma embarcação apropriada.")
            return
        await cmd_travel_mode(session, args, "boat", True, "Você embarca e passa a navegar com ela.")

    async def cmd_disembark(session, args):
        await cmd_travel_mode(session, args, "boat", False, "Você desembarca.")

    registry.register("go", cmd_go, aliases=["go", "ir", "mover", "andar", "walk", "move", "caminhar", "viajar", "vai", "vou"], domain="movement")
    registry.register("flee", cmd_flee, aliases=["flee", "fugir", "foge", "correr", "corre", "escapar", "escapa", "run", "retreat"], domain="combat")
    registry.register("surrender", cmd_surrender, aliases=["surrender", "render", "rende", "rendição", "rendicao", "desistir", "desiste", "entregar-se", "entregar se"], domain="combat")
    registry.register("fly", cmd_fly, aliases=_stub_aliases("fly"), domain="movement")
    registry.register("land", cmd_land, aliases=_stub_aliases("land"), domain="movement")
    registry.register("swim", cmd_swim, aliases=["swim", "nadar", "nade"], domain="movement")
    registry.register("dive", cmd_dive, aliases=["dive", "mergulhar", "mergulhe"], domain="movement")
    registry.register("surface", cmd_surface, aliases=["surface", "subir à superfície", "subir a superficie", "emergir"], domain="movement")
    registry.register("board", cmd_board, aliases=["board", "embarcar", "embarque"], domain="movement")
    registry.register("disembark", cmd_disembark, aliases=["disembark", "desembarcar", "desembarque"], domain="movement")

    # Stubs de movimento secundário (postura, voo, etc)
    from commands._base import stub
    for cmd_name, motor in (
        ("stand", "ares"), ("sit", "ares"), ("rest", "ares"),
        ("sleep", "ares"), ("wake", "ares"), ("meditate", "hecate"),
        ("enter", "yggdrasil"), ("leave", "yggdrasil"),
        ("follow", "yggdrasil"), ("unfollow", "yggdrasil"),
        ("recall", "yggdrasil"), ("map", "yggdrasil"),
        ("home", "yggdrasil"), ("sethome", "yggdrasil"),
    ):
        registry.register(
            cmd_name, stub(cmd_name, motor=motor),
            aliases=_stub_aliases(cmd_name),
            domain="movement",
        )


_STUB_ALIASES = {
    "stand": ["stand", "ficar de pé", "levantar", "ficar de pe", "levanta"],
    "sit": ["sit", "sentar", "senta", "assentar"],
    "rest": ["rest", "descansar", "descansa", "repousar"],
    "sleep": ["sleep", "dormir", "dorme"],
    "wake": ["wake", "acordar", "acorda", "despertar"],
    "meditate": ["meditate", "meditar", "medita", "contemplar"],
    "enter": ["enter", "entrar", "entra"],
    "leave": ["leave", "sair da sala", "deixar"],
    "follow": ["follow", "seguir", "segue", "acompanhar", "acompanha"],
    "unfollow": ["unfollow", "parar de seguir", "largar", "soltar"],
    "fly": ["fly", "voar", "voa", "alçar voo", "alcar voo", "decolar"],
    "land": ["land", "pousar", "pousa", "aterrissar"],
    "recall": ["recall", "retornar", "retorna", "voltar pra casa", "evocar"],
    "map": ["map", "mapa"],
    "home": ["home", "casa", "lar", "residência", "residencia"],
    "sethome": ["sethome", "definir casa", "setar casa", "marcar lar"],
}


def _stub_aliases(name: str) -> list[str]:
    return _STUB_ALIASES.get(name, [name])


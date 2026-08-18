"""Comandos de movimento: go, flee, surrender."""
from __future__ import annotations

import random
from typing import TYPE_CHECKING

from yggdrasil import component as component_mod
from yggdrasil import position as position_mod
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
        session.current_room = target_vnum
        position_mod.set_position(session._tag_store, session.entity_id, target_vnum, tick=0)
        direction_name = session.t(f"direction.{direction}")
        await session.write_line(session.t("move.you_went", direction=direction_name))
        # Spawn mobs na sala nova
        if session._mob_loader is not None:
            from yggdrasil.mob_spawn import spawn_mob
            for bp in session._mob_loader.get_in_room(target_vnum):
                spawn_mob(session._tag_store, bp, tick=0)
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

    registry.register("go", cmd_go, aliases=["go", "ir", "mover", "andar", "walk", "move", "caminhar", "viajar", "vai", "vou"], domain="movement")
    registry.register("flee", cmd_flee, aliases=["flee", "fugir", "foge", "correr", "corre", "escapar", "escapa", "run", "retreat"], domain="combat")
    registry.register("surrender", cmd_surrender, aliases=["surrender", "render", "rende", "rendição", "rendicao", "desistir", "desiste", "entregar-se", "entregar se"], domain="combat")

    # Stubs de movimento secundário (postura, voo, etc)
    from commands._base import stub
    for cmd_name, motor in (
        ("stand", "ares"), ("sit", "ares"), ("rest", "ares"),
        ("sleep", "ares"), ("wake", "ares"), ("meditate", "hecate"),
        ("enter", "yggdrasil"), ("leave", "yggdrasil"),
        ("follow", "yggdrasil"), ("unfollow", "yggdrasil"),
        ("fly", "hecate"), ("land", "hecate"),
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


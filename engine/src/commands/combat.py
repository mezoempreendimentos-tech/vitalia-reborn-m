"""Comando attack — entra em combate persistente."""
from __future__ import annotations

from datetime import datetime, timezone
from typing import TYPE_CHECKING

from commands.registry import CommandRegistry
from yggdrasil.mob_spawn import is_mob_alive

if TYPE_CHECKING:
    from yggdrasil.engine_host import EngineHost


def register(registry: CommandRegistry, host: "EngineHost | None" = None) -> None:
    """Registra o comando attack (entra em combate com mob da sala)."""
    async def cmd_attack(session, args):
        """Ataca um mob na sala. Dispara `attack` no bus → Ares processa."""
        if session._mob_loader is None:
            await session.write_line(session.t("attack.no_mobs"))
            return
        query = args[0] if args else ""
        # Acha o mob na sala
        bp = None
        if query:
            bp = session._mob_loader.find_by_name(session.current_room, query)
        if bp is None:
            # Pega o primeiro mob vivo na sala
            for m in session._mob_loader.get_in_room(session.current_room):
                if m.get("vnum") and is_mob_alive(session._tag_store, m.get("vnum", "")):
                    bp = m
                    break
        if bp is None:
            await session.write_line(session.t("attack.nothing_here"))
            return
        target_id = bp.get("vnum", "")
        if not is_mob_alive(session._tag_store, target_id):
            await session.write_line(session.t("attack.target_dead"))
            return
        await session._bus.emit({
            "type": "attack", "source": "player", "target": target_id, "tick": 0,
            "timestamp": datetime.now(timezone.utc).isoformat(), "priority": "normal",
            "payload": {"attacker": session.entity_id, "defender": target_id},
        })
        mob_name = session.pick(bp.get("name", {}), session.lang)
        await session.write_line(session.t("attack.you_engage", name=mob_name))

    registry.register("attack", cmd_attack, aliases=["attack", "atacar", "ataca", "matar", "mata", "bater", "bate", "golpear", "golpeia", "ferir", "feri", "lutar", "luta", "hit", "kill", "fight", "melee", "duelar", "duela"], domain="combat")

    # Stubs de skills avançadas
    from commands._base import stub
    for cmd_name in (
        "kill", "hit", "assist", "gassist", "rescue", "backstab", "backflip",
        "bash", "kick", "trip", "seize", "combo", "whirlwind", "bandage",
        "shoot", "order", "murder", "practice",
    ):
        registry.register(
            cmd_name, stub(cmd_name, motor="ares"),
            aliases=_skill_aliases(cmd_name),
            domain="combat",
        )


_SKILL_ALIASES = {
    "kill": ["kill", "assassinar", "executar", "eliminar"],
    "hit": ["hit", "bater", "socar", "tackle", "golpear"],
    "assist": ["assist", "assistir", "ajudar", "socorrer"],
    "gassist": ["gassist", "assistir grupo"],
    "rescue": ["rescue", "resgatar", "salvar aliado"],
    "backstab": ["backstab", "apunhalar", "trair", "esfaquear pelas costas"],
    "backflip": ["backflip", "fazer estrela", "estrela", "cambalhota"],
    "bash": ["bash", "derrubar", "emburrar", "embestar"],
    "kick": ["kick", "chutar", "chute", "pontapear"],
    "trip": ["trip", "trombar", "tropeçar", "tropecar"],
    "seize": ["seize", "agarrar", "imobilizar", "grappling"],
    "combo": ["combo", "combate combinado", "ataque combinado"],
    "whirlwind": ["whirlwind", "redemoinho", "tornado"],
    "bandage": ["bandage", "curar", "atadura", "estancar"],
    "shoot": ["shoot", "atirar", "disparar", "arco"],
    "order": ["order", "ordenar", "mandar", "comandar"],
    "murder": ["murder", "assassinar", "matar traiçoeiramente"],
    "practice": ["practice", "praticar", "treinar", "treina"],
}


def _skill_aliases(name: str) -> list[str]:
    return _SKILL_ALIASES.get(name, [name])


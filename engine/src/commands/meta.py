"""Comandos meta: quit. Help é dinâmico em commands/info.py."""
from __future__ import annotations

from typing import TYPE_CHECKING

from commands.registry import CommandRegistry

if TYPE_CHECKING:
    from yggdrasil.engine_host import EngineHost


def register(registry: CommandRegistry, host: "EngineHost | None" = None) -> None:
    """Registra os comandos meta (quit/sair) no registry."""
    async def cmd_quit(session, args):
        """Encerra a sessão do player (desliga o socket)."""
        await session.write_line(session.t("goodbye"))
        session.alive = False

    # Help é registrado por commands/info.py (cmd_help dinâmico)
    registry.register("quit", cmd_quit, aliases=["quit", "sair", "q", "bye", "tchau", "exit", "adeus", "fui"], domain="util")


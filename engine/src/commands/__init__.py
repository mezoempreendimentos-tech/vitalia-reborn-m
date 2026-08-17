"""Commands — superfície de comandos do Aethernus."""
from __future__ import annotations

import logging
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from yggdrasil.engine_host import EngineHost

from commands.registry import CommandRegistry
# Re-exporta CommandHandler do _base.py pra API pública consistente
from commands._base import CommandHandler

log = logging.getLogger("yggdrasil.commands")


# Ordem importa: angra registra "pegar" como gather; items registra "agarrar" como get.
def _register_all(registry: CommandRegistry, host: "EngineHost | None" = None) -> None:
    from commands import (  # type: ignore[import-not-found]
        angra,
        character,
        combat,
        comms,
        hecate,
        info,
        items,
        jordh,
        movement,
        socials,
        toggles,
        util,
        world,
        wiz,
        # Módulos preservados da outra personalidade
        look,
        meta,
        needs as needs_mod,
        progression,
        bounty,
    )
    # Stubs primeiro (não conflitam com handlers reais)
    info.register(registry, host)
    movement.register(registry, host)
    combat.register(registry, host)
    items.register(registry, host)
    comms.register(registry, host)
    character.register(registry, host)
    hecate.register(registry, host)
    jordh.register(registry, host)
    world.register(registry, host)
    progression.register(registry, host)
    bounty.register(registry, host)
    socials.register(registry, host)
    toggles.register(registry, host)
    util.register(registry, host)
    wiz.register(registry, host)
    # Handlers reais (look, drink, eat, help, quit, angra commands) por último
    look.register(registry, host)
    needs_mod.register(registry, host)
    meta.register(registry, host)
    angra.register(registry, host)


def build_registry(host: "EngineHost | None" = None) -> CommandRegistry:
    """Constrói o CommandRegistry agregando handlers de todos os domínios."""
    registry = CommandRegistry()
    _register_all(registry, host)
    log.info("CommandRegistry construído: %d comando(s)", len(registry.list_commands()))
    return registry


# Compat: nome antigo
def register_all(registry: CommandRegistry, host: "EngineHost | None" = None) -> None:
    """Compat: alias."""
    _register_all(registry, host)


__all__ = ["build_registry", "register_all", "CommandHandler"]

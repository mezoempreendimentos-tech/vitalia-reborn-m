"""Shim de compat — `yggdrasil.commands` re-exporta de `commands`.

A partir de 2026-08-10 o pacote canônico de comandos é `src/commands/`.
Este shim existe pra manter compat com imports legados do tipo:

    from yggdrasil.commands import CommandRegistry
    from yggdrasil.commands import register_all

que aparecem em testes antigos e em alguns smokes. Não usar em código novo.
"""
from __future__ import annotations

# Re-exporta o que `yggdrasil.commands` historicamente expôs.
from commands.registry import CommandRegistry, CommandHandler  # noqa: F401
from commands import register_all  # noqa: F401

__all__ = ["CommandRegistry", "CommandHandler", "register_all"]

"""Comandos — base, helpers, abstração de stub.

Define o tipo `CommandHandler` e a fábrica `stub()` que cria handlers
"motor pendente". Quando o motor nascer, o handler é substituído por uma
versão real (não mexe na infra).
"""
from __future__ import annotations

import logging
from typing import Any, Awaitable, Callable

log = logging.getLogger("yggdrasil.commands.base")

CommandHandler = Callable[[Any, list[str]], Awaitable[None]]


def stub(
    cmd_name: str,
    motor: str | None = None,
    *,
    usage_pt: str | None = None,
    usage_en: str | None = None,
    pending_pt: str | None = None,
    pending_en: str | None = None,
    help_pt: str | None = None,
    help_en: str | None = None,
) -> CommandHandler:
    """Cria um handler stub que envia 'motor pendente' estilizado."""
    async def handler(session: Any, args: list[str]) -> None:
        """Handler genérico (stub) — usado por todos os comandos que ainda não foram implementados."""
        if args and usage_pt is not None:
            text = usage_pt if session.lang == "pt" else (usage_en or usage_pt)
            await session.write_line(text)
            return
        if not args and help_pt is not None:
            text = help_pt if session.lang == "pt" else (help_en or help_pt)
            await session.write_line(text)
            return
        if session.lang == "pt":
            if pending_pt is not None:
                text = pending_pt
            elif motor:
                text = (
                    f"O comando '{cmd_name}' aguarda o motor {motor.capitalize()} "
                    f"despertar nos Panteões do Tártaro."
                )
            else:
                text = f"O comando '{cmd_name}' ainda não está ativo."
        else:
            if pending_en is not None:
                text = pending_en
            elif motor:
                text = (
                    f"The '{cmd_name}' command awaits the {motor.capitalize()} "
                    f"engine to awaken."
                )
            else:
                text = f"The '{cmd_name}' command is not yet active."
        await session.write_line(text)

    return handler


def needs_args(
    cmd_name: str,
    *,
    usage_pt: str,
    usage_en: str,
) -> CommandHandler:
    """Handler que exige ao menos um arg."""
    async def handler(session: Any, args: list[str]) -> None:
        """Handler concreto — chama o callable passado pelo caller (registry real)."""
        if not args:
            text = usage_pt if session.lang == "pt" else usage_en
            await session.write_line(text)
            return
        if session.lang == "pt":
            await session.write_line(
                f"O comando '{cmd_name}' recebeu '{' '.join(args)}' mas "
                f"aguarda o motor correspondente."
            )
        else:
            await session.write_line(
                f"The '{cmd_name}' command got '{' '.join(args)}' but "
                f"its engine has not yet awakened."
            )
    return handler


def help_only(
    cmd_name: str,
    *,
    help_pt: str,
    help_en: str,
) -> CommandHandler:
    """Handler que devolve só o texto de help."""
    async def handler(session: Any, args: list[str]) -> None:
        text = help_pt if session.lang == "pt" else help_en
        await session.write_line(text)
    return handler


__all__ = ["CommandHandler", "stub", "needs_args", "help_only"]

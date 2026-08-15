"""Utilitários — save, version, motd, news, info, socials, commands."""
from __future__ import annotations

from typing import TYPE_CHECKING, Any

from commands._base import stub

if TYPE_CHECKING:
    from yggdrasil.engine_host import EngineHost


_UTIL_ALIASES: dict[str, list[str]] = {
    "save": ["salvar", "save", "gravar"],
    "version": ["versão", "versao", "version"],
    "motd": ["mensagem do dia", "motd"],
    "news": ["novidades", "news"],
    "policy": ["políticas", "politicas", "policy", "regras"],
    "credits": ["créditos", "creditos", "credits"],
    "info": ["info", "informação", "informacao"],
}


def register(registry: Any, host: "EngineHost | None") -> None:
    """Registra todos os comandos utilitários no registry."""
    for cmd_name in _UTIL_ALIASES:
        registry.register(
            cmd_name,
            stub(cmd_name, motor="yggdrasil"),
            aliases=_UTIL_ALIASES[cmd_name],
            domain="util",
        )

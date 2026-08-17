"""Comandos de personagem — setdesc, password, color, nick, home, etc.

Stubs: tudo. Tier 1 do Evennia vive aqui.
"""
from __future__ import annotations

from typing import TYPE_CHECKING, Any

from commands._base import stub

if TYPE_CHECKING:
    from yggdrasil.engine_host import EngineHost


_CHAR_ALIASES: dict[str, list[str]] = {
    "setdesc": ["descrição", "descrever", "descricao", "setdesc", "set description"],
    "password": ["senha", "password", "pwd", "trocar senha", "mudar senha"],
    "color": ["cor", "cores", "ansi", "color", "cor256", "tema"],
    "encoding": ["codificação", "encoding", "utf8", "utf-8", "latin1", "iso-8859-1"],
    "screenreader": ["leitor de tela", "leitor", "screenreader", "acessibilidade", "a11y"],
    "style": ["estilo", "style", "tema visual", "header"],
    "nick": ["apelido", "nickname", "nicks", "alias", "nick"],
    "title": ["título", "titulo", "title"],
    "pretitle": ["pré-título", "pre-titulo", "pretitle"],
    "afk": ["afk", "ausente"],
    "retell": ["retell", "recontar"],
}


def register(registry: Any, host: "EngineHost | None") -> None:
    """Registra todos os comandos de personagem no registry."""
    for cmd_name in _CHAR_ALIASES:
        registry.register(
            cmd_name,
            stub(
                cmd_name, motor="yggdrasil",
                pending_pt=f"O comando '{cmd_name}' aguarda o motor do Personagem.",
                pending_en=f"The '{cmd_name}' command awaits the Character engine.",
            ),
            aliases=_CHAR_ALIASES[cmd_name],
            domain="character",
        )

"""Toggles — brief, compact, autoloot, autoexits, etc."""
from __future__ import annotations

from typing import TYPE_CHECKING, Any

from commands._base import stub

if TYPE_CHECKING:
    from yggdrasil.engine_host import EngineHost


_TOGGLE_ALIASES: dict[str, list[str]] = {
    "brief": ["breve", "br", "brief", "curto"],
    "compact": ["compacto", "comp", "compact", "sem linha"],
    "autoexits": ["saídas auto", "autoexits", "exits auto", "saidas auto"],
    "autoassist": ["autoassistir", "autoassist", "assistir auto"],
    "autodoor": ["autoporta", "autodoor", "porta auto"],
    "autogold": ["autoouro", "autogold", "ouro auto", "auto gold"],
    "autokey": ["autochave", "autokey", "chave auto"],
    "autoloot": ["autosaque", "autoloot", "loot auto", "auto loot"],
    "automap": ["automapa", "automap", "mapa auto"],
    "autosac": ["autosacrifício", "autosacrificio", "autosac", "sacrifício auto", "sacrificio auto"],
    "autosplit": ["autodivisão", "autodivisao", "autosplit", "split auto"],
    "autotitle": ["autotítulo", "autotitulo", "autotitle", "título auto", "titulo auto"],
    "display": ["display", "tela"],
    "prompt": ["prompt", "indicador"],
    "prefedit": ["prefeditar", "prefedit", "preferências", "preferencias"],
    "toggle": ["alternar", "toggle", "inverter"],
}


def register(registry: Any, host: "EngineHost | None") -> None:
    """Registra todos os toggles no registry."""
    for cmd_name in _TOGGLE_ALIASES:
        registry.register(
            cmd_name,
            stub(cmd_name, motor="yggdrasil"),
            aliases=_TOGGLE_ALIASES[cmd_name],
            domain="toggles",
        )

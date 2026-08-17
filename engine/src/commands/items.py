"""Comandos de itens — get, drop, put, give, wear, wield, hold, etc.

Stubs: tudo (drink/eat já estão em commands/needs.py).
"""
from __future__ import annotations

from typing import TYPE_CHECKING, Any

from commands._base import stub

if TYPE_CHECKING:
    from yggdrasil.engine_host import EngineHost


_ITEMS_ALIASES: dict[str, list[str]] = {
    "get": ["pegar", "agarrar", "tomar", "apanhar", "get", "take", "coletar", "coleta"],
    "drop": ["largar", "soltar", "drop", "abandonar", "abandona"],
    "put": ["colocar", "guardar", "put", "meter"],
    "give": ["dar", "entregar", "give", "oferecer", "oferece"],
    "wear": ["vestir", "equipar", "wear", "pôr", "por"],
    "wield": ["empunhar", "embainhar", "wield", "brandir", "sacou"],
    "hold": ["segurar", "hold", "carregar"],
    "grab": ["agarrar", "grab", "tomar"],
    "remove": ["tirar", "desequipar", "remove", "despir"],
    "sip": ["sorver", "provar", "sip", "golfar"],
    "taste": ["provar", "degustar", "taste", "lambar"],
    "pour": ["despejar", "verter", "pour", "esvaziar"],
    "fill": ["encher", "fill", "abastecer"],
    "quaff": ["tomar poção", "tomar pocao", "beber poção", "beber pocao", "quaff"],
    "recite": ["recitar", "recite", "ler pergaminho", "usar pergaminho"],
    "use": ["usar", "use", "utilizar"],
    "sacrifice": ["sacrificar", "sacrifice", "oferecer sacrifício", "oferecer sacrificio"],
    "junk": ["jogar fora", "junk", "descartar", "lixo"],
    "donate": ["doar", "donate", "doação", "doacao"],
    "envenom": ["envenenar", "envenom", "intoxicar", "tóxica", "toxica"],
    "taint": ["contaminar", "taint", "corromper"],
}

_ITEM_TO_MOTOR: dict[str, str] = {
    "get": "yggdrasil", "drop": "yggdrasil", "put": "yggdrasil",
    "give": "yggdrasil", "wear": "yggdrasil", "wield": "yggdrasil",
    "hold": "yggdrasil", "grab": "yggdrasil", "remove": "yggdrasil",
    "sip": "interactions", "taste": "interactions",
    "pour": "interactions", "fill": "interactions",
    "quaff": "hecate", "recite": "hecate", "use": "hecate",
    "envenom": "hecate", "taint": "hecate",
    "junk": "yggdrasil", "donate": "hermes", "sacrifice": "yggdrasil",
}


def register(registry: Any, host: "EngineHost | None") -> None:
    """Registra todos os comandos de itens no registry."""
    DOMAIN = "items"
    for cmd_name in _ITEM_TO_MOTOR:
        registry.register(
            cmd_name,
            stub(
                cmd_name,
                motor=_ITEM_TO_MOTOR[cmd_name],
                help_pt=f"Use: {cmd_name} <alvo>. Aguarda motor {_ITEM_TO_MOTOR[cmd_name]}.",
                help_en=f"Use: {cmd_name} <target>. Awaits {_ITEM_TO_MOTOR[cmd_name]} engine.",
            ),
            aliases=_ITEMS_ALIASES[cmd_name],
            domain=DOMAIN,
        )

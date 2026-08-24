"""Cores ANSI para telnet — color scheme do Aethernus.

Slice 2026-08-11: identifição rápida de tipos no `look`, `examine`,
`inventory`, `who`, etc. Cores diferentes por tipo (mobs, nodes, items,
exits, players, etc).

Modelo:
- Templates i18n usam tokens `{c_mob}`, `{c_node}`, etc.
- `apply_colors(text, enabled)` substitui tokens por códigos ANSI.
- Toggle por player: `nocolor` (alias: `cor`, `cores`).
- Default: cores ON (terminais modernos suportam ANSI).

Telnet negotiate ANSI: futuro (v0.3+). Por enquanto, a gente assume
que o cliente é compatível — o player pode desligar com `nocolor`.
"""
from __future__ import annotations

import re

log_module_name = "yggdrasil.colors"

# Códigos ANSI 8/16-color (compatíveis com a maioria dos terminais)
COLOR_RESET = "\x1b[0m"

# Mapa: token → código ANSI
COLORS: dict[str, str] = {
    # Mobs
    "mob":           "\x1b[31m",  # red (hostile default)
    "mob_friendly":  "\x1b[32m",  # green
    "mob_neutral":   "\x1b[33m",  # yellow
    "mob_boss":      "\x1b[1;91m",  # bold bright red

    # Nodes (interagíveis no mundo)
    "node":          "\x1b[36m",  # cyan
    "node_resource": "\x1b[1;36m",  # bold cyan (recurso extraível)

    # Items / inventory
    "item":          "\x1b[37m",  # white
    "item_rare":     "\x1b[95m",  # bright magenta
    "item_quest":    "\x1b[33m",  # yellow (quest item)
    "item_corpse":   "\x1b[90m",  # gray
    "item_ground":   "\x1b[32m",  # green (itens no chão — fácil de identificar)
    "corpse":        "\x1b[1;91m",  # bold bright red (cadáveres)

    # Navegação
    "exit":          "\x1b[34m",  # blue
    "door":          "\x1b[35m",  # magenta

    # Players
    "player":        "\x1b[93m",  # bright yellow
    "player_self":   "\x1b[1;93m",  # bold bright yellow

    # UI / feedback
    "header":        "\x1b[1;37m",  # bold white
    "damage":        "\x1b[91m",  # bright red
    "heal":          "\x1b[92m",  # bright green
    "magic":         "\x1b[96m",  # bright cyan
    "xp":            "\x1b[33m",  # yellow
    "gold":          "\x1b[33m",  # yellow
    "error":         "\x1b[1;91m",  # bold bright red
    "info":          "\x1b[94m",  # bright blue
    "muted":         "\x1b[90m",  # gray

    # Elementos (lore de Hécate)
    "lightning":     "\x1b[1;33m",  # bold yellow (raio — destreza, impacto rápido)
    "earth":         "\x1b[38;5;130m",  # 256-color sienna/marrom (terra — peso, lentidão)

    # Reset
    "reset":         COLOR_RESET,
}

# Regex para casar tokens {c_X} onde X é alfanumérico + underscore
_TOKEN_RE = re.compile(r'\{c_(\w+)\}')


def apply_colors(text: str, enabled: bool) -> str:
    """Aplica (ou remove) tokens de cor num texto.

    Args:
        text: texto possivelmente contendo tokens `{c_X}`.
        enabled: se True, substitui tokens por códigos ANSI.
                 se False, remove tokens completamente.

    Returns:
        Texto processado, pronto pra enviar pro telnet.
    """
    if not text:
        return text
    if enabled:
        # Substitui cada {c_X} pelo código correspondente
        def _replace(m: re.Match) -> str:
            key = m.group(1)
            return COLORS.get(f"c_{key}", COLORS.get(key, ""))
        # Tenta primeiro com prefixo c_ (formato novo)
        result = _TOKEN_RE.sub(_replace, text)
        return result
    else:
        # Remove tokens {c_X} completamente
        return _TOKEN_RE.sub("", text)


def wrap(text: str, kind: str, enabled: bool = True) -> str:
    """Envelopa um texto com cor `kind` (atalho).

    Args:
        text: texto a envelopar.
        kind: nome da cor (mob, node, item, etc).
        enabled: se False, retorna texto sem cor.

    Returns:
        Texto colorido: "<code>{text}<reset>" se enabled, else {text}.
    """
    if not enabled:
        return text
    code = COLORS.get(kind, "")
    if not code:
        return text
    return f"{code}{text}{COLOR_RESET}"

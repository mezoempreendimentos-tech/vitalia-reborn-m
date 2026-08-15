"""i18n — utilidades de internacionalização.

Suporta dois idiomas na v0.1: 'en' e 'pt'. Fallback: en → pt → "".
"""
from __future__ import annotations

import logging
from typing import Any

log = logging.getLogger("yggdrasil.i18n")

# Idiomas suportados.
SUPPORTED = ("en", "pt")

# Ordem de fallback quando o idioma pedido não tem a chave.
FALLBACK_ORDER: dict[str, tuple[str, ...]] = {
    "en": ("en", "pt"),
    "pt": ("pt", "en"),
}


def pick(text: dict[str, Any], lang: str) -> str:
    """Pega o texto no idioma pedido, com fallback.

    Procura o idioma do jogador. Se não tiver, tenta 'en'. Se 'en'
    também não tiver, tenta 'pt'. Se nem 'pt' tiver, retorna "".

    Args:
        text: dict {lang: texto}.
        lang: idioma pedido (ex: 'en', 'pt').

    Returns:
        O texto no idioma disponível, ou string vazia.
    """
    if not isinstance(text, dict):
        return str(text) if text is not None else ""
    # Idioma pedido
    if lang in text:
        return str(text[lang])
    # Fallback
    for fallback in FALLBACK_ORDER.get(lang, ("en", "pt")):
        if fallback in text:
            return str(text[fallback])
    # Nada
    return ""


def normalize_lang(lang: str | None) -> str:
    """Normaliza um código de idioma para o canônico ('en' ou 'pt').

    'pt-BR' → 'pt', 'en-US' → 'en', 'fr' → 'pt' (default).
    """
    if not lang:
        return "pt"
    lang = lang.lower().strip()
    if lang.startswith("en"):
        return "en"
    if lang.startswith("pt"):
        return "pt"
    return "pt"  # default

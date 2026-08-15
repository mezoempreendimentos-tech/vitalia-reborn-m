"""i18n re-export — TRANSLATIONS vive em session/player.py."""
from __future__ import annotations

from session.player import TRANSLATIONS  # noqa: F401

T = TRANSLATIONS


def tr(lang: str, key: str, **kwargs: object) -> str:
    """Helper pra traduzir uma `reason` de erro do Angra/Craft/Gather/Skin via session.t()."""
    strings = TRANSLATIONS.get(lang, TRANSLATIONS["pt"])
    template = strings.get(key) or TRANSLATIONS["pt"].get(key, key)
    if not kwargs:
        return template
    try:
        return template.format(**kwargs)
    except KeyError:
        return template


__all__ = ["TRANSLATIONS", "T", "tr"]

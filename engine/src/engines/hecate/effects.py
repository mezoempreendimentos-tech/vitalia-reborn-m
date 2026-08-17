"""EffectTable — tabela declarativa de effects por (verb, element_tier).

Slice 1: 8 verbos × 6 elementos t1 = 48 entries.
Slice 4 expande pra 8 × 18 (incluindo t2/t3 com tier_factor).

Cada entry é um dict com `kind` + params. Engine lê e aplica via
`apply_effect(target, effect_entry, tier_factor)`.
"""
from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any

log = logging.getLogger("yggdrasil.engines.hecate.effects")


class EffectTable:
    """Lookup table: (verb, element_word) → effect entry (dict)."""

    def __init__(self, data_path: Path) -> None:
        self._effects: dict[tuple[str, str], dict[str, Any]] = {}
        self._load(data_path)

    def _load(self, data_path: Path) -> None:
        if not data_path.exists():
            raise FileNotFoundError(f"effects.json não encontrado: {data_path}")
        with open(data_path, encoding="utf-8") as f:
            data = json.load(f)
        for composite_key, entry in data.get("effects", {}).items():
            # composite_key = "cast.ignis" (verb.element)
            parts = composite_key.split(".", 1)
            if len(parts) != 2:
                log.warning("effect key inválida: %r", composite_key)
                continue
            verb, element_word = parts
            self._effects[(verb, element_word)] = entry
        log.info("EffectTable: %d effects carregados", len(self._effects))

    def get(self, verb: str, element_word: str) -> dict[str, Any] | None:
        """Busca effect por (verb, element_word).

        `element_word` é a palavra canônica tier-1 (ex: "ignis", "aer"),
        não o key (ex: "ignis.t1"). A tier é aplicada depois via
        `apply_tier_factor()`.
        """
        return self._effects.get((verb.lower(), element_word.lower()))

    def has(self, verb: str, element_word: str) -> bool:
        return (verb.lower(), element_word.lower()) in self._effects

    def known_effects(self) -> list[tuple[str, str]]:
        """Retorna lista [(verb, element_word), ...] ordenada."""
        return sorted(self._effects.keys())

    def __len__(self) -> int:
        return len(self._effects)

    def __contains__(self, key: tuple[str, str]) -> bool:
        return key in self._effects

"""ElementRegistry — 6 elementos × 3 tiers = 18 entries.

Modelo procedural do Hécate: cada elemento tem 3 variantes (tier 1 base,
tier 2 refinado, tier 3 lendário). Player estuda cada variante via scroll
(consumindo catalisador em t2/t3). Engine lê daqui pra cost/resolve.

Lookup keys: `"<word>.t<n>"` (ex: `"ignis.t1"`, `"aer.t2"`).
Aliases PT ("fogo", "vento") também aceitos via normalize_alias().
"""
from __future__ import annotations

import json
import logging
from dataclasses import dataclass
from pathlib import Path
from typing import Any

log = logging.getLogger("yggdrasil.engines.hecate.elements")


@dataclass(frozen=True)
class Element:
    """Elemento arcano com metadados de tier."""

    key: str               # ex: "ignis.t1"
    name_en: str           # ex: "ignis"
    name_pt: str           # ex: "fogo"
    element: str           # ex: "fire" (categoria elemental, não tier-aware)
    tier: int              # 1, 2 ou 3
    base_cost: int         # contribuição de MP por tier


class ElementRegistry:
    """Catálogo imutável de elementos (6 × 3 = 18)."""

    def __init__(self, data_path: Path) -> None:
        self._by_key: dict[str, Element] = {}
        self._by_pt_alias: dict[str, str] = {}  # "fogo" → "ignis.t1"
        self._by_en_alias: dict[str, str] = {}  # "ignis" → "ignis.t1"
        self._load(data_path)

    def _load(self, data_path: Path) -> None:
        if not data_path.exists():
            raise FileNotFoundError(f"elements.json não encontrado: {data_path}")
        with open(data_path, encoding="utf-8") as f:
            data = json.load(f)
        for key, entry in data.get("elements", {}).items():
            elem = Element(
                key=key,
                name_en=entry["name_en"],
                name_pt=entry["name_pt"],
                element=entry["element"],
                tier=int(entry["tier"]),
                base_cost=int(entry["base_cost"]),
            )
            self._by_key[key] = elem
            self._by_pt_alias[entry["name_pt"].lower()] = key
            self._by_en_alias[entry["name_en"].lower()] = key
        log.info("ElementRegistry: %d elementos carregados", len(self._by_key))

    def get(self, key: str) -> Element | None:
        """Retorna o elemento pelo key canônico (`<word>.t<n>`)."""
        return self._by_key.get(key)

    def resolve(self, word: str) -> Element | None:
        """Resolve um nome (EN ou PT, qualquer tier) → Element.

        Aceita:
            "ignis"      → ignis.t1 (assume t1 default)
            "ignis.t2"   → ignis.t2
            "fogo"       → ignis.t1
            "fogo.t2"    → ignis.t2
            "chama"      → ignis.t2 (alias PT direto)

        Se `word` não tem sufixo de tier, assume t1.
        """
        word = word.strip().lower()
        if not word:
            return None
        # Tenta key exato
        if word in self._by_key:
            return self._by_key[word]
        # Tenta alias direto (EN ou PT)
        if word in self._by_en_alias:
            return self._by_key[self._by_en_alias[word]]
        if word in self._by_pt_alias:
            return self._by_key[self._by_pt_alias[word]]
        # Tenta com sufixo .t1 (default)
        if f"{word}.t1" in self._by_key:
            return self._by_key[f"{word}.t1"]
        return None

    def all_t1(self) -> list[Element]:
        """Retorna todos os 6 elementos tier 1 (pra efeitos base)."""
        return [e for e in self._by_key.values() if e.tier == 1]

    def all_keys(self) -> list[str]:
        return sorted(self._by_key.keys())

    def __len__(self) -> int:
        return len(self._by_key)

    def __contains__(self, key: str) -> bool:
        return key in self._by_key

"""AdverbRegistry — 3 advérbios de scope.

`sala` e `área` colapsam no mesmo (não conseguimos definir área
específica num MUD textual). Apenas `self`, `target`, `room` são válidos.

Cada adverb tem custo de MP adicional e scope (caster/single/room).
"""
from __future__ import annotations

import json
import logging
from dataclasses import dataclass
from pathlib import Path

log = logging.getLogger("yggdrasil.engines.hecate.adverbs")


@dataclass(frozen=True)
class Adverb:
    """Advérbio de targeting (scope)."""

    key: str           # "self" | "target" | "room"
    name_en: str       # "self"
    name_pt: str       # "em si"
    scope: str         # "caster" | "single" | "room"
    cost: int          # MP extra


class AdverbRegistry:
    """Catálogo de advérbios (3)."""

    def __init__(self, data_path: Path) -> None:
        self._by_key: dict[str, Adverb] = {}
        self._by_pt_alias: dict[str, str] = {}
        self._load(data_path)

    def _load(self, data_path: Path) -> None:
        if not data_path.exists():
            raise FileNotFoundError(f"adverbs.json não encontrado: {data_path}")
        with open(data_path, encoding="utf-8") as f:
            data = json.load(f)
        for key, entry in data.get("adverbs", {}).items():
            adv = Adverb(
                key=key,
                name_en=entry["name_en"],
                name_pt=entry["name_pt"],
                scope=entry["scope"],
                cost=int(entry["cost"]),
            )
            self._by_key[key] = adv
            # Aliases PT canônicos (sem o "em", "no", "na" preposição)
            pt = entry["name_pt"].lower()
            self._by_pt_alias[pt] = key
        log.info("AdverbRegistry: %d advérbios carregados", len(self._by_key))

    def get(self, key: str) -> Adverb | None:
        return self._by_key.get(key)

    def resolve(self, word: str) -> Adverb | None:
        """Resolve um nome (EN ou PT) → Adverb.

        Aceita: "self", "em si", "target", "no alvo", "room", "na sala",
        "em área", "area", "área" (todas caem em uma das 3 keys).
        """
        word = word.strip().lower()
        if not word:
            return None
        if word in self._by_key:
            return self._by_key[word]
        # Strip prepositions comuns
        for prep in ("em ", "no ", "na ", "à ", "a "):
            if word.startswith(prep):
                word = word[len(prep):]
                break
        if word in self._by_key:
            return self._by_key[word]
        # Aliases PT
        if word in self._by_pt_alias:
            return self._by_key[self._by_pt_alias[word]]
        # "área"/"area" caem em room
        if word in ("area", "área", "sala", "room"):
            return self._by_key["room"]
        if word in ("alvo", "target", "inimigo", "mob"):
            return self._by_key["target"]
        if word in ("si", "self", "eu", "mim", "mesmo"):
            return self._by_key["self"]
        return None

    def all_keys(self) -> list[str]:
        return sorted(self._by_key.keys())

    def __len__(self) -> int:
        return len(self._by_key)

    def __contains__(self, key: str) -> bool:
        return key in self._by_key

"""Biomes — tabela declarativa de biomas (Jordh Slice E1).

Lê `data/jordh/biomes.json` e expõe lookups:
    - get_biome(biome_id) -> dict (parent OR subbiome resolved)
    - get_modifier(biome_id, modifier_key) -> float
    - is_subbiome(biome_id) -> bool
    - get_parent(biome_id) -> str | None
    - list_biomes() -> list[str]
    - list_subbiomes() -> list[str]
    - get_weather_tendency(biome_id) -> dict[str, float]

Princípio: dados > código. Tabela JSON editável, código só lookup.
Subbiomas herdam modifiers do parent (override dos campos presentes).
"""
from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any

log = logging.getLogger("yggdrasil.engines.jordh.biomes")

# Default fallback
DEFAULT_BIOME = "plains"
DEFAULT_MODIFIER = 1.0


class Biomes:
    """Wrapper sobre `biomes.json`. Carrega uma vez, expõe lookups."""

    def __init__(self, biomes_path: Path | None = None) -> None:
        self._path = biomes_path
        self._biomes: dict[str, Any] = {}
        self._subbiomes: dict[str, Any] = {}
        if biomes_path is not None and biomes_path.exists():
            try:
                with open(biomes_path, encoding="utf-8") as f:
                    data = json.load(f)
                self._biomes = data.get("biomes", {})
                self._subbiomes = data.get("subbiomes", {})
                log.info(
                    "biomes: carregado de %s (%d biomas, %d subbiomas)",
                    biomes_path, len(self._biomes), len(self._subbiomes),
                )
            except (OSError, json.JSONDecodeError) as e:
                log.error("biomes: falha ao ler %s: %s", biomes_path, e)
        else:
            log.warning("biomes: path não existe (%s), usando tabela vazia", biomes_path)

    def get_biome(self, biome_id: str) -> dict[str, Any] | None:
        """Retorna biome resolvido (parent + overrides de subbiome merged)."""
        if biome_id in self._subbiomes:
            sub = self._subbiomes[biome_id]
            parent_id = sub.get("parent")
            parent = self._biomes.get(parent_id, {}) if parent_id else {}
            # Merge: parent + sub overrides
            merged = {**parent, **sub}
            merged["modifiers"] = {**parent.get("modifiers", {}), **sub.get("modifiers", {})}
            merged["_is_subbiome"] = True
            merged["_parent_id"] = parent_id
            return merged
        if biome_id in self._biomes:
            bio = dict(self._biomes[biome_id])
            bio["_is_subbiome"] = False
            bio["_parent_id"] = None
            return bio
        return None

    def is_subbiome(self, biome_id: str) -> bool:
        return biome_id in self._subbiomes

    def get_parent(self, biome_id: str) -> str | None:
        if biome_id in self._subbiomes:
            return self._subbiomes[biome_id].get("parent")
        return None

    def get_modifier(self, biome_id: str, modifier_key: str) -> float:
        """Retorna o modifier do biome (default 1.0 se não existir)."""
        bio = self.get_biome(biome_id)
        if bio is None:
            return DEFAULT_MODIFIER
        return float(bio.get("modifiers", {}).get(modifier_key, DEFAULT_MODIFIER))

    def get_weather_tendency(self, biome_id: str) -> dict[str, float]:
        """Retorna a distribuição de probabilidade de weathers (default: clear=1.0)."""
        bio = self.get_biome(biome_id)
        if bio is None:
            return {"clear": 1.0}
        return bio.get("modifiers", {}).get("weather_tendency", {"clear": 1.0})

    def get_kind_modifier(self, biome_id: str, node_kind: str) -> float:
        """Retorna o regen modifier per-kind (well/tree/crop)."""
        return self.get_modifier(biome_id, f"{node_kind}_regen")

    def list_biomes(self) -> list[str]:
        return list(self._biomes.keys())

    def list_subbiomes(self) -> list[str]:
        return list(self._subbiomes.keys())

    def list_all(self) -> list[str]:
        """Lista biomas + subbiomas (subbiomas têm prefixo 'parent.Child')."""
        return self.list_biomes() + self.list_subbiomes()

    def get_display_name(self, biome_id: str, lang: str = "en") -> str:
        """Retorna display name (EN ou PT). Default: biome_id."""
        bio = self.get_biome(biome_id)
        if bio is None:
            return biome_id
        return bio.get(f"display_{lang}", bio.get("display_en", biome_id))

    def get_lore_name(self, biome_id: str) -> str | None:
        """Retorna o lore name (Tolkien+King), se existir."""
        bio = self.get_biome(biome_id)
        if bio is None:
            return None
        return bio.get("lore_name")

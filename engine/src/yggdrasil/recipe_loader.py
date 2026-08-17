"""Carregador de receitas indexadas canonicamente por VNUM ``E...``.

Path: <data_root>/world/<world>/<continent>/<region>/<zone>/recipes.json.
O catálogo pode declarar ``legacy_ids`` para ler personagens e pergaminhos
gravados antes da migração, mas novos estados devem persistir o VNUM.
"""
from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any

log = logging.getLogger("yggdrasil.recipe_loader")


class RecipeLoader:
    """Carrega blueprints de receitas por VNUM canônico e aliases legados."""

    def __init__(self, data_root: Path) -> None:
        self.data_root = data_root
        self._cache: dict[str, dict[str, Any]] = {}

    def _cache_recipe(self, recipe: dict[str, Any]) -> None:
        """Indexa VNUM, campo id e aliases legados no cache de leitura."""
        refs = [recipe.get("vnum"), recipe.get("id"), *(recipe.get("legacy_ids") or [])]
        for ref in refs:
            if isinstance(ref, str) and ref:
                self._cache[ref] = recipe

    def get(self, recipe_ref: str) -> dict[str, Any] | None:
        """Retorna uma receita por VNUM canônico ou alias legado de leitura."""
        if recipe_ref in self._cache:
            return self._cache[recipe_ref]
        world_root = self.data_root / "world"
        if not world_root.exists():
            return None
        for path in world_root.rglob("recipes.json"):
            try:
                with open(path, encoding="utf-8") as f:
                    data = json.load(f)
            except (OSError, json.JSONDecodeError) as e:
                log.error("falha ao ler %s: %s", path, e)
                continue
            catalog = data.get("recipes", {})
            recipe = catalog.get(recipe_ref)
            if recipe is not None:
                self._cache_recipe(recipe)
                return recipe
            for candidate in catalog.values():
                refs = [candidate.get("vnum"), candidate.get("id"), *(candidate.get("legacy_ids") or [])]
                if recipe_ref in refs:
                    self._cache_recipe(candidate)
                    return candidate
        return None

    def get_all(self) -> list[dict[str, Any]]:
        """Retorna todos os blueprints, cuja chave de catálogo é o VNUM."""
        out: list[dict[str, Any]] = []
        world_root = self.data_root / "world"
        if not world_root.exists():
            return out
        for path in world_root.rglob("recipes.json"):
            try:
                with open(path, encoding="utf-8") as f:
                    data = json.load(f)
            except (OSError, json.JSONDecodeError) as e:
                log.error("falha ao ler %s: %s", path, e)
                continue
            for recipe in data.get("recipes", {}).values():
                self._cache_recipe(recipe)
                out.append(recipe)
        return out

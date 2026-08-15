"""RecipeLoader — carrega definições de recipe do filesystem (data/).

Recipes não têm vnum com prefixo de entity; usam um `id` string.
Path: <data_root>/world/<world>/<continent>/<region>/<zone>/recipes.json
"""
from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any

log = logging.getLogger("yggdrasil.recipe_loader")


class RecipeLoader:
    """Carrega blueprints de recipe a partir do data/."""

    def __init__(self, data_root: Path) -> None:
        self.data_root = data_root
        self._cache: dict[str, dict[str, Any]] = {}

    def get(self, recipe_id: str) -> dict[str, Any] | None:
        """Retorna o blueprint da receita (dict cru de recipes.json) ou None."""
        if recipe_id in self._cache:
            return self._cache[recipe_id]
        # Varre data_root procurando o id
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
            recipe = data.get("recipes", {}).get(recipe_id)
            if recipe is not None:
                self._cache[recipe_id] = recipe
                return recipe
        return None

    def get_all(self) -> list[dict[str, Any]]:
        """Retorna todas as receitas (dict recipe_id -> dict)."""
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
                out.append(recipe)
        return out

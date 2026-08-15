"""Reactions — tabela declarativa de effects (Jordh slice 2).

Lê `data/jordh/reactions.json` e expõe lookups:
    - get_regen_modifier(node_kind, weather) -> float
    - get_growth_bonus(node_kind, weather) -> int (slice 3)
    - get_wither_chance(node_kind, weather) -> float (slice 3)
    - get_soil_recovery_modifier(season) -> float (slice 4)
    - get_season_regen_modifier(node_kind, season) -> float (slice 5)

Princípio: dados > código. Toda a tabela é JSON editável; código
só faz lookup. Sem if/elif aninhados.
"""
from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any

log = logging.getLogger("yggdrasil.engines.jordh.reactions")

# Default fallback quando kind/weather/season não está na tabela
DEFAULT_REGEN_MODIFIER = 1.0
DEFAULT_GROWTH_BONUS = 0
DEFAULT_WITHER_CHANCE = 0.0
DEFAULT_SOIL_RECOVERY_MODIFIER = 1.0


class Reactions:
    """Wrapper sobre `reactions.json`. Carrega uma vez, expõe lookups.

    Padrão MUD: tabela é declarativa, código só consulta.
    """

    def __init__(self, reactions_path: Path | None = None) -> None:
        self._path = reactions_path
        self._data: dict[str, Any] = {}
        if reactions_path is not None and reactions_path.exists():
            try:
                with open(reactions_path, encoding="utf-8") as f:
                    self._data = json.load(f)
                log.info("reactions: carregado de %s", reactions_path)
            except (OSError, json.JSONDecodeError) as e:
                log.error("reactions: falha ao ler %s: %s", reactions_path, e)
                self._data = {}
        else:
            log.warning(
                "reactions: path não existe (%s), usando tabela vazia",
                reactions_path,
            )

    # --- Weather effects (slice 2) ---

    def get_regen_modifier(self, node_kind: str, weather: str) -> float:
        """Retorna o multiplicador de regen pra (node_kind, weather).

        Ordem de lookup:
            1. weather_effects[weather][node_kind]["regen_modifier"]
            2. weather_effects[weather]["*"]["regen_modifier"]  (wildcard)
            3. DEFAULT_REGEN_MODIFIER (1.0)
        """
        we = self._data.get("weather_effects", {})
        per_weather = we.get(weather, {})
        # 1. specific kind
        if node_kind in per_weather:
            mod = per_weather[node_kind].get("regen_modifier")
            if mod is not None:
                return float(mod)
        # 2. wildcard
        if "*" in per_weather:
            mod = per_weather["*"].get("regen_modifier")
            if mod is not None:
                return float(mod)
        # 3. default
        return DEFAULT_REGEN_MODIFIER

    def get_growth_bonus(self, node_kind: str, weather: str) -> int:
        """Bonus de crescimento (slice 3 — plant lifecycle)."""
        per_weather = self._data.get("weather_effects", {}).get(weather, {})
        if node_kind in per_weather:
            return int(per_weather[node_kind].get("growth_bonus", DEFAULT_GROWTH_BONUS))
        if "*" in per_weather:
            return int(per_weather["*"].get("growth_bonus", DEFAULT_GROWTH_BONUS))
        return DEFAULT_GROWTH_BONUS

    def get_wither_chance(self, node_kind: str, weather: str) -> float:
        """Probabilidade de wither por tick (slice 3)."""
        per_weather = self._data.get("weather_effects", {}).get(weather, {})
        if node_kind in per_weather:
            return float(per_weather[node_kind].get("wither_chance", DEFAULT_WITHER_CHANCE))
        return DEFAULT_WITHER_CHANCE

    # --- Season effects (slice 4, 5) ---

    def get_soil_recovery_modifier(self, season: str) -> float:
        """Multiplicador de recovery de solo por season (slice 4)."""
        se = self._data.get("season_effects", {}).get(season, {})
        return float(se.get("soil_recovery_modifier", DEFAULT_SOIL_RECOVERY_MODIFIER))

    def get_season_regen_modifier(self, node_kind: str, season: str) -> float:
        """Regen modifier sazonal (slice 5). Combina com weather."""
        se = self._data.get("season_effects", {}).get(season, {})
        if node_kind in se:
            return float(se.get(node_kind, {}).get("regen_modifier", DEFAULT_REGEN_MODIFIER))
        return DEFAULT_REGEN_MODIFIER

    def get_season_wither(self, node_kind: str, season: str) -> bool:
        """True se o node deve morrer com a season (slice 5)."""
        se = self._data.get("season_effects", {}).get(season, {})
        if node_kind in se:
            return bool(se.get(node_kind, {}).get("wither", False))
        return False

    def get_season_growth_bonus(self, node_kind: str, season: str) -> int:
        """Bonus de growth por season (slice 5)."""
        se = self._data.get("season_effects", {}).get(season, {})
        if node_kind in se:
            return int(se.get(node_kind, {}).get("growth_bonus", DEFAULT_GROWTH_BONUS))
        return DEFAULT_GROWTH_BONUS

    def get_season_harvest_bonus(self, node_kind: str, season: str) -> int:
        """Bonus de harvest por season (slice 5)."""
        se = self._data.get("season_effects", {}).get(season, {})
        if node_kind in se:
            return int(se.get(node_kind, {}).get("harvest_bonus", 0))
        return 0

    # --- Inspection ---

    @property
    def weathers(self) -> list[str]:
        """Lista de weathers conhecidos."""
        return list(self._data.get("weather_effects", {}).keys())

    @property
    def seasons(self) -> list[str]:
        """Lista de seasons conhecidos."""
        return list(self._data.get("season_effects", {}).keys())

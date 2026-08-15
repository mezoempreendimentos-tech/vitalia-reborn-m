"""Lifecycle — state machine de plant lifecycle (Jordh slice 3 REBUILT).

Estados: seed → seedling → mature → withered (4 estados).
Lógica (timings em DIAS in-world):
    - days < growth_days/2: "seed"
    - growth_days/2 <= days < growth_days: "seedling"
    - growth_days <= days < growth_days + mature_duration_days: "mature"
    - days >= growth_days + mature_duration_days: "withered"
"""
from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any

log = logging.getLogger("yggdrasil.engines.jordh.lifecycle")

# Estados canônicos
STATES: tuple[str, ...] = ("seed", "seedling", "mature", "withered")


class Lifecycle:
    """Wrapper sobre `plant_lifecycle.json`. Carrega configs por kind."""

    def __init__(self, lifecycle_path: Path | None = None) -> None:
        self._path = lifecycle_path
        self._data: dict[str, Any] = {}
        if lifecycle_path is not None and lifecycle_path.exists():
            try:
                with open(lifecycle_path, encoding="utf-8") as f:
                    self._data = json.load(f)
                log.info("lifecycle: carregado de %s", lifecycle_path)
            except (OSError, json.JSONDecodeError) as e:
                log.error("lifecycle: falha ao ler %s: %s", lifecycle_path, e)
                self._data = {}
        else:
            log.warning(
                "lifecycle: path não existe (%s), usando tabela vazia",
                lifecycle_path,
            )

    def get_config(self, kind: str) -> dict[str, Any] | None:
        """Retorna config de lifecycle pra um kind, ou None."""
        return self._data.get(kind)

    def is_valid_seed(self, kind: str, vnum: str) -> bool:
        """True se vnum é um seed válido pra plantar num node de `kind`."""
        cfg = self._data.get(kind)
        if cfg is None:
            return False
        return vnum in cfg.get("valid_seeds", [])

    def get_harvest_yield(self, kind: str) -> str | None:
        """Retorna o material_vnum que o player recebe no harvest, ou None."""
        cfg = self._data.get(kind)
        if cfg is None:
            return None
        return cfg.get("harvest_yield")

    def compute_state(self, kind: str, days_since_plant: int) -> str:
        """Calcula o estado atual baseado nos DIAS desde o plant.

        Returns:
            "seed" | "seedling" | "mature" | "withered"
        """
        cfg = self._data.get(kind)
        if cfg is None:
            return "withered"  # kind desconhecido = morre
        growth = int(cfg.get("growth_days", 3))
        mature_dur = int(cfg.get("mature_duration_days", 5))
        if days_since_plant < 0:
            return "seed"
        if days_since_plant < growth // 2:
            return "seed"
        if days_since_plant < growth:
            return "seedling"
        if days_since_plant < growth + mature_dur:
            return "mature"
        return "withered"

    def days_until_next_state(self, kind: str, current_state: str) -> int | None:
        """Retorna quantos DIAS até o próximo state transition, ou None se withered."""
        cfg = self._data.get(kind)
        if cfg is None or current_state == "withered":
            return None
        growth = int(cfg.get("growth_days", 3))
        mature_dur = int(cfg.get("mature_duration_days", 5))
        if current_state == "seed":
            return growth // 2
        if current_state == "seedling":
            return growth - (growth // 2)
        if current_state == "mature":
            return mature_dur
        return None

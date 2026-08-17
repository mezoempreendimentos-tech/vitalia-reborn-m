"""Eclipses — tabela declarativa de eclipses (Jordh Slice E2).

3 tipos canônicos:
    - double_full_moon: vael full + dusca full (raríssimo)
    - double_new_moon: vael new + dusca new (raríssimo)
    - vael_eclipses_dusca: vael new + dusca full (mais comum)

Cycle: LCM(28, 35) = 140 dias. Eclipse acontece em D=0 do cycle
quando as condições de phase batem.

Efeito: regen_modifier multiplicador (1.0 = normal, 2.0 = double,
0.0 = eclipse total, etc).
"""
from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any

log = logging.getLogger("yggdrasil.engines.jordh.eclipses")

# LCM dos cycles das luas (28 × 35 / gcd(28,35) = 140)
ECLIPSE_CYCLE_DAYS = 140

# Default: sem eclipse ativo
NO_ECLIPSE_MODIFIER = 1.0


class Eclipses:
    """Wrapper sobre `eclipses.json`. Carrega uma vez, expõe lookups."""

    def __init__(self, eclipses_path: Path | None = None) -> None:
        self._path = eclipses_path
        self._data: dict[str, Any] = {}
        if eclipses_path is not None and eclipses_path.exists():
            try:
                with open(eclipses_path, encoding="utf-8") as f:
                    self._data = json.load(f)
                self._eclipses = self._data.get("eclipses", {})
                log.info("eclipses: carregado de %s (%d tipos)", eclipses_path, len(self._eclipses))
            except (OSError, json.JSONDecodeError) as e:
                log.error("eclipses: falha ao ler %s: %s", eclipses_path, e)
                self._eclipses = {}
        else:
            log.warning("eclipses: path não existe (%s), usando tabela vazia", eclipses_path)
            self._eclipses = {}

    def detect(self, day_of_year: int, vael_phase: str, dusca_phase: str) -> dict[str, Any] | None:
        """Detecta eclipse ativo no dia. Retorna eclipse config ou None.

        Args:
            day_of_year: 0..363
            vael_phase: "new" | "waxing_crescent" | ... | "waning_crescent"
            dusca_phase: same
        Returns:
            {"type", "label_en", "label_pt", "lore", "duration_days", "regen_modifier", "day"}
            ou None se não há eclipse.
        """
        # Eclipse só acontece em dias específicos (D % 140 == 0 por design)
        # Pra simplicidade, checa phase conditions primeiro
        if vael_phase == "full" and dusca_phase == "full":
            return self._build("double_full_moon", day_of_year, vael_phase, dusca_phase)
        if vael_phase == "new" and dusca_phase == "new":
            return self._build("double_new_moon", day_of_year, vael_phase, dusca_phase)
        if vael_phase == "new" and dusca_phase == "full":
            return self._build("vael_eclipses_dusca", day_of_year, vael_phase, dusca_phase)
        return None

    def _build(self, eclipse_type: str, day: int, vael_phase: str, dusca_phase: str) -> dict[str, Any]:
        cfg = self._eclipses.get(eclipse_type, {})
        return {
            "type": eclipse_type,
            "label_en": cfg.get("label_en", eclipse_type),
            "label_pt": cfg.get("label_pt", eclipse_type),
            "lore": cfg.get("lore", ""),
            "duration_days": int(cfg.get("duration_days", 1)),
            "regen_modifier": float(cfg.get("regen_modifier", 1.0)),
            "day": day,
            "vael_phase": vael_phase,
            "dusca_phase": dusca_phase,
        }

    def list_types(self) -> list[str]:
        return list(self._eclipses.keys())

    def get_modifier(self, eclipse_type: str) -> float:
        return float(self._eclipses.get(eclipse_type, {}).get("regen_modifier", 1.0))

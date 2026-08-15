"""Moon — tracking das 2 luas (Vael 28d, Dusca 35d).

8 fases canônicas (new, waxing_crescent, first_quarter, waxing_gibbous,
full, waning_gibbous, last_quarter, waning_crescent).

Invariante estrutural: quando Vael está em fase nova, Dusca está em
fase cheia (e vice-versa). Isso é garantido pelos offsets:
    - Vael offset = 0
    - Dusca offset = 14 (meio cycle de 28)
"""
from __future__ import annotations

from typing import Any

from .state import MOONS, MOON_PHASES


def get_moon_state(moon_name: str, day_of_year: int) -> dict[str, Any]:
    """Retorna o estado completo de uma lua num dia do ano.

    Args:
        moon_name: "vael" ou "dusca"
        day_of_year: 0..363
    Returns:
        {"name", "cycle_day", "cycle_days", "phase", "progress", "label"}
    """
    if moon_name not in MOONS:
        raise ValueError(f"lua desconhecida: {moon_name}")
    moon = MOONS[moon_name]
    cycle_day = (day_of_year + moon["offset_days"]) % moon["cycle_days"]
    progress = cycle_day / moon["cycle_days"]
    phase = _phase_for_day(cycle_day, moon["cycle_days"])
    return {
        "name": moon_name,
        "label": moon["label"],
        "cycle_day": cycle_day,
        "cycle_days": moon["cycle_days"],
        "phase": phase,
        "progress": progress,
    }


def get_moons_state(day_of_year: int) -> dict[str, dict[str, Any]]:
    """Retorna estado de ambas as luas (vael + dusca)."""
    return {
        "vael": get_moon_state("vael", day_of_year),
        "dusca": get_moon_state("dusca", day_of_year),
    }


def are_moons_opposite(vael_phase: str, dusca_phase: str) -> bool:
    """True se uma está em new e outra em full (invariante estrutural)."""
    return (
        (vael_phase == "new" and dusca_phase == "full")
        or (vael_phase == "full" and dusca_phase == "new")
    )


def _phase_for_day(day: int, cycle_days: int) -> str:
    """Mapeia dia (0-indexed) do cycle pra 1 das 8 fases canônicas."""
    progress = day / cycle_days
    idx = int(progress * 8) % 8
    return MOON_PHASES[idx]


def phase_short(phase: str) -> str:
    """Retorna forma curta pra display (ex: "new" → "🌑", "full" → "🌕")."""
    mapping = {
        "new": "new",
        "waxing_crescent": "wax+",
        "first_quarter": "1Q+",
        "waxing_gibbous": "gib+",
        "full": "full",
        "waning_gibbous": "gib-",
        "last_quarter": "1Q-",
        "waning_crescent": "wax-",
    }
    return mapping.get(phase, phase)

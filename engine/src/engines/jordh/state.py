"""WorldState — estado do mundo de Jordh (v0.2 REBUILT).

Modelo (binding input, confirmado pelo arquiteto):
    - 1 tick = 3 segundos real-time (default TickGenerator)
    - 20 ticks = 1 hora in-world
    - 24 horas = 1 dia in-world (480 ticks)
    - 28 dias = 1 mês in-world (13.440 ticks)
    - 13 meses = 1 ano in-world (364 dias, 174.720 ticks)
    - 7 seasons × 52 dias cada (alinha com ano: 7 × 52 = 364)
    - 2 luas:
        - Vael (moon_a, 28d cycle, offset 0)
        - Dusca (moon_b, 35d cycle, offset 18 — quando Vael=new, Dusca=full)

State é determinístico: tudo deriva de `tick_number` (exceto days_elapsed cumulativo).
Sem save/load, sem persistência — WorldState é regenerado de tags + JSON.

**Invariante "luas opostas"** (aproximado, não-exato com cycles 28+35):
    No D=0 (ano novo), Vael=day 0 (new) e Dusca=day 18 (full, 18/35=0.514→idx 4).
    Em outros dias, o offset entre elas varia (cycles diferentes, drift natural).
    O invariante "lua_a new ⇄ lua_b full" é verificado no D=0 (e em alguns outros
    pontos de sincronização por LCM dos cycles).
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

# Constantes do mundo (single source of truth)
TICKS_PER_HOUR: int = 20
HOURS_PER_DAY: int = 24
DAYS_PER_MONTH: int = 28
MONTHS_PER_YEAR: int = 13
DAYS_PER_YEAR: int = DAYS_PER_MONTH * MONTHS_PER_YEAR  # 364
SEASONS_PER_YEAR: int = 7
DAYS_PER_SEASON: int = DAYS_PER_YEAR // SEASONS_PER_YEAR  # 52
TICKS_PER_DAY: int = TICKS_PER_HOUR * HOURS_PER_DAY  # 480
TICKS_PER_MONTH: int = TICKS_PER_DAY * DAYS_PER_MONTH  # 13.440
TICKS_PER_YEAR: int = TICKS_PER_DAY * DAYS_PER_YEAR  # 174.720

# 7 seasons canônicas (geradas pelo Aetherion LORE-Agent, multi-root, sem AS)
SEASONS: tuple[str, ...] = (
    "verge",    # borda/limite — início do ano
    "loam",     # terra/argila — plantio
    "cairn",    # pedra/monumento — solstício
    "hale",     # saudável/inteiro — pleno
    "shorn",    # cortado/colhido — declínio
    "brume",    # névoa — transição
    "hollow",   # oco/vazio — fim do ano
)

# 13 meses — nomes placeholder; podem ser ajustados depois (TBD com user)
MONTHS: tuple[str, ...] = tuple(f"month_{i+1}" for i in range(MONTHS_PER_YEAR))

# 2 luas
MOONS: dict[str, dict[str, Any]] = {
    "vael": {
        "cycle_days": 28,
        "offset_days": 0,
        "label": "moon_a",
    },
    "dusca": {
        "cycle_days": 35,
        "offset_days": 18,  # offset 18 → no D=0, Dusca=full (oposto a Vael=new)
        "label": "moon_b",
    },
}

# 8 fases canônicas das luas
MOON_PHASES: tuple[str, ...] = (
    "new",                 # 0-12.5% do cycle
    "waxing_crescent",     # 12.5-25%
    "first_quarter",       # 25-37.5%
    "waxing_gibbous",      # 37.5-50%
    "full",                # 50-62.5%
    "waning_gibbous",      # 62.5-75%
    "last_quarter",        # 75-87.5%
    "waning_crescent",     # 87.5-100%
)


@dataclass
class WorldState:
    """Estado do mundo (derivado de tick_number + cumulativos).

    Atributos derivados (calculados on-the-fly via describe()):
        - tick: tick global do Yggdrasil
        - hour_of_day: 0..23
        - day_of_month: 0..27
        - month: 0..12
        - day_of_year: 0..363
        - season: str (verge/loam/...)
        - season_index: 0..6
        - day_of_season: 0..51
        - moon_a_day: 0..27
        - moon_b_day: 0..34
        - moon_a_phase: str
        - moon_b_phase: str

    Atributos cumulativos (NÃO derivados):
        - days_elapsed: total de dias (cumulativo desde boot)
        - season_change_log: lista de transições pra debug
    """

    tick: int = 0
    days_elapsed: int = 0
    season_change_log: list[dict[str, Any]] = field(default_factory=list)

    def describe(self, tick_number: int | None = None) -> dict[str, Any]:
        """Snapshot COMPLETO do state (derivado de tick_number).

        Args:
            tick_number: tick atual (usa self.tick se None).
        Returns:
            dict com hour_of_day, day_of_month, month, day_of_year, season,
            day_of_season, moon_a_day, moon_b_day, moon_a_phase, moon_b_phase.
        """
        t = tick_number if tick_number is not None else self.tick
        return derive_state(t, self.days_elapsed, self.season_change_log)

    def advance_day(self, current_tick: int) -> bool:
        """Incrementa days_elapsed (chamado quando day muda)."""
        self.days_elapsed += 1
        return True

    def record_season_change(self, from_season: str, to_season: str, at_tick: int) -> None:
        """Registra uma transição de season no log."""
        self.season_change_log.append({
            "from": from_season,
            "to": to_season,
            "at_tick": at_tick,
        })


def derive_state(tick_number: int, days_elapsed: int = 0, season_log: list | None = None) -> dict[str, Any]:
    """Deriva o state COMPLETO de um tick_number.

    Função pura — não instancia WorldState, só calcula.
    """
    # Hora do dia (0..23)
    hour_of_day = (tick_number // TICKS_PER_HOUR) % HOURS_PER_DAY
    # Dia do ano (0..363) — quantos dias inteiros se passaram
    days_since_start = tick_number // TICKS_PER_DAY
    day_of_year = days_since_start % DAYS_PER_YEAR
    # Dia do mês e mês
    month = day_of_year // DAYS_PER_MONTH
    day_of_month = day_of_year % DAYS_PER_MONTH
    # Season (0..6) e day_of_season
    season_index = day_of_year // DAYS_PER_SEASON
    season = SEASONS[season_index]
    day_of_season = day_of_year % DAYS_PER_SEASON
    # Luas
    moon_a_day = (day_of_year + MOONS["vael"]["offset_days"]) % MOONS["vael"]["cycle_days"]
    moon_b_day = (day_of_year + MOONS["dusca"]["offset_days"]) % MOONS["dusca"]["cycle_days"]
    moon_a_phase = _phase_for(moon_a_day, MOONS["vael"]["cycle_days"])
    moon_b_phase = _phase_for(moon_b_day, MOONS["dusca"]["cycle_days"])
    return {
        "tick": tick_number,
        "hour_of_day": hour_of_day,
        "day_of_month": day_of_month,
        "month": month,
        "day_of_year": day_of_year,
        "season": season,
        "season_index": season_index,
        "day_of_season": day_of_season,
        "days_elapsed": days_elapsed,
        "moon_a_day": moon_a_day,
        "moon_b_day": moon_b_day,
        "moon_a_phase": moon_a_phase,
        "moon_b_phase": moon_b_phase,
        "moon_a_name": "vael",
        "moon_b_name": "dusca",
    }


def _phase_for(day: int, cycle_days: int) -> str:
    """Mapeia dia (0-indexed) do cycle pra 1 das 8 fases canônicas."""
    progress = day / cycle_days
    idx = int(progress * 8) % 8
    return MOON_PHASES[idx]


def hour_to_tick(hour: int) -> int:
    """Converte hora in-world (0..23) pra tick do dia."""
    return hour * TICKS_PER_HOUR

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

# Sete estações canônicas. Os identificadores são estáveis para dados e
# efeitos; nome, clima e apresentação pertencem ao metadado logo abaixo.
SEASONS: tuple[str, ...] = (
    "ashfall",     # calor extremo, cinza e tempestades
    "highsun",     # verão pleno
    "leafwane",    # outono e colheita
    "pale_frost",  # inverno regular
    "longnight",   # super-inverno
    "thawtide",    # primavera de degelo
    "greenfire",   # explosão das plantas
)

# Treze meses de Aetherion — nomes próprios de inspiração alto-fantástica,
# sem depender de calendário externo. Os limites de estações atravessam meses:
# 52 dias não são um múltiplo de 28, mantendo o ano menos mecânico.
MONTHS: tuple[str, ...] = (
    "Elarin", "Thaelor", "Nharovel", "Calanor", "Serevan", "Mellareth",
    "Dunharel", "Hithor", "Foren", "Morvael", "Laeriel", "Esgaril", "Galaven",
)

SEASON_METADATA: dict[str, dict[str, str]] = {
    "ashfall": {"name": "A Queda das Cinzas", "climate": "calor severo e tempestades de cobre", "lore": "O céu racha com trovões secos e a poeira das serras procura cada telhado."},
    "highsun": {"name": "Sol Alto", "climate": "verão claro e rios baixos", "lore": "Estradas ficam cheias, pomares amadurecem e a cidade mede cada jarra de água."},
    "leafwane": {"name": "Folha Cadente", "climate": "outono de ventos dourados", "lore": "As colheitas retornam, juramentos vencem e os mercados cobram suas antigas dívidas."},
    "pale_frost": {"name": "Geada Pálida", "climate": "inverno de névoa e gelo", "lore": "O primeiro frio prova as muralhas, os celeiros e os pactos entre vizinhos."},
    "longnight": {"name": "Longa Noite", "climate": "super-inverno de nevasca e escassez", "lore": "A luz se torna moeda e até Vael parece uma brasa presa no gelo."},
    "thawtide": {"name": "Maré do Degelo", "climate": "primavera de chuva e enxurrada", "lore": "Córregos retornam, pontes são refeitas e toda semente exige sua chance."},
    "greenfire": {"name": "Fogo Verde", "climate": "explosão de plantas, flores e insetos", "lore": "A terra cresce depressa demais para ser domada e prepara o retorno das cinzas."},
}

MONTH_METADATA: dict[str, dict[str, str]] = {
    "Elarin": {"epithet": "da Primeira Brasa"}, "Thaelor": {"epithet": "dos Céus de Cobre"},
    "Nharovel": {"epithet": "dos Trovões Longos"}, "Calanor": {"epithet": "do Sol Imóvel"},
    "Serevan": {"epithet": "dos Rios Baixos"}, "Mellareth": {"epithet": "da Folha Dourada"},
    "Dunharel": {"epithet": "das Colheitas Baixas"}, "Hithor": {"epithet": "da Primeira Geada"},
    "Foren": {"epithet": "da Neve Pesada"}, "Morvael": {"epithet": "da Noite Comprida"},
    "Laeriel": {"epithet": "das Águas que Voltam"}, "Esgaril": {"epithet": "dos Brotos"},
    "Galaven": {"epithet": "da Terra Desperta"},
}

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

MOON_METADATA: dict[str, dict[str, str]] = {
    "vael": {"name": "Vael", "epithet": "a Lua de Prata", "lore": "Marca caminhos, juramentos e o retorno das marés."},
    "dusca": {"name": "Dusca", "epithet": "a Lua Velada", "lore": "Pesa sobre túneis, sonhos e tudo o que a cidade prefere esquecer."},
}

MOON_PHASE_LABELS: dict[str, str] = {
    "new": "nova", "waxing_crescent": "crescente fina", "first_quarter": "quarto crescente",
    "waxing_gibbous": "gibosa crescente", "full": "cheia", "waning_gibbous": "gibosa minguante",
    "last_quarter": "quarto minguante", "waning_crescent": "minguante fina",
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

# O calendário é a fonte única dos modificadores cruzados. Os consumidores
# leem `influences` do snapshot publicado por Jörð, sem recalcular estações ou
# fases por conta própria. Os valores são multiplicadores moderados para que o
# mundo mude de ritmo sem invalidar atributos, receitas ou economia existentes.
SEASON_INFLUENCES: dict[str, dict[str, Any]] = {
    "ashfall": {"harvest_multiplier": 0.70, "food_consumption_multiplier": 1.15, "corruption_multiplier": 1.20, "magic_multiplier": 1.00, "weather_bias": "storm"},
    "highsun": {"harvest_multiplier": 0.90, "food_consumption_multiplier": 1.08, "corruption_multiplier": 1.00, "magic_multiplier": 1.00, "weather_bias": "heat_haze"},
    "leafwane": {"harvest_multiplier": 1.25, "food_consumption_multiplier": 1.00, "corruption_multiplier": 0.95, "magic_multiplier": 1.00, "weather_bias": "wind"},
    "pale_frost": {"harvest_multiplier": 0.82, "food_consumption_multiplier": 1.10, "corruption_multiplier": 0.90, "magic_multiplier": 1.00, "weather_bias": "fog"},
    "longnight": {"harvest_multiplier": 0.48, "food_consumption_multiplier": 1.30, "corruption_multiplier": 0.85, "magic_multiplier": 1.05, "weather_bias": "blizzard"},
    "thawtide": {"harvest_multiplier": 1.12, "food_consumption_multiplier": 1.03, "corruption_multiplier": 1.00, "magic_multiplier": 1.00, "weather_bias": "rain"},
    "greenfire": {"harvest_multiplier": 1.35, "food_consumption_multiplier": 0.95, "corruption_multiplier": 1.08, "magic_multiplier": 1.00, "weather_bias": "bloom"},
}


def cosmic_influences(season: str, moon_a_phase: str, moon_b_phase: str) -> dict[str, Any]:
    """Combina estação e duas luas num contrato serializável para os motores."""
    base = dict(SEASON_INFLUENCES[season])
    lunar_notes: list[str] = []
    if moon_a_phase == "full":
        base["magic_multiplier"] = round(float(base["magic_multiplier"]) * 1.20, 3)
        lunar_notes.append("Vael cheia fortalece feitiços.")
    if moon_a_phase == "new":
        lunar_notes.append("Vael nova favorece os limiares entre vida e morte.")
    if moon_b_phase == "new":
        base["harvest_multiplier"] = round(float(base["harvest_multiplier"]) * 1.15, 3)
        lunar_notes.append("Dusca nova favorece coleta e rebrote.")
    if moon_b_phase == "full":
        base["corruption_multiplier"] = round(float(base["corruption_multiplier"]) * 1.15, 3)
        lunar_notes.append("Dusca cheia aviva corrupções e sonhos escuros.")
        base["weather_bias"] = "fog"
    base["lunar_notes"] = lunar_notes
    return base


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
    year = days_since_start // DAYS_PER_YEAR + 1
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
    influences = cosmic_influences(season, moon_a_phase, moon_b_phase)
    return {
        "tick": tick_number,
        "hour_of_day": hour_of_day,
        "day_of_month": day_of_month,
        "day_in_month": day_of_month + 1,
        "month": month,
        "month_number": month + 1,
        "month_name": MONTHS[month],
        "month_epithet": MONTH_METADATA[MONTHS[month]]["epithet"],
        "year": year,
        "day_of_year": day_of_year,
        "season": season,
        "season_name": SEASON_METADATA[season]["name"],
        "season_climate": SEASON_METADATA[season]["climate"],
        "season_lore": SEASON_METADATA[season]["lore"],
        "season_index": season_index,
        "day_of_season": day_of_season,
        "days_elapsed": days_elapsed,
        "moon_a_day": moon_a_day,
        "moon_b_day": moon_b_day,
        "moon_a_phase": moon_a_phase,
        "moon_b_phase": moon_b_phase,
        "moon_a_name": "vael",
        "moon_b_name": "dusca",
        "moon_a_display_name": MOON_METADATA["vael"]["name"],
        "moon_b_display_name": MOON_METADATA["dusca"]["name"],
        "moon_a_phase_name": MOON_PHASE_LABELS[moon_a_phase],
        "moon_b_phase_name": MOON_PHASE_LABELS[moon_b_phase],
        "influences": influences,
    }


def _phase_for(day: int, cycle_days: int) -> str:
    """Mapeia dia (0-indexed) do cycle pra 1 das 8 fases canônicas."""
    progress = day / cycle_days
    idx = int(progress * 8) % 8
    return MOON_PHASES[idx]


def hour_to_tick(hour: int) -> int:
    """Converte hora in-world (0..23) pra tick do dia."""
    return hour * TICKS_PER_HOUR

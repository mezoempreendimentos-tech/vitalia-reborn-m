"""JordhEngine — motor de ecossistema & world state (v0.2 REBUILT).

Jörð (Norse: a Terra personificada, mãe de Thor) é o motor de world state
do Aethernus. Cobre:
    - **Cycle de tempo**: 1 tick = 3s real-time, 20 ticks = 1 hora in-world,
      24h = 1 dia, 28d = 1 mês, 13m = 1 ano (364d), 7 seasons × 52d.
    - **2 luas**: Vael (28d cycle) + Dusca (35d cycle), 8 fases canônicas.
      Invariante: lua_a new ⇄ lua_b full.
    - **Weather reaction**: Tlaloc escreve weather, Jordh REAGE multiplicando
      regen dos nodes.
    - **Plant lifecycle**: seed → seedling → mature → wither (timings em DIAS).
    - **Soil depletion**: overgather degrada regen, recovery por season.
    - **Seasonal effects**: cada season buffa/debuffa nodes específicos.

Acoplamento (v0.2):
    - Tlaloc (engine-side) → escreve `Environment.weather`
    - Jörð (engine-side) → lê weather via tag_store, computa modifiers
        via reactions.json, chama `interactions.apply_weather_modifier`
    - Interactions (engine-side) → aplica multiplier per-node no regen
    - Player (handler-side) → vê efeitos via `time` e sente nos gathers

**Fronteira explícita** (Jordh NÃO cuida de):
    - Clima em si (Tláloc escreve; Jörld apenas REAGE)
    - Combate (Ares)
    - Craft (Angra)
    - Magia (Hécate)
    - Comunicação (Hermes)

Emite: `jordh_hour_changed`, `jordh_day_advanced`, `jordh_season_change`,
       `jordh_weather_applied`, `jordh_crop_state_change`, `jordh_soil_recovered`,
       `jordh_moon_phase_change`.
Escuta: `TICK` (via engine_host).
"""
from __future__ import annotations

import logging
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from yggdrasil import component
from yggdrasil.bus import EventBus
from yggdrasil.component import Component
from yggdrasil.tag_store import TagStore

from .biomes import Biomes, DEFAULT_BIOME
from .eclipses import Eclipses, ECLIPSE_CYCLE_DAYS, NO_ECLIPSE_MODIFIER
from .lifecycle import Lifecycle, STATES as LIFECYCLE_STATES
from .moon import get_moons_state, are_moons_opposite
from .reactions import DEFAULT_REGEN_MODIFIER, Reactions
from .state import (
    DAYS_PER_MONTH, DAYS_PER_SEASON, DAYS_PER_YEAR, HOURS_PER_DAY,
    MOONS, MOON_METADATA, SEASONS, TICKS_PER_DAY, TICKS_PER_HOUR, MONTHS_PER_YEAR,
    WorldState, derive_state,
)

log = logging.getLogger("yggdrasil.engines.jordh")

__all__ = [
    "Jordh", "WorldState", "SEASONS", "MOONS",
    "TICKS_PER_HOUR", "TICKS_PER_DAY", "DAYS_PER_YEAR", "DAYS_PER_SEASON",
    "HOURS_PER_DAY", "DAYS_PER_MONTH", "MONTHS_PER_YEAR",
    "derive_state", "get_moons_state", "are_moons_opposite",
    "ECLIPSE_CYCLE_DAYS",
]


class Jordh:
    """Motor de ecossistema & world state (v0.2 rebuilt).

    Implementa o protocolo `Engine` do Yggdrasil (on_start, on_tick,
    on_event, on_stop, name).
    """

    name = "jordh"

    def __init__(
        self,
        config: dict[str, Any],
        bus: EventBus,
        tag_store: TagStore,
        data_root: "Path | None" = None,
        reactions_path: "Path | None" = None,
        lifecycle_path: "Path | None" = None,
        biomes_path: "Path | None" = None,
        eclipses_path: "Path | None" = None,
        interactions_engine: Any = None,
    ) -> None:
        # Config (com defaults sensatos)
        self.ticks_per_hour: int = int(config.get("ticks_per_hour", TICKS_PER_HOUR))
        self.hours_per_day: int = int(config.get("hours_per_day", HOURS_PER_DAY))
        self.days_per_month: int = int(config.get("days_per_month", DAYS_PER_MONTH))
        self.months_per_year: int = int(config.get("months_per_year", MONTHS_PER_YEAR))
        self.days_per_season: int = int(config.get("days_per_season", DAYS_PER_SEASON))
        self.room_vnum: str = str(config.get("room_vnum", "R010101010001"))
        # Validate
        if self.ticks_per_hour < 1:
            raise ValueError("ticks_per_hour deve ser >= 1")
        if self.hours_per_day < 1:
            raise ValueError("hours_per_day deve ser >= 1")
        if self.days_per_month < 1:
            raise ValueError("days_per_month deve ser >= 1")
        # Resolve data_root
        if data_root is None:
            data_root = Path("data")
        data_root = Path(data_root)
        jordh_data_dir = data_root / "jordh"
        # State (cumulativo + log)
        self._state = WorldState()
        self._bus = bus
        self._tag_store = tag_store
        # Reactions
        rx_path = Path(reactions_path) if reactions_path else jordh_data_dir / "reactions.json"
        self._reactions: Reactions = Reactions(rx_path)
        # Lifecycle
        lc_path = Path(lifecycle_path) if lifecycle_path else jordh_data_dir / "plant_lifecycle.json"
        self._lifecycle: Lifecycle = Lifecycle(lc_path)
        # Biomes (Slice E1)
        bm_path = Path(biomes_path) if biomes_path else jordh_data_dir / "biomes.json"
        self._biomes: Biomes = Biomes(bm_path)
        # Eclipses (Slice E2)
        ec_path = Path(eclipses_path) if eclipses_path else jordh_data_dir / "eclipses.json"
        self._eclipses: Eclipses = Eclipses(ec_path)
        # Interactions engine (opcional, slice 2 injeta via set_interactions)
        self._interactions: Any = interactions_engine
        # Tracking de state anterior (pra detectar mudanças e emitir events)
        self._last_hour: int | None = None
        self._last_day: int | None = None
        self._last_season_index: int | None = None
        self._last_moon_a_phase: str | None = None
        self._last_moon_b_phase: str | None = None
        self._last_weather: str | None = None
        # Tick anterior
        self._prev_tick: int = 0
        log.info(
            "jordh: config ticks_per_hour=%d hours_per_day=%d days_per_month=%d months_per_year=%d days_per_season=%d",
            self.ticks_per_hour, self.hours_per_day,
            self.days_per_month, self.months_per_year, self.days_per_season,
        )

    # --- Wiring ---

    def set_interactions(self, interactions_engine: Any) -> None:
        """Injeta referência ao Interactions engine (chamado pelo server.py pós-load)."""
        self._interactions = interactions_engine
        log.info("jordh: interactions engine wired")

    def get_state(self) -> WorldState:
        """Read-only access ao state cumulativo (pra outros engines e player handlers)."""
        return self._state

    def get_reactions(self) -> Reactions:
        """Read-only access à tabela de reactions."""
        return self._reactions

    def get_lifecycle(self) -> Lifecycle:
        """Read-only access à tabela de lifecycle."""
        return self._lifecycle

    def get_biomes(self) -> Biomes:
        """Read-only access à tabela de biomes."""
        return self._biomes

    def get_eclipses(self) -> Eclipses:
        """Read-only access à tabela de eclipses."""
        return self._eclipses

    def get_moon_state(self, tick_number: int | None = None) -> dict[str, Any]:
        """Snapshot da fase das 2 luas (Vael + Dusca) num tick.

        Usado por engines consumidores (Hécate, Angra, Izanami) que aplicam
        modifiers baseados em fase da lua (Slice E3).

        Returns:
            {
                "day_of_year": int,
                "vael": {"phase": str, "day": int, "cycle_days": int,
                          "progress": float, "is_full": bool, "is_new": bool},
                "dusca": {same shape},
            }
        """
        d = self.describe(tick_number)
        moons = get_moons_state(d["day_of_year"])
        out: dict[str, Any] = {"day_of_year": d["day_of_year"]}
        for name, m in moons.items():
            out[name] = {
                "phase": m["phase"],
                "day": int(m.get("cycle_day", 0)),
                "cycle_days": int(m["cycle_days"]),
                "progress": float(m.get("progress", 0.0)),
                "is_full": m["phase"] == "full",
                "is_new": m["phase"] == "new",
            }
        return out

    def describe(self, tick_number: int | None = None) -> dict[str, Any]:
        """Snapshot completo do state (hour/day/month/season/moon phases) derivado de tick."""
        return derive_state(
            tick_number if tick_number is not None else self._state.tick,
            self._state.days_elapsed,
            self._state.season_change_log,
        )

    # --- Engine protocol ---

    async def on_start(self) -> None:
        """Inicializa o engine."""
        self._publish_calendar(self.describe())
        # Slice 2: aplica weather inicial
        await self._apply_current_weather()
        log.info(
            "Jordh iniciado (reactions=%d weathers, lifecycle=%d kinds)",
            len(self._reactions.weathers), len(self._reactions.seasons),
        )

    async def on_stop(self) -> None:
        log.info("Jordh parando (days_elapsed=%d)", self._state.days_elapsed)

    async def on_tick(self, tick_number: int) -> None:
        """Avança 1 tick (1/20 de hora in-world).

        Cada tick:
            1. Calcula state atual de tick_number
            2. Detecta mudanças (hour, day, season, moon phase, weather)
            3. Emite events correspondentes
            4. Aplica weather reaction (sempre)
            5. Tick plants + soil recovery (só quando day muda)
        """
        self._state.tick = tick_number
        # Calcula state completo
        d = self.describe(tick_number)
        self._publish_calendar(d)
        current_hour = d["hour_of_day"]
        current_day_of_year = d["day_of_year"]
        current_season = d["season"]
        current_season_index = d["season_index"]
        current_moon_a = d["moon_a_phase"]
        current_moon_b = d["moon_b_phase"]
        # Slice 2: weather reaction (cada tick)
        await self._apply_current_weather()
        # Hour changed
        if self._last_hour is not None and current_hour != self._last_hour:
            await self._emit_hour_changed(tick_number, d)
        self._last_hour = current_hour
        # Day changed
        if self._last_day is not None and current_day_of_year != self._last_day:
            self._state.advance_day(tick_number)
            await self._emit_day_advanced(tick_number, d)
            # Slice 3: plant lifecycle (a cada dia)
            transitions = self.tick_crops(d)
            for tr in transitions:
                await self._bus.emit({
                    "type": "jordh_crop_state_change",
                    "source": self.name,
                    "target": tr["node"],
                    "tick": tick_number,
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                    "priority": "low",
                    "payload": tr,
                })
            # Slice 4: soil recovery (a cada dia)
            recoveries = self.tick_soil(d)
            for rc in recoveries:
                await self._bus.emit({
                    "type": "jordh_soil_recovered",
                    "source": self.name,
                    "target": rc["node"],
                    "tick": tick_number,
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                    "priority": "low",
                    "payload": rc,
                })
        self._last_day = current_day_of_year
        # Slice E2: eclipse detection (a cada day change)
        new_eclipse = self._eclipses.detect(
            current_day_of_year,
            current_moon_a,
            current_moon_b,
        )
        new_eclipse_type = new_eclipse.get("type") if new_eclipse else None
        if new_eclipse_type != getattr(self, "_last_eclipse_type", None):
            # Mudou — emite events + aplica modifier
            if new_eclipse is not None:
                self.apply_eclipse_modifier(new_eclipse)
                await self._bus.emit({
                    "type": "jordh_eclipse_started",
                    "source": self.name,
                    "target": None,
                    "tick": tick_number,
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                    "priority": "high",
                    "payload": new_eclipse,
                })
                log.info("jordh: eclipse STARTED: %s (day=%d, modifier=%.2f)",
                         new_eclipse.get("type"), current_day_of_year,
                         new_eclipse.get("regen_modifier", 1.0))
            else:
                self.clear_eclipse_modifier()
                await self._bus.emit({
                    "type": "jordh_eclipse_ended",
                    "source": self.name,
                    "target": None,
                    "tick": tick_number,
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                    "priority": "high",
                    "payload": {
                        "previous_type": getattr(self, "_last_eclipse_type", None),
                        "day": current_day_of_year,
                    },
                })
                log.info("jordh: eclipse ENDED (previous=%s, day=%d)",
                         getattr(self, "_last_eclipse_type", None), current_day_of_year)
        self._last_eclipse_type = new_eclipse_type
        # Season changed
        if self._last_season_index is not None and current_season_index != self._last_season_index:
            old_season = SEASONS[self._last_season_index]
            self._state.record_season_change(old_season, current_season, tick_number)
            # Slice 5: aplica season effects imediatamente após rotação
            season_effects = self.apply_season_effects()
            await self._bus.emit({
                "type": "jordh_season_change",
                "source": self.name,
                "target": None,
                "tick": tick_number,
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "priority": "normal",
                "payload": {
                    "from_season": old_season,
                    "to_season": current_season,
                    "season_index": current_season_index,
                    "day_of_year": current_day_of_year,
                    "day_of_season": d["day_of_season"],
                    "days_elapsed": self._state.days_elapsed,
                    "season_effects": season_effects.get("table", {}),
                },
            })
        self._last_season_index = current_season_index
        # Moon phase changed
        if self._last_moon_a_phase is not None and current_moon_a != self._last_moon_a_phase:
            await self._bus.emit({
                "type": "jordh_moon_phase_change",
                "source": self.name,
                "target": "vael",
                "tick": tick_number,
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "priority": "low",
                "payload": {
                    "moon": "vael",
                    "phase": current_moon_a,
                    "cycle_day": d["moon_a_day"],
                },
            })
        if self._last_moon_b_phase is not None and current_moon_b != self._last_moon_b_phase:
            await self._bus.emit({
                "type": "jordh_moon_phase_change",
                "source": self.name,
                "target": "dusca",
                "tick": tick_number,
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "priority": "low",
                "payload": {
                    "moon": "dusca",
                    "phase": current_moon_b,
                    "cycle_day": d["moon_b_day"],
                },
            })
        self._last_moon_a_phase = current_moon_a
        self._last_moon_b_phase = current_moon_b
        # Init last_* no primeiro tick
        if self._prev_tick == 0:
            self._last_hour = current_hour
            self._last_day = current_day_of_year
            self._last_season_index = current_season_index
            self._last_moon_a_phase = current_moon_a
            self._last_moon_b_phase = current_moon_b
        self._prev_tick = tick_number

    def _publish_calendar(self, d: dict[str, Any]) -> None:
        """Publica um snapshot serializável para comandos, interface e clima."""
        calendar = {
            "year": int(d["year"]), "dayOfYear": int(d["day_of_year"]) + 1,
            "day": int(d["day_in_month"]), "month": d["month_name"],
            "monthNumber": int(d["month_number"]), "monthEpithet": d["month_epithet"],
            "season": d["season"], "seasonName": d["season_name"],
            "seasonClimate": d["season_climate"], "seasonLore": d["season_lore"],
            "dayOfSeason": int(d["day_of_season"]) + 1,
            "hour": int(d["hour_of_day"]),
            "influences": d.get("influences", {}),
            "moons": {
                "vael": {"name": MOON_METADATA["vael"]["name"], "phase": d["moon_a_phase"], "phaseName": d["moon_a_phase_name"], "day": int(d["moon_a_day"]) + 1},
                "dusca": {"name": MOON_METADATA["dusca"]["name"], "phase": d["moon_b_phase"], "phaseName": d["moon_b_phase_name"], "day": int(d["moon_b_day"]) + 1},
            },
        }
        self._tag_store.set("WORLD", "jordh.calendar", json.dumps(calendar, ensure_ascii=False, sort_keys=True))

    async def _emit_hour_changed(self, tick_number: int, d: dict[str, Any]) -> None:
        await self._bus.emit({
            "type": "jordh_hour_changed",
            "source": self.name,
            "target": None,
            "tick": tick_number,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "priority": "low",
            "payload": {
                "hour_of_day": d["hour_of_day"],
                "day_of_month": d["day_of_month"],
                "month": d["month"],
                "season": d["season"],
                "moon_a_phase": d["moon_a_phase"],
                "moon_b_phase": d["moon_b_phase"],
            },
        })

    async def _emit_day_advanced(self, tick_number: int, d: dict[str, Any]) -> None:
        await self._bus.emit({
            "type": "jordh_day_advanced",
            "source": self.name,
            "target": None,
            "tick": tick_number,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "priority": "low",
            "payload": {
                "day_of_year": d["day_of_year"],
                "day_of_season": d["day_of_season"],
                "season": d["season"],
                "month": d["month"],
                "days_elapsed": self._state.days_elapsed,
                "moon_a_phase": d["moon_a_phase"],
                "moon_b_phase": d["moon_b_phase"],
            },
        })

    async def on_event(self, event: dict) -> None:
        """Slice 1+: no-op. Slices futuros podem usar isto."""
        pass

    # --- Slice 2: weather reaction ---

    async def _apply_current_weather(self) -> None:
        if self._interactions is None:
            return
        if hasattr(self._interactions, "apply_seasonal_ecology"):
            calendar = self.describe(self._state.tick)
            influences = calendar.get("influences", {})
            self._interactions.apply_seasonal_ecology(
                str(calendar["season"]),
                float(influences.get("harvest_multiplier", 1.0)),
            )
        raw_zones = self._tag_store.get("WORLD", "tlaloc.zone_weather", "{}")
        try:
            zone_weather = json.loads(raw_zones) if isinstance(raw_zones, str) else {}
        except json.JSONDecodeError:
            zone_weather = {}
        if zone_weather and hasattr(self._interactions, "apply_zone_weather"):
            weather_by_room = {
                room: weather
                for rooms in zone_weather.values() if isinstance(rooms, dict)
                for room, weather in rooms.items()
            }
            fingerprint = json.dumps(weather_by_room, sort_keys=True)
            if fingerprint != self._last_weather:
                self._last_weather = fingerprint
                self._interactions.apply_zone_weather(weather_by_room, self._reactions)
                await self._bus.emit({
                    "type": "jordh_zone_weather_applied",
                    "source": self.name,
                    "target": "WORLD",
                    "tick": self._state.tick,
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                    "priority": "low",
                    "payload": {"rooms": len(weather_by_room), "weather": weather_by_room},
                })
            return
        env = component.get(self._tag_store, self.room_vnum, "Environment")
        if env is None:
            return
        weather = env.tags.get("weather")
        if not weather or weather == self._last_weather:
            return
        self._last_weather = weather
        try:
            self._interactions.apply_weather_modifier(weather, self._reactions)
            log.info("jordh: weather %s aplicado em interactions", weather)
            await self._bus.emit({
                "type": "jordh_weather_applied",
                "source": self.name,
                "target": None,
                "tick": self._state.tick,
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "priority": "low",
                "payload": {
                    "weather": weather,
                    "room_vnum": self.room_vnum,
                },
            })
        except AttributeError:
            log.warning("jordh: interactions engine sem apply_weather_modifier")

    # --- Slice 3: plant lifecycle ---

    def plant_crop(
        self,
        node_vnum: str,
        seed_vnum: str,
        kind: str,
        planted_at_tick: int,
        weather: str = "",
    ) -> dict[str, Any]:
        if not self._lifecycle.is_valid_seed(kind, seed_vnum):
            return {"ok": False, "reason": "invalid_seed", "kind": kind, "seed": seed_vnum}
        if component.has(self._tag_store, node_vnum, "Crop"):
            return {"ok": False, "reason": "already_planted", "node": node_vnum}
        component.attach(
            self._tag_store, node_vnum,
            Component(name="Crop", tags={
                "state": "seed",
                "planted_at_tick": planted_at_tick,
                "kind": kind,
                "seed_vnum": seed_vnum,
                "weather_at_planting": weather,
            }),
        )
        return {
            "ok": True,
            "node": node_vnum,
            "kind": kind,
            "seed": seed_vnum,
            "state": "seed",
        }

    def harvest_crop(self, node_vnum: str) -> dict[str, Any]:
        crop = component.get(self._tag_store, node_vnum, "Crop")
        if crop is None:
            return {"ok": False, "reason": "no_crop", "node": node_vnum}
        state = crop.get("state", "withered")
        if state != "mature":
            return {"ok": False, "reason": "not_mature", "state": state}
        kind = crop.get("kind", "crop")
        yield_vnum = self._lifecycle.get_harvest_yield(kind)
        if yield_vnum is None:
            return {"ok": False, "reason": "no_yield_defined", "kind": kind}
        component.detach(self._tag_store, node_vnum, "Crop")
        return {
            "ok": True,
            "node": node_vnum,
            "kind": kind,
            "yield_vnum": yield_vnum,
            "yield_qty": 1,
        }

    def tick_crops(self, state: dict[str, Any]) -> list[dict[str, Any]]:
        """Avança o estado de todos os crops baseado em days_since_plant."""
        transitions: list[dict[str, Any]] = []
        for entity_id in self._tag_store.entities():
            if not component.has(self._tag_store, entity_id, "Crop"):
                continue
            crop = component.get(self._tag_store, entity_id, "Crop")
            if crop is None:
                continue
            old_state = crop.get("state", "withered")
            if old_state == "withered":
                continue
            kind = crop.get("kind", "crop")
            # Slice R3: timings em DIAS, não ticks
            planted_at_day = int(crop.get("planted_at_day", 0))
            current_day = state["day_of_year"]
            days_since_plant = current_day - planted_at_day
            if days_since_plant < 0:
                days_since_plant += DAYS_PER_YEAR  # wrap
            new_state = self._lifecycle.compute_state(kind, days_since_plant)
            if new_state != old_state:
                component.attach(
                    self._tag_store, entity_id,
                    Component(name="Crop", tags={
                        **crop.tags,
                        "state": new_state,
                        "last_state_change_day": current_day,
                    }),
                )
                transitions.append({
                    "node": entity_id,
                    "kind": kind,
                    "from": old_state,
                    "to": new_state,
                    "day": current_day,
                })
                log.info(
                    "jordh: crop %s state %s → %s (day=%d, days_since_plant=%d)",
                    entity_id, old_state, new_state, current_day, days_since_plant,
                )
        return transitions

    # --- Slice 4: soil depletion ---

    def get_soil_health(self, node_vnum: str) -> int:
        soil = component.get(self._tag_store, node_vnum, "Soil")
        if soil is None:
            return 100
        return int(soil.tags.get("health", 100))

    def init_soil(self, node_vnum: str, health: int = 100) -> None:
        if component.has(self._tag_store, node_vnum, "Soil"):
            return
        component.attach(
            self._tag_store, node_vnum,
            Component(name="Soil", tags={
                "health": max(0, min(100, health)),
                "last_depleted_at_day": 0,
                "last_recovered_at_day": 0,
            }),
        )

    def record_gather(self, node_vnum: str, qty: int = 1, current_day: int = 0) -> dict[str, Any]:
        if not component.has(self._tag_store, node_vnum, "Soil"):
            self.init_soil(node_vnum)
        soil = component.get(self._tag_store, node_vnum, "Soil")
        if soil is None:
            return {"ok": False, "reason": "no_soil", "node": node_vnum}
        old_health = int(soil.tags.get("health", 100))
        new_health = max(0, old_health - 5 * qty)
        depleted = new_health < 25
        component.attach(
            self._tag_store, node_vnum,
            Component(name="Soil", tags={
                **soil.tags,
                "health": new_health,
                "last_depleted_at_day": current_day,
            }),
        )
        if self._interactions is not None:
            try:
                self._interactions.set_soil_multiplier(node_vnum, new_health / 100.0)
            except AttributeError:
                pass
        log.info(
            "jordh: soil %s depleted %d → %d (gather qty=%d)",
            node_vnum, old_health, new_health, qty,
        )
        return {
            "ok": True,
            "node": node_vnum,
            "health": new_health,
            "depleted": depleted,
        }

    def tick_soil(self, state: dict[str, Any]) -> list[dict[str, Any]]:
        season = state["season"]
        season_mod = self._reactions.get_soil_recovery_modifier(season)
        recovery_per_day = max(0, int(round(1 * season_mod)))
        recoveries: list[dict[str, Any]] = []
        if recovery_per_day == 0:
            return recoveries
        for entity_id in self._tag_store.entities():
            if not component.has(self._tag_store, entity_id, "Soil"):
                continue
            soil = component.get(self._tag_store, entity_id, "Soil")
            if soil is None:
                continue
            old_health = int(soil.tags.get("health", 100))
            if old_health >= 100:
                continue
            new_health = min(100, old_health + recovery_per_day)
            component.attach(
                self._tag_store, entity_id,
                Component(name="Soil", tags={
                    **soil.tags,
                    "health": new_health,
                    "last_recovered_at_day": state["day_of_year"],
                }),
            )
            if self._interactions is not None:
                try:
                    self._interactions.set_soil_multiplier(entity_id, new_health / 100.0)
                except AttributeError:
                    pass
            recoveries.append({
                "node": entity_id,
                "old_health": old_health,
                "new_health": new_health,
                "season": season,
                "season_modifier": season_mod,
            })
        return recoveries

    # --- Slice E1: biomes (region rules) ---

    def get_biome_for_room(self, room_vnum: str) -> str:
        """Retorna o biome ID de um room (default "plains" se sem componente).

        Component `Biome` no room (tag_store) tem:
            biome_id: str (canonical, ex: "plains", "forest", "forest.tropical")
        Se não existir, retorna DEFAULT_BIOME ("plains").
        """
        bio = component.get(self._tag_store, room_vnum, "Biome")
        if bio is None:
            return DEFAULT_BIOME
        return str(bio.tags.get("biome_id", DEFAULT_BIOME))

    def set_biome_for_room(self, room_vnum: str, biome_id: str) -> dict[str, Any]:
        """Define o biome de um room (cria componente Biome)."""
        if self._biomes.get_biome(biome_id) is None:
            return {"ok": False, "reason": "unknown_biome", "biome": biome_id}
        component.attach(
            self._tag_store, room_vnum,
            Component(name="Biome", tags={"biome_id": biome_id}),
        )
        return {"ok": True, "room": room_vnum, "biome": biome_id}

    def apply_biome_modifiers(self, room_vnum: str) -> dict[str, Any]:
        """Aplica biome modifier per-node do room no Interactions engine.

        Combina com weather × soil × season já aplicados.
        """
        if self._interactions is None:
            return {"ok": False, "reason": "no_interactions", "room": room_vnum}
        biome_id = self.get_biome_for_room(room_vnum)
        try:
            interactions_state = self._interactions._state
        except AttributeError:
            return {"ok": False, "reason": "no_state", "room": room_vnum}
        applied_nodes = 0
        for vnum, istate in interactions_state.items():
            node_kind = str(istate.get("kind", ""))
            biome_mult = self._biomes.get_kind_modifier(biome_id, node_kind)
            istate["_biome_multiplier"] = float(biome_mult)
            applied_nodes += 1
        log.info(
            "jordh: biome %s aplicado em %d nodes do room %s",
            biome_id, applied_nodes, room_vnum,
        )
        return {
            "ok": True,
            "room": room_vnum,
            "biome": biome_id,
            "applied_nodes": applied_nodes,
        }

    def get_biome_info(self, biome_id: str, lang: str = "pt") -> dict[str, Any]:
        """Retorna display info do biome pra cmd_biome."""
        bio = self._biomes.get_biome(biome_id)
        if bio is None:
            return {"id": biome_id, "display": biome_id, "lore": None, "feeling": ""}
        return {
            "id": biome_id,
            "display": self._biomes.get_display_name(biome_id, lang=lang),
            "lore": self._biomes.get_lore_name(biome_id),
            "feeling": bio.get("feeling", ""),
            "is_subbiome": bio.get("_is_subbiome", False),
            "parent": bio.get("_parent_id"),
        }

    # --- Slice E2: eclipses (rare events when moons align) ---

    def detect_eclipse(self) -> dict[str, Any] | None:
        """Detecta eclipse ativo no estado atual (baseado em day_of_year + phases).

        Returns:
            dict com type, label_en/pt, lore, duration, regen_modifier ou None.
        """
        d = self.describe(self._state.tick)
        moons = get_moons_state(d["day_of_year"])
        return self._eclipses.detect(
            d["day_of_year"],
            moons["vael"]["phase"],
            moons["dusca"]["phase"],
        )

    def apply_eclipse_modifier(self, eclipse: dict[str, Any]) -> dict[str, Any]:
        """Aplica eclipse modifier per-node do Interactions engine."""
        if self._interactions is None:
            return {"ok": False, "reason": "no_interactions"}
        modifier = float(eclipse.get("regen_modifier", 1.0))
        try:
            interactions_state = self._interactions._state
        except AttributeError:
            return {"ok": False, "reason": "no_state"}
        applied_nodes = 0
        for vnum in interactions_state:
            interactions_state[vnum]["_eclipse_multiplier"] = modifier
            applied_nodes += 1
        log.info(
            "jordh: eclipse %s (modifier=%.2f) aplicado em %d nodes",
            eclipse.get("type"), modifier, applied_nodes,
        )
        return {
            "ok": True,
            "eclipse": eclipse.get("type"),
            "modifier": modifier,
            "applied_nodes": applied_nodes,
        }

    def clear_eclipse_modifier(self) -> None:
        """Limpa o modifier de eclipse (volta pro baseline 1.0)."""
        if self._interactions is None:
            return
        try:
            interactions_state = self._interactions._state
        except AttributeError:
            return
        for vnum in interactions_state:
            interactions_state[vnum]["_eclipse_multiplier"] = 1.0

    # --- Slice 5: seasonal effects ---

    def get_season_modifiers_table(self) -> dict[str, dict[str, Any]]:
        # WorldState não tem .season (é derivado). Usa describe() baseado no tick atual.
        d = self.describe(self._state.tick)
        season = d["season"]
        out: dict[str, dict[str, Any]] = {}
        for kind in ("well", "tree", "crop"):
            regen = self._reactions.get_season_regen_modifier(kind, season)
            growth = self._reactions.get_season_growth_bonus(kind, season)
            harvest = self._reactions.get_season_harvest_bonus(kind, season)
            wither = self._reactions.get_season_wither(kind, season)
            if regen != 1.0 or growth != 0 or harvest != 0 or wither:
                out[kind] = {
                    "regen_modifier": regen,
                    "growth_bonus": growth,
                    "harvest_bonus": harvest,
                    "wither": wither,
                }
        soil_mod = self._reactions.get_soil_recovery_modifier(season)
        if soil_mod != 1.0:
            out["soil"] = {"soil_recovery_modifier": soil_mod}
        return out

    def apply_season_effects(self) -> dict[str, Any]:
        if self._interactions is None:
            return {"season": None, "applied_kinds": [], "table": {}}
        d = self.describe(self._state.tick)
        season = d["season"]
        table = self.get_season_modifiers_table()
        applied_kinds: list[str] = []
        try:
            interactions_state_dict = self._interactions._state
        except AttributeError:
            return {"season": season, "applied_kinds": [], "table": table}
        for vnum, istate in interactions_state_dict.items():
            node_kind = str(istate.get("kind", ""))
            if node_kind in table and "regen_modifier" in table[node_kind]:
                season_mult = float(table[node_kind]["regen_modifier"])
                if season_mult != 1.0:
                    istate["_season_multiplier"] = season_mult
                    if node_kind not in applied_kinds:
                        applied_kinds.append(node_kind)
        log.info("jordh: season effects aplicados: %s", applied_kinds)
        return {
            "season": season,
            "applied_kinds": applied_kinds,
            "table": table,
        }

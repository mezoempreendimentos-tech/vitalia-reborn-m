"""TlalocEngine — primeiro motor da v0.1, nomeado em honra a Tláloc,
deus asteca da chuva, dos raios e da água.

Tláloc não "sugere" o clima: ele MANDA. A cada TICK, o motor
escolhe um valor de clima e escreve na tag `Environment.weather`
da sala configurada. Emite um evento `tag_set` para que outros
motores saibam da mudança.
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

log = logging.getLogger("yggdrasil.engines.tlaloc")

SEASONAL_WEATHER: dict[str, list[str]] = {
    "ashfall": ["heat_haze", "storm", "storm", "clear"],
    "highsun": ["clear", "clear", "heat_haze", "rain"],
    "leafwane": ["wind", "rain", "fog", "clear"],
    "pale_frost": ["frost", "fog", "rain", "clear"],
    "longnight": ["snow", "blizzard", "frost", "fog"],
    "thawtide": ["rain", "rain", "storm", "fog"],
    "greenfire": ["rain", "clear", "bloom", "storm"],
}


class Tlaloc:
    """Motor de clima nomeado em honra a Tláloc (deus asteca da chuva).

    Escreve `weather` no componente Environment da sala alvo.
    """

    name = "tlaloc"

    def __init__(
        self,
        config: dict[str, Any],
        bus: EventBus,
        tag_store: TagStore,
        room_loader: Any = None,
        zone_manifest: Any = None,
    ) -> None:
        # Defaults sensatos
        self.interval_ticks: int = int(config.get("interval_ticks", 1))
        self.room_vnum: str = str(config.get("room_vnum", "R010101010001"))
        self.weather_choices: list[str] = list(
            config.get(
                "weather_choices",
                ["clear", "rain", "fog", "storm"],
            )
        )
        self._bus = bus
        self._tag_store = tag_store
        self._room_loader = room_loader
        self._zone_manifest = zone_manifest
        self._room_sectors = self._load_room_sectors()
        if self.interval_ticks < 1:
            raise ValueError("interval_ticks deve ser >= 1")
        if not self.weather_choices:
            raise ValueError("weather_choices não pode ser vazio")

    async def on_start(self) -> None:
        log.info("Tlaloc iniciado (%d sala(s) setorializadas, interval=%d)", len(self._room_sectors), self.interval_ticks)

    async def on_tick(self, tick_number: int) -> None:
        # Só age a cada N ticks (usa o tick_number real, não contador interno)
        if tick_number % self.interval_ticks != 0:
            return
        # Escolhe o weather pelo tick (ciclo determinístico, fácil de testar).
        # tick 1 → idx 0 (primeira escolha), tick 2 → idx 1, etc.
        raw_calendar = self._tag_store.get("WORLD", "jordh.calendar", "{}")
        try:
            calendar = json.loads(raw_calendar) if isinstance(raw_calendar, str) else {}
        except json.JSONDecodeError:
            calendar = {}
        season = calendar.get("season") if isinstance(calendar, dict) else None
        choices = SEASONAL_WEATHER.get(str(season), self.weather_choices)
        influences = calendar.get("influences", {}) if isinstance(calendar, dict) else {}
        bias = influences.get("weather_bias") if isinstance(influences, dict) else None
        if isinstance(bias, str) and bias:
            # Uma ocorrência adicional altera a probabilidade sem deixar o
            # clima inteiramente previsível; a estação continua definindo a
            # paleta base de Tlaloc.
            choices = [*choices, bias]
        idx = ((tick_number - 1) // self.interval_ticks) % len(choices)
        weather = choices[idx]
        zone_weather: dict[str, dict[str, str]] = {}
        for room, sector in self._room_sectors.items() or {self.room_vnum: "heart"}.items():
            room_zone = self._zone_for_room(room)
            sector_choices = self._choices_for_sector(choices, sector)
            sector_weather = sector_choices[(idx + self._sector_offset(sector)) % len(sector_choices)]
            component.attach(self._tag_store, room, Component(name="Environment", tags={"weather": sector_weather, "sector": sector, "zone": room_zone}))
            zone_weather.setdefault(room_zone, {})[room] = sector_weather
        self._tag_store.set("WORLD", "tlaloc.zone_weather", json.dumps(zone_weather, sort_keys=True))
        await self._bus.emit({
            "type": "zone_weather_changed",
            "source": self.name,
            "target": "WORLD",
            "tick": tick_number,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "priority": "low",
            "payload": {"season": season, "weather": zone_weather},
        })
        log.info("tlaloc: %d sala(s) atualizadas para a estação %s", len(self._room_sectors), season)

    async def on_event(self, event: dict) -> None:
        # No v0.1, Tlaloc só reage a TICK. Outros eventos: no-op.
        pass

    def weather_for_room(self, room_vnum: str) -> str:
        environment = component.get(self._tag_store, room_vnum, "Environment")
        return str(environment.get("weather", "clear")) if environment else "clear"

    def _load_room_sectors(self) -> dict[str, str]:
        """Carrega salas de cada zona e define microclimas sem criar uma segunda topologia."""
        if self._room_loader is None:
            return {self.room_vnum: "heart"}
        root = Path(self._room_loader.data_root) / "world"
        sectors: dict[str, str] = {}
        for path in root.rglob("rooms.json"):
            try:
                rooms = json.loads(path.read_text(encoding="utf-8")).get("rooms", {})
            except (OSError, json.JSONDecodeError):
                continue
            for room in rooms:
                sectors[room] = self._sector_for_room(room)
        return sectors

    @staticmethod
    def _zone_for_room(room: str) -> str:
        return "/".join((room[1:3], room[3:5], room[5:7], room[7:9])) if len(room) >= 9 else "01/01/01/01"

    @staticmethod
    def _sector_for_room(room: str) -> str:
        number = int(room[-4:]) if room[-4:].isdigit() else 0
        if room.startswith("R01010102"):
            return ("dique", "mercado", "oficios", "muralha", "docas", "baixo")[min(5, max(0, (number - 1) // 8))]
        return ("highland", "heart", "lowland")[number % 3]

    @staticmethod
    def _sector_offset(sector: str) -> int:
        return sum(ord(char) for char in sector) % 4

    @staticmethod
    def _choices_for_sector(choices: list[str], sector: str) -> list[str]:
        modifiers = {
            "dique": ["rain", "storm"], "docas": ["fog", "rain"], "muralha": ["wind", "storm"],
            "mercado": ["clear"], "oficios": ["heat_haze"], "baixo": ["fog"],
        }
        return [*choices, *modifiers.get(sector, [])]

    async def on_stop(self) -> None:
        log.info("Tlaloc parando")

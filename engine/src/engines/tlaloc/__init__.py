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

# A ordem central impede mudanças naturais bruscas, como céu limpo para
# tempestade. Estados sazonais especiais encaixam-se como ramificações da
# mesma cadeia, para que neve, geada e floração também se aproximem aos poucos.
WEATHER_NEIGHBORS: dict[str, tuple[str, ...]] = {
    "clear": ("heat_haze", "bloom"),
    "heat_haze": ("clear", "rain"),
    "rain": ("heat_haze", "fog", "bloom"),
    "fog": ("rain", "wind", "frost"),
    "wind": ("fog", "storm"),
    "storm": ("wind", "blizzard"),
    "blizzard": ("storm", "snow"),
    "snow": ("blizzard", "frost"),
    "frost": ("snow", "fog"),
    "bloom": ("rain", "clear"),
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
        self.transition_interval_ticks = max(1, int(config.get("transition_interval_ticks", 6)))
        self.forecast_ticks = max(self.transition_interval_ticks, int(config.get("forecast_ticks", 24)))
        self._bus = bus
        self._tag_store = tag_store
        self._room_loader = room_loader
        self._zone_manifest = zone_manifest
        self._room_sectors = self._load_room_sectors()
        self._weather_state = self._load_weather_state()
        if self.interval_ticks < 1:
            raise ValueError("interval_ticks deve ser >= 1")
        if not self.weather_choices:
            raise ValueError("weather_choices não pode ser vazio")

    async def on_start(self) -> None:
        log.info(
            "Tlaloc iniciado (%d sala(s), transição=%d, previsão=%d)",
            len(self._room_sectors), self.transition_interval_ticks, self.forecast_ticks,
        )

    async def on_tick(self, tick_number: int) -> None:
        # Só age a cada N ticks (usa o tick_number real, não contador interno)
        if tick_number % self.interval_ticks != 0:
            return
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
        zone_weather: dict[str, dict[str, str]] = {}
        did_change = False
        for room, sector in self._room_sectors.items() or {self.room_vnum: "heart"}.items():
            room_zone = self._zone_for_room(room)
            sector_choices = self._choices_for_sector(choices, sector)
            target = self._forecast_for_sector(sector_choices, sector, tick_number)
            environment = component.get(self._tag_store, room, "Environment")
            current = self._weather_state.get(room) or self.weather_for_room(room)
            # A primeira materialização de uma sala não é uma transição: ela
            # estabelece seu microclima inicial. Em ciclos posteriores, o
            # estado persistido sempre percorre o grafo de forma gradual.
            if room not in self._weather_state and environment is None:
                current = target
            if current not in WEATHER_NEIGHBORS:
                current = self._seasonal_baseline(choices)
            weather = current
            if tick_number % self.transition_interval_ticks == 0:
                weather = self._step_toward(current, target)
            did_change = did_change or weather != self._weather_state.get(room)
            self._weather_state[room] = weather
            component.attach(self._tag_store, room, Component(name="Environment", tags={"weather": weather, "sector": sector, "zone": room_zone}))
            zone_weather.setdefault(room_zone, {})[room] = weather
        self._save_weather_state()
        self._tag_store.set("WORLD", "tlaloc.zone_weather", json.dumps(zone_weather, sort_keys=True))
        await self._bus.emit({
            "type": "zone_weather_changed",
            "source": self.name,
            "target": "WORLD",
            "tick": tick_number,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "priority": "low",
            "payload": {"season": season, "weather": zone_weather, "changed": did_change},
        })
        log.info("tlaloc: %d sala(s) avaliadas para a estação %s (mudou=%s)", len(self._room_sectors), season, did_change)

    async def on_event(self, event: dict) -> None:
        """Aceita ruptura apenas quando uma magia a declara explicitamente."""
        payload = event.get("payload", {})
        effect = payload.get("effect", {}) if isinstance(payload, dict) else {}
        event_type = str(event.get("type", ""))
        forced = ""
        magical = event_type == "spell_cast"
        if isinstance(effect, dict):
            forced = str(effect.get("weather_force") or effect.get("weather") or "")
            magical = magical or bool(effect.get("magical"))
        if isinstance(payload, dict):
            forced = forced or str(payload.get("weather_force") or "")
            magical = magical or bool(payload.get("magical"))
        if event_type != "weather_force" and not forced:
            return
        if not magical or forced not in WEATHER_NEIGHBORS:
            return
        rooms_raw = payload.get("rooms", []) if isinstance(payload, dict) else []
        rooms = [str(room) for room in rooms_raw] if isinstance(rooms_raw, list) else []
        room = str(payload.get("room") or payload.get("target_room") or "") if isinstance(payload, dict) else ""
        if room:
            rooms.append(room)
        if not rooms:
            rooms = list(self._room_sectors) or [self.room_vnum]
        changed: dict[str, dict[str, str]] = {}
        for room in dict.fromkeys(rooms):
            sector = self._room_sectors.get(room, self._sector_for_room(room))
            zone = self._zone_for_room(room)
            self._weather_state[room] = forced
            component.attach(self._tag_store, room, Component(name="Environment", tags={"weather": forced, "sector": sector, "zone": zone}))
            changed.setdefault(zone, {})[room] = forced
        self._save_weather_state()
        await self._bus.emit({
            "type": "zone_weather_changed", "source": self.name, "target": "WORLD",
            "tick": int(event.get("tick", 0)), "timestamp": datetime.now(timezone.utc).isoformat(),
            "priority": "high", "payload": {"weather": changed, "forced_by_magic": True},
        })

    def weather_for_room(self, room_vnum: str) -> str:
        environment = component.get(self._tag_store, room_vnum, "Environment")
        return str(environment.get("weather", "clear")) if environment else "clear"

    def _load_weather_state(self) -> dict[str, str]:
        raw = self._tag_store.get("WORLD", "tlaloc.weather_state", "{}")
        try:
            decoded = json.loads(raw) if isinstance(raw, str) else raw
        except json.JSONDecodeError:
            decoded = {}
        if not isinstance(decoded, dict):
            return {}
        return {
            str(room): str(weather)
            for room, weather in decoded.items()
            if str(weather) in WEATHER_NEIGHBORS
        }

    def _save_weather_state(self) -> None:
        self._tag_store.set("WORLD", "tlaloc.weather_state", json.dumps(self._weather_state, sort_keys=True))

    @staticmethod
    def _seasonal_baseline(choices: list[str]) -> str:
        for weather in ("clear", "rain", "frost", "snow", "fog"):
            if weather in choices:
                return weather
        return "clear"

    def _forecast_for_sector(self, choices: list[str], sector: str, tick_number: int) -> str:
        index = ((tick_number - 1) // self.forecast_ticks + self._sector_offset(sector)) % len(choices)
        candidate = choices[index]
        return candidate if candidate in WEATHER_NEIGHBORS else self._seasonal_baseline(choices)

    @staticmethod
    def _step_toward(current: str, target: str) -> str:
        """Avança somente uma aresta do grafo climático por oportunidade."""
        if current == target:
            return current
        queue: list[tuple[str, list[str]]] = [(current, [current])]
        visited = {current}
        while queue:
            weather, path = queue.pop(0)
            for adjacent in WEATHER_NEIGHBORS.get(weather, ()):
                if adjacent in visited:
                    continue
                next_path = [*path, adjacent]
                if adjacent == target:
                    return next_path[1]
                visited.add(adjacent)
                queue.append((adjacent, next_path))
        return current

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

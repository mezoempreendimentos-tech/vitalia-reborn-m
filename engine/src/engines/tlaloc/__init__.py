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
        if self.interval_ticks < 1:
            raise ValueError("interval_ticks deve ser >= 1")
        if not self.weather_choices:
            raise ValueError("weather_choices não pode ser vazio")

    async def on_start(self) -> None:
        log.info(
            "Tlaloc iniciado (room=%s, interval=%d, choices=%s)",
            self.room_vnum,
            self.interval_ticks,
            self.weather_choices,
        )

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
        # Escreve no componente Environment da sala
        component.attach(
            self._tag_store,
            self.room_vnum,
            Component(name="Environment", tags={"weather": weather}),
        )
        # Emite evento para outros motores
        await self._bus.emit({
            "type": "tag_set",
            "source": self.name,
            "target": self.room_vnum,
            "tick": tick_number,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "priority": "low",
            "payload": {
                "component": "Environment",
                "tag": "weather",
                "value": weather,
            },
        })
        log.info("tlaloc: %s agora tem weather=%s", self.room_vnum, weather)

    async def on_event(self, event: dict) -> None:
        # No v0.1, Tlaloc só reage a TICK. Outros eventos: no-op.
        pass

    async def on_stop(self) -> None:
        log.info("Tlaloc parando")

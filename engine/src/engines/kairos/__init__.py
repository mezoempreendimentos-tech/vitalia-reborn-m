"""Kairós — agenda temporal e eventos de oportunidade do mundo."""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any


class Engine:
    name = "kairos"

    def __init__(self, config: dict[str, Any], bus: Any, tag_store: Any) -> None:
        self._bus, self._tag_store = bus, tag_store
        self.phase_ticks = max(1, int(config.get("phase_ticks", 20)))
        self.phase = "dawn"

    async def on_start(self) -> None:
        return None

    async def on_tick(self, tick_number: int) -> None:
        phases = ("dawn", "day", "dusk", "night")
        next_phase = phases[(tick_number // self.phase_ticks) % len(phases)]
        self._tag_store.set("WORLD", "kairos.phase", next_phase)
        if next_phase != self.phase:
            self.phase = next_phase
            await self._bus.emit({"type": "time_phase", "source": self.name, "target": "WORLD", "tick": tick_number, "timestamp": datetime.now(timezone.utc).isoformat(), "priority": "low", "payload": {"phase": self.phase}})

    async def on_event(self, event: dict) -> None:
        return None

    async def on_stop(self) -> None:
        return None

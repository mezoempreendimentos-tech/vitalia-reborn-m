"""Athena — intenções determinísticas de NPC, sem bloquear o tick."""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from yggdrasil import component


class Engine:
    name = "athena"

    def __init__(self, config: dict[str, Any], bus: Any, tag_store: Any) -> None:
        self._bus, self._tag_store = bus, tag_store
        self.interval = max(1, int(config.get("decision_interval_ticks", 4)))

    async def on_start(self) -> None: return None

    async def on_tick(self, tick_number: int) -> None:
        if tick_number % self.interval:
            return
        for entity_id in self._tag_store.entities():
            if not entity_id.startswith("M"):
                continue
            position = component.get(self._tag_store, entity_id, "Position")
            if position is None:
                continue
            intent = "guard" if tick_number % (self.interval * 3) else "patrol"
            self._tag_store.set(entity_id, "athena.intent", intent)
            await self._bus.emit({"type": "npc_intent", "source": self.name, "target": entity_id, "tick": tick_number, "timestamp": datetime.now(timezone.utc).isoformat(), "priority": "low", "payload": {"intent": intent, "room": position.get("room")}})

    async def on_event(self, event: dict) -> None: return None
    async def on_stop(self) -> None: return None

"""Týr — reputação e vínculo inicial com facções do mundo."""
from __future__ import annotations

from typing import Any

from shared.live_state import load_json, save_json


FACTIONS = ("dawnwardens", "saltbound", "whispered")


class Engine:
    name = "tyr"

    def __init__(self, config: dict[str, Any], bus: Any, tag_store: Any) -> None:
        self._bus, self._tag_store = bus, tag_store
        self._ledger: dict[str, dict[str, int]] = load_json("tyr/reputation.json", {})

    def standings(self, entity_id: str) -> dict[str, int]:
        if entity_id not in self._ledger:
            self._ledger[entity_id] = {faction: 0 for faction in FACTIONS}
            self._save()
        return dict(self._ledger[entity_id])

    def pledge(self, entity_id: str, faction: str) -> tuple[bool, str]:
        faction = faction.lower()
        if faction not in FACTIONS:
            return False, "Facção desconhecida."
        standings = self.standings(entity_id)
        standings[faction] += 10
        self._ledger[entity_id] = standings
        self._save()
        return True, faction

    def _save(self) -> None: save_json("tyr/reputation.json", self._ledger)
    async def on_start(self) -> None: return None
    async def on_tick(self, tick_number: int) -> None: return None
    async def on_event(self, event: dict) -> None: return None
    async def on_stop(self) -> None: self._save()

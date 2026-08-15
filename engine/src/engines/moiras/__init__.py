"""Moiras — quests declarativas e progresso dirigido por eventos."""
from __future__ import annotations

from typing import Any

from shared.live_state import load_json, save_json


QUESTS = {
    "first_steps": {"title": "Primeiros passos", "event": "room_entered", "target": 3, "reward": 25},
    "witness_of_steel": {"title": "Testemunha do aço", "event": "death", "target": 1, "reward": 40},
    "hands_of_the_land": {"title": "Mãos da terra", "event": "gather_success", "target": 3, "reward": 30},
}


class Engine:
    name = "moiras"

    def __init__(self, config: dict[str, Any], bus: Any, tag_store: Any) -> None:
        self._bus, self._tag_store = bus, tag_store
        self._state: dict[str, dict[str, dict[str, int | str]]] = load_json("moiras/quests.json", {})

    def list_for(self, entity_id: str) -> dict[str, dict[str, int | str]]:
        return self._state.get(entity_id, {})

    def accept(self, entity_id: str, quest_id: str) -> tuple[bool, str]:
        if quest_id not in QUESTS:
            return False, "A trama não reconhece essa quest."
        quests = self._state.setdefault(entity_id, {})
        if quest_id in quests:
            return False, "Essa linha do destino já foi aceita."
        quests[quest_id] = {"progress": 0, "done": 0}
        self._save()
        return True, QUESTS[quest_id]["title"]

    async def on_event(self, event: dict) -> None:
        actor = str(event.get("source", ""))
        if not actor.startswith("P"):
            return
        for quest_id, state in self._state.get(actor, {}).items():
            quest = QUESTS.get(quest_id)
            if quest is None or state.get("done") or event.get("type") != quest["event"]:
                continue
            state["progress"] = min(int(quest["target"]), int(state.get("progress", 0)) + 1)
            if state["progress"] >= int(quest["target"]):
                state["done"] = 1
                await self._bus.emit({"type": "quest_completed", "source": actor, "target": quest_id, "tick": event.get("tick", 0), "timestamp": event.get("timestamp", ""), "priority": "normal", "payload": {"reward": quest["reward"]}})
            self._save()

    def _save(self) -> None: save_json("moiras/quests.json", self._state)
    async def on_start(self) -> None: return None
    async def on_tick(self, tick_number: int) -> None: return None
    async def on_stop(self) -> None: self._save()

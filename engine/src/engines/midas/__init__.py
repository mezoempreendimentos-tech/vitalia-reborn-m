"""Midas — moeda e comércio atômico por personagem."""
from __future__ import annotations

from typing import Any

from shared.live_state import load_json, save_json


class Engine:
    name = "midas"

    def __init__(self, config: dict[str, Any], bus: Any, tag_store: Any, object_loader: Any = None) -> None:
        self._bus, self._tag_store, self._object_loader = bus, tag_store, object_loader
        self.starting_copper = max(0, int(config.get("starting_copper", 40)))
        self._wallets: dict[str, int] = {str(key): int(value) for key, value in load_json("midas/wallets.json", {}).items()}

    def balance(self, entity_id: str) -> int:
        if entity_id not in self._wallets:
            self._wallets[entity_id] = self.starting_copper
            self._save()
        return self._wallets[entity_id]

    def credit(self, entity_id: str, amount: int) -> int:
        self._wallets[entity_id] = max(0, self.balance(entity_id) + int(amount))
        self._save()
        return self._wallets[entity_id]

    def debit(self, entity_id: str, amount: int) -> bool:
        if amount < 0 or self.balance(entity_id) < amount:
            return False
        self._wallets[entity_id] -= amount
        self._save()
        return True

    def quote(self, base_value: int, scarcity: float = 1.0) -> int:
        return max(1, round(max(1, base_value) * max(0.5, min(2.0, scarcity))))

    def _save(self) -> None:
        save_json("midas/wallets.json", self._wallets)

    async def on_start(self) -> None: return None
    async def on_tick(self, tick_number: int) -> None: return None
    async def on_event(self, event: dict) -> None:
        if event.get("type") == "quest_completed":
            reward = int(event.get("payload", {}).get("reward", 0))
            if reward:
                self.credit(str(event.get("source", "")), reward)
    async def on_stop(self) -> None: self._save()

"""Kali — mutações, efeitos temporários e suas expirações."""
from __future__ import annotations

from typing import Any

from yggdrasil import component
from yggdrasil.component import Component


class Engine:
    name = "kali"

    def __init__(self, config: dict[str, Any], bus: Any, tag_store: Any) -> None:
        self._bus, self._tag_store = bus, tag_store

    def apply(self, entity_id: str, mutation: str, expires_at_tick: int) -> None:
        component.attach(self._tag_store, entity_id, Component(name="Mutation", tags={"name": mutation[:48], "expires_at": max(0, int(expires_at_tick))}))

    def describe(self, entity_id: str) -> dict[str, Any]:
        mutation = component.get(self._tag_store, entity_id, "Mutation")
        return mutation.tags if mutation else {}

    async def on_start(self) -> None: return None

    async def on_tick(self, tick_number: int) -> None:
        for entity_id in self._tag_store.entities():
            mutation = component.get(self._tag_store, entity_id, "Mutation")
            if mutation and int(mutation.get("expires_at", 0)) and tick_number >= int(mutation.get("expires_at", 0)):
                component.detach(self._tag_store, entity_id, "Mutation")

    async def on_event(self, event: dict) -> None: return None
    async def on_stop(self) -> None: return None

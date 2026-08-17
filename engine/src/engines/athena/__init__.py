"""Athena — IA cooperativa de NPCs, patrulhas e caçadores de recompensa."""
from __future__ import annotations

from collections import deque
from datetime import datetime, timezone
from typing import Any

from yggdrasil import component
from yggdrasil.position import set_position
from shared.live_state import load_json, save_json


class Engine:
    name = "athena"

    def __init__(self, config: dict[str, Any], bus: Any, tag_store: Any, room_loader: Any = None) -> None:
        self._bus, self._tag_store, self._room_loader = bus, tag_store, room_loader
        self.interval = max(1, int(config.get("decision_interval_ticks", 4)))
        self.hunter_interval = max(self.interval, int(config.get("hunter_interval_ticks", 6)))

    async def on_start(self) -> None:
        self._bus.subscribe("death", self._on_death)

    async def on_tick(self, tick_number: int) -> None:
        if tick_number % self.interval:
            return
        players = self._players()
        for entity_id in self._tag_store.entities():
            if not entity_id.startswith("M"):
                continue
            position = component.get(self._tag_store, entity_id, "Position")
            if position is None:
                continue
            hunter = bool(self._tag_store.get(entity_id, "athena.hunter", False)) or "hunter" in entity_id.lower()
            if hunter and tick_number % self.hunter_interval == 0:
                await self._hunt(entity_id, str(position.get("room", "")), players, tick_number)
                continue
            intent = "guard" if tick_number % (self.interval * 3) else "patrol"
            self._tag_store.set(entity_id, "athena.intent", intent)
            await self._emit("npc_intent", entity_id, tick_number, {"intent": intent, "room": position.get("room")})

    def _players(self) -> list[str]:
        return [entity_id for entity_id in self._tag_store.entities() if entity_id.startswith("P") and component.has(self._tag_store, entity_id, "Health")]

    async def _hunt(self, hunter_id: str, hunter_room: str, players: list[str], tick: int) -> None:
        hunter_level = int(self._tag_store.get(hunter_id, "athena.rank", 1))
        candidates: list[tuple[int, str, str]] = []
        for player_id in players:
            position = component.get(self._tag_store, player_id, "Position")
            health = component.get(self._tag_store, player_id, "Health")
            if position is None or health is None or int(health.get("hp", 0)) <= 0:
                continue
            level = int(self._tag_store.get(player_id, "component.Character.level", 1))
            candidates.append((abs(level - hunter_level), player_id, str(position.get("room", ""))))
        if not candidates:
            return
        _, target_id, target_room = min(candidates)
        self._tag_store.set(hunter_id, "athena.target", target_id)
        if hunter_room == target_room:
            self._tag_store.set(hunter_id, "athena.intent", "engage")
            await self._bus.emit({"type": "attack", "source": self.name, "target": target_id, "tick": tick, "timestamp": datetime.now(timezone.utc).isoformat(), "priority": "high", "payload": {"attacker": hunter_id, "defender": target_id, "reason": "bounty"}})
            await self._emit("npc_intent", hunter_id, tick, {"intent": "engage", "target": target_id, "room": hunter_room})
            return
        next_room = self._next_step(hunter_room, target_room)
        if next_room:
            set_position(self._tag_store, hunter_id, next_room, tick=tick)
            self._tag_store.set(hunter_id, "athena.intent", "hunt")
            await self._emit("npc_intent", hunter_id, tick, {"intent": "hunt", "target": target_id, "room": next_room})

    def _next_step(self, start: str, goal: str) -> str | None:
        if self._room_loader is None or not start or not goal:
            return None
        queue: deque[tuple[str, str | None]] = deque([(start, None)])
        visited = {start}
        while queue and len(visited) < 120:
            room_id, first = queue.popleft()
            if room_id == goal:
                return first
            room = self._room_loader.get(room_id) or {}
            exits = room.get("exits", {})
            if not isinstance(exits, dict):
                continue
            for destination in exits.values():
                if not isinstance(destination, str) or destination in visited:
                    continue
                visited.add(destination)
                queue.append((destination, destination if first is None else first))
        return None

    async def _on_death(self, event: dict) -> None:
        payload = event.get("payload", {})
        killer = payload.get("killer")
        defeated = payload.get("entity") or event.get("target")
        if isinstance(killer, str) and killer.startswith("P") and isinstance(defeated, str) and defeated.startswith("M") and bool(self._tag_store.get(defeated, "athena.hunter", False)):
            proofs = load_json("nemesis/bounty_completions.json", [])
            if not isinstance(proofs, list):
                proofs = []
            proofs.append({
                "id": f"{defeated}:{killer}:{event.get('tick', 0)}",
                "playerId": killer,
                "hunterId": defeated,
                "rank": int(self._tag_store.get(defeated, "athena.rank", 1)),
                "createdAt": int(datetime.now(timezone.utc).timestamp() * 1000),
            })
            save_json("nemesis/bounty_completions.json", proofs[-300:])
            return
        if not isinstance(killer, str) or not killer.startswith("M"):
            return
        if not bool(self._tag_store.get(killer, "athena.hunter", False)):
            return
        rank = int(self._tag_store.get(killer, "athena.rank", 1)) + 1
        self._tag_store.set(killer, "athena.rank", rank)
        health = component.get(self._tag_store, killer, "Health")
        if health is not None:
            health.tags["max_hp"] = int(health.get("max_hp", 1)) + 4
            health.tags["hp"] = min(int(health.get("max_hp", 1)), int(health.get("hp", 0)) + 8)
            component.attach(self._tag_store, killer, health)

    async def _emit(self, event_type: str, target: str, tick: int, payload: dict[str, Any]) -> None:
        await self._bus.emit({"type": event_type, "source": self.name, "target": target, "tick": tick, "timestamp": datetime.now(timezone.utc).isoformat(), "priority": "low", "payload": payload})

    async def on_event(self, event: dict) -> None: return None
    async def on_stop(self) -> None: return None

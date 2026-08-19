"""Pequena rota econômica física do Limbo, executada no tick do mundo.

É intencionalmente uma cadeia curta de desenvolvimento: o coletor colhe no
pomar, vende fruta existente ao padeiro, recebe cobres e compra pão do mesmo
inventário. Não existe crédito de recurso urbano nem mercadoria de balcão
infinita neste fluxo.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from yggdrasil import component, position
from yggdrasil.inventory import Inventory
from yggdrasil.mob_spawn import despawn_mob, spawn_mob


class LimboTradeEngine:
    name = "limbo_trade"

    COLLECTOR_VNUM = "M010101010003"
    BAKER_VNUM = "M010101010004"
    FRUIT_VNUM = "O010101010005"
    BREAD_VNUM = "O010101010010"
    ORCHARD_ROOM = "R010101010002"
    BAKERY_ROOM = "R010101010004"
    CARAVAN_VNUM = "M010101010005"
    CARAVAN_ROOM = "R010101010001"
    ZONE_PREFIX = "R01010101"

    def __init__(self, config: dict[str, Any], bus, tag_store) -> None:
        self._bus = bus
        self._tag_store = tag_store
        self.interval = max(1, int(config.get("interval_ticks", 6)))
        self.caravan_interval = max(self.interval, int(config.get("caravan_interval_ticks", 30)))
        self.caravan_stay_ticks = max(1, int(config.get("caravan_stay_ticks", 12)))
        self._midas = None
        self._object_loader = None
        self._mob_loader = None
        self._state_path = Path(config.get("state_path", "live/limbo_trade/state.json"))
        self._state = self._load_state()

    def set_context(self, host, object_loader, mob_loader) -> None:
        self._midas = host.get("midas")
        self._object_loader = object_loader
        self._mob_loader = mob_loader

    def _load_state(self) -> dict[str, int]:
        try:
            return json.loads(self._state_path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {"phase": 0, "cycles": 0}

    def _save_state(self) -> None:
        self._state_path.parent.mkdir(parents=True, exist_ok=True)
        self._state_path.write_text(json.dumps(self._state, ensure_ascii=False, indent=2), encoding="utf-8")

    def _entity(self, vnum: str) -> str | None:
        for entity_id in sorted(self._tag_store.entities()):
            mob = component.get(self._tag_store, entity_id, "Mob")
            if mob and str(mob.get("vnum", "")) == vnum and bool(mob.get("is_alive", True)):
                return entity_id
        return None

    @staticmethod
    def _name(loader, vnum: str) -> str:
        entry = loader.get(vnum) if loader is not None else None
        if isinstance(entry, dict):
            return str(entry.get("name", {}).get("pt", vnum))
        return vnum

    async def on_start(self) -> None:
        return None

    async def on_stop(self) -> None:
        self._save_state()

    async def on_event(self, event: dict) -> None:
        return None

    async def on_tick(self, tick_number: int) -> None:
        await self._tick_caravan(tick_number)
        if tick_number % self.interval:
            return
        collector = self._entity(self.COLLECTOR_VNUM)
        baker = self._entity(self.BAKER_VNUM)
        if collector is None or baker is None or self._midas is None:
            return
        self._state["phase"] = (int(self._state.get("phase", 0)) + 1) % 4
        self._state["cycles"] = int(self._state.get("cycles", 0)) + 1
        phase = self._state["phase"]

        if phase == 0:
            position.set_position(self._tag_store, collector, self.ORCHARD_ROOM, tick=tick_number)
            Inventory.add_item(self._tag_store, collector, self.FRUIT_VNUM, 2, is_stackable=True, object_loader=self._object_loader)
        elif phase == 1:
            position.set_position(self._tag_store, collector, self.BAKERY_ROOM, tick=tick_number)
            amount = Inventory.remove_item(self._tag_store, collector, self.FRUIT_VNUM, 2)
            if amount:
                Inventory.add_item(self._tag_store, baker, self.FRUIT_VNUM, amount, is_stackable=True, object_loader=self._object_loader)
                paid = amount * 2
                if self._midas.debit(baker, paid):
                    self._midas.credit(collector, paid)
        elif phase == 2:
            fruit = Inventory.remove_item(self._tag_store, baker, self.FRUIT_VNUM, 2)
            if fruit:
                Inventory.add_item(self._tag_store, baker, self.BREAD_VNUM, fruit, is_stackable=True, object_loader=self._object_loader)
        else:
            bread = Inventory.remove_item(self._tag_store, baker, self.BREAD_VNUM, 1)
            if bread and self._midas.debit(collector, 3):
                Inventory.add_item(self._tag_store, collector, self.BREAD_VNUM, bread, is_stackable=True, object_loader=self._object_loader)
                self._midas.credit(baker, 3)
            elif bread:
                Inventory.add_item(self._tag_store, baker, self.BREAD_VNUM, bread, is_stackable=True, object_loader=self._object_loader)
        self._save_state()

    async def _tick_caravan(self, tick_number: int) -> None:
        """A caravana é uma entidade concreta: chega, carrega mercadoria e parte."""
        caravan = self._entity(self.CARAVAN_VNUM)
        arrived_tick = int(self._state.get("caravan_arrived_tick", -1))
        if caravan is not None:
            if arrived_tick >= 0 and tick_number - arrived_tick >= self.caravan_stay_ticks:
                despawn_mob(self._tag_store, caravan)
                self._state["caravan_arrived_tick"] = -1
                self._save_state()
            return
        last = int(self._state.get("last_caravan_tick", -self.caravan_interval))
        if tick_number - last < self.caravan_interval or self._mob_loader is None:
            return
        blueprint = self._mob_loader.get(self.CARAVAN_VNUM)
        caravan = spawn_mob(
            self._tag_store, blueprint or {}, room=self.CARAVAN_ROOM, tick=tick_number,
        )
        if caravan is None:
            return
        # A carga é colocada no inventário da caravana; ela nunca é um anúncio vazio.
        Inventory.add_item(self._tag_store, caravan, "O010101010009", 1, is_stackable=True, object_loader=self._object_loader)
        Inventory.add_item(self._tag_store, caravan, self.BREAD_VNUM, 3, is_stackable=True, object_loader=self._object_loader)
        self._state["last_caravan_tick"] = tick_number
        self._state["caravan_arrived_tick"] = tick_number
        self._save_state()
        await self._bus.emit({
            "type": "system_zone_broadcast",
            "source": self.name,
            "payload": {
                "zone": self.ZONE_PREFIX,
                "text": "Uma caravana de contrabando acaba de chegar ao Limbo, com carga de cidades distantes.",
            },
        })

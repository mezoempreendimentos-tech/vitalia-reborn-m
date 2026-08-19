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
        raw_shop_stock = load_json("midas/shop_stock.json", {})
        self._shop_stock: dict[str, dict[str, int]] = {
            str(shop_id): {str(vnum): int(qty) for vnum, qty in stock.items()}
            for shop_id, stock in raw_shop_stock.items() if isinstance(stock, dict)
        }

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

    def shop_stock(self, shop_id: str, item_vnum: str, declared_quantity: int | None) -> int | None:
        """Retorna o estoque de uma oferta declarada.

        ``None`` representa disponibilidade permanente e é declarada pela
        própria fala. Estoques finitos são inicializados apenas a partir da
        quantidade declarada, mantendo compras de sessões diferentes atômicas.
        """
        if declared_quantity is None:
            return None
        shop = self._shop_stock.setdefault(shop_id, {})
        if item_vnum not in shop:
            shop[item_vnum] = max(0, int(declared_quantity))
            self._save()
        return shop[item_vnum]

    def take_shop_stock(self, shop_id: str, item_vnum: str, declared_quantity: int | None) -> bool:
        current = self.shop_stock(shop_id, item_vnum, declared_quantity)
        if current is None:
            return True
        if current <= 0:
            return False
        self._shop_stock[shop_id][item_vnum] = current - 1
        self._save()
        return True

    def restore_shop_stock(self, shop_id: str, item_vnum: str, declared_quantity: int | None) -> None:
        if declared_quantity is None:
            return
        current = self.shop_stock(shop_id, item_vnum, declared_quantity)
        if current is not None:
            self._shop_stock[shop_id][item_vnum] = current + 1
            self._save()

    def _save(self) -> None:
        save_json("midas/wallets.json", self._wallets)
        save_json("midas/shop_stock.json", self._shop_stock)

    async def on_start(self) -> None: return None
    async def on_tick(self, tick_number: int) -> None: return None
    async def on_event(self, event: dict) -> None:
        if event.get("type") == "quest_completed":
            reward = int(event.get("payload", {}).get("reward", 0))
            if reward:
                self.credit(str(event.get("source", "")), reward)
    async def on_stop(self) -> None: self._save()

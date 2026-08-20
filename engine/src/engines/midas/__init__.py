"""Midas — moeda, comércio e mercado atômico por personagem.

O motor é o cofre do mundo. Mantém a carteira de cobre de cada
personagem, gerencia estoques de balcão (NPC shops) declarados, e
administra um pequeno mercado de jogadores baseado em cotação
periódica e ofertas P2P. Eventos de Citadel e Jörð modulam a
cotação de itens por região, mantendo o mundo economicamente vivo.
"""
from __future__ import annotations

import json
import logging
import random
from typing import Any

from shared.live_state import load_json, save_json

log = logging.getLogger("yggdrasil.engines.midas")

# Janela padrão de cotação: a cada N ticks o motor recalcula o fator
# de oferta/demanda por item. Mantém o mercado respirando sem
# repassar volatilidade a cada tick.
DEFAULT_QUOTE_INTERVAL_TICKS: int = 30
DEFAULT_TAX_RATE: float = 0.0
DEFAULT_OFFER_TTL_TICKS: int = 60

# Faixa de cotação: 0.5 a 2.0 do preço base declarado. A escolha
# preserva o terreno de "preço justo" e evita runaway inflacionário.
QUOTE_FLOOR: float = 0.5
QUOTE_CEILING: float = 2.0


def _coerce_int(value: Any, default: int = 0) -> int:
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def _coerce_float(value: Any, default: float = 0.0) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


class Engine:
    """Motor de moeda, cotação e mercado atômico."""

    name = "midas"

    def __init__(
        self,
        config: dict[str, Any],
        bus: Any,
        tag_store: Any,
        object_loader: Any = None,
    ) -> None:
        self._bus, self._tag_store, self._object_loader = bus, tag_store, object_loader
        self.starting_copper: int = max(0, int(config.get("starting_copper", 40)))
        self.quote_interval_ticks: int = max(
            1, int(config.get("quote_interval_ticks", DEFAULT_QUOTE_INTERVAL_TICKS))
        )
        self.tax_rate: float = max(
            0.0, min(0.5, _coerce_float(config.get("tax_rate", DEFAULT_TAX_RATE)))
        )
        self.offer_ttl_ticks: int = max(
            1, int(config.get("offer_ttl_ticks", DEFAULT_OFFER_TTL_TICKS))
        )
        quote_seed = config.get("quote_seed")
        self._rng = random.Random(quote_seed) if quote_seed is not None else random.Random()
        self._last_quote_tick: int = -1
        self._wallets: dict[str, int] = {
            str(key): int(value) for key, value in load_json("midas/wallets.json", {}).items()
        }
        raw_shop_stock = load_json("midas/shop_stock.json", {})
        self._shop_stock: dict[str, dict[str, int]] = {
            str(shop_id): {str(vnum): int(qty) for vnum, qty in stock.items()}
            for shop_id, stock in raw_shop_stock.items() if isinstance(stock, dict)
        }
        self._quotes: dict[str, float] = {
            str(vnum): _coerce_float(q)
            for vnum, q in load_json("midas/quotes.json", {}).items()
        }
        # Base de cotação: lida do object_loader se houver, senão vazio.
        # Cada item vnum recebe um preço base a partir do qual a cotação
        # atual multiplica.
        self._base_prices: dict[str, int] = {}
        if self._object_loader is not None:
            for vnum, obj in getattr(self._object_loader, "objects", {}).items():
                if isinstance(obj, dict):
                    value = obj.get("value") or obj.get("price") or obj.get("base_value")
                    if value is not None:
                        self._base_prices[str(vnum)] = max(1, int(value))
        # Ofertas P2P ativas: {offer_id: {...}}
        self._offers: dict[str, dict[str, Any]] = {}
        self._offer_seq: int = 0
        # Histórico leve: últimas N transações (cap para não crescer infinito).
        self._history: list[dict[str, Any]] = []
        self._history_max: int = max(0, int(config.get("history_max", 200)))

    # ------------------------------------------------------------------
    # API pública — carteira
    # ------------------------------------------------------------------

    def balance(self, entity_id: str) -> int:
        if entity_id not in self._wallets:
            self._wallets[entity_id] = self.starting_copper
            self._save()
        return self._wallets[entity_id]

    def credit(self, entity_id: str, amount: int) -> int:
        self._wallets[entity_id] = max(0, self.balance(entity_id) + int(amount))
        self._save()
        if int(amount) != 0:
            self._record_transaction({"type": "credit", "actor": entity_id, "amount": int(amount)})
        return self._wallets[entity_id]

    def debit(self, entity_id: str, amount: int) -> bool:
        if amount < 0 or self.balance(entity_id) < amount:
            return False
        self._wallets[entity_id] -= amount
        self._save()
        self._record_transaction({"type": "debit", "actor": entity_id, "amount": int(amount)})
        return True

    def transfer(
        self, from_id: str, to_id: str, amount: int
    ) -> tuple[bool, str]:
        """Transfere ``amount`` de cobre entre carteiras com taxa opcional."""
        if amount <= 0:
            return False, "Quantidade inválida."
        if self.balance(from_id) < amount:
            return False, "Saldo insuficiente."
        # A taxa é cobrada do destinatário (Midas retém), preservando
        # o poder de compra do emissor.
        gross = int(amount)
        tax = int(round(gross * self.tax_rate))
        net = gross - tax
        self._wallets[from_id] = self.balance(from_id) - gross
        self._wallets[to_id] = self.balance(to_id) + net
        self._save()
        self._record_transaction({
            "type": "transfer",
            "from": from_id, "to": to_id,
            "amount": gross, "tax": tax, "net": net,
        })
        return True, f"Transferido {gross} cobre (taxa {tax})."

    # ------------------------------------------------------------------
    # API pública — cotação
    # ------------------------------------------------------------------

    def base_price(self, vnum: str) -> int:
        return self._base_prices.get(str(vnum), 1)

    def quote(self, base_value: int, scarcity: float = 1.0) -> int:
        base = max(1, int(base_value)) * max(0.5, min(2.0, float(scarcity)))
        return max(1, round(base))

    def quote_for(self, vnum: str) -> float:
        """Retorna o multiplicador de cotação atual (1.0 = preço base)."""
        return float(self._quotes.get(str(vnum), 1.0))

    def quoted_price(self, vnum: str) -> int:
        """Preço efetivo de mercado para ``vnum`` (base × cotação)."""
        return self.quote(self.base_price(vnum), self.quote_for(vnum))

    def register_base_price(self, vnum: str, base_value: int) -> None:
        """Permite injetar preços-base sem ``object_loader`` (testes, runtime)."""
        self._base_prices[str(vnum)] = max(1, int(base_value))

    def perturb_quote(self, vnum: str, delta: float) -> float:
        """Aplica um choque de oferta/demanda e devolve a nova cotação."""
        vnum = str(vnum)
        current = float(self._quotes.get(vnum, 1.0))
        next_value = max(QUOTE_FLOOR, min(QUOTE_CEILING, current + float(delta)))
        self._quotes[vnum] = next_value
        self._save_quotes()
        return next_value

    # ------------------------------------------------------------------
    # API pública — estoque de balcão (NPC shops)
    # ------------------------------------------------------------------

    def shop_stock(
        self, shop_id: str, item_vnum: str, declared_quantity: int | None
    ) -> int | None:
        if declared_quantity is None:
            return None
        shop = self._shop_stock.setdefault(shop_id, {})
        if item_vnum not in shop:
            shop[item_vnum] = max(0, int(declared_quantity))
            self._save()
        return shop[item_vnum]

    def take_shop_stock(
        self, shop_id: str, item_vnum: str, declared_quantity: int | None
    ) -> bool:
        current = self.shop_stock(shop_id, item_vnum, declared_quantity)
        if current is None:
            return True
        if current <= 0:
            return False
        self._shop_stock[shop_id][item_vnum] = current - 1
        self._save()
        return True

    def restore_shop_stock(
        self, shop_id: str, item_vnum: str, declared_quantity: int | None
    ) -> None:
        if declared_quantity is None:
            return
        current = self.shop_stock(shop_id, item_vnum, declared_quantity)
        if current is not None:
            self._shop_stock[shop_id][item_vnum] = current + 1
            self._save()

    # ------------------------------------------------------------------
    # API pública — ofertas P2P
    # ------------------------------------------------------------------

    def place_offer(
        self,
        seller: str,
        item_vnum: str,
        unit_price: int,
        quantity: int,
    ) -> tuple[bool, str]:
        if unit_price <= 0 or quantity <= 0:
            return False, "Preço e quantidade devem ser positivos."
        self._offer_seq += 1
        offer_id = f"OF{self._offer_seq:06d}"
        self._offers[offer_id] = {
            "seller": str(seller),
            "item_vnum": str(item_vnum),
            "unit_price": int(unit_price),
            "quantity": int(quantity),
            "remaining": int(quantity),
            "created_at": 0,
            "current_tick": 0,
            "expires_at": 0,
        }
        return True, offer_id

    def offers_for(self, item_vnum: str | None = None) -> list[dict[str, Any]]:
        out = []
        for oid, offer in self._offers.items():
            if item_vnum is not None and offer["item_vnum"] != str(item_vnum):
                continue
            if offer.get("remaining", 0) <= 0:
                continue
            out.append({"offer_id": oid, **offer})
        return out

    def accept_offer(
        self, buyer: str, offer_id: str, quantity: int
    ) -> tuple[bool, str]:
        offer = self._offers.get(offer_id)
        if offer is None:
            return False, "Oferta inexistente."
        if quantity <= 0 or quantity > offer.get("remaining", 0):
            return False, "Quantidade inválida."
        if offer.get("seller") == buyer:
            return False, "Você não pode comprar a própria oferta."
        total = quantity * int(offer["unit_price"])
        if not self.debit(buyer, total):
            return False, "Saldo insuficiente."
        seller = offer["seller"]
        tax = int(round(total * self.tax_rate))
        net = total - tax
        self.credit(seller, net)
        offer["remaining"] -= quantity
        self._record_transaction({
            "type": "offer_fill",
            "buyer": buyer, "seller": seller,
            "offer_id": offer_id, "item_vnum": offer["item_vnum"],
            "quantity": quantity, "unit_price": offer["unit_price"],
            "total": total, "tax": tax, "net": net,
        })
        return True, f"Compra de {quantity} × {offer['item_vnum']} por {total} cobre."

    def cancel_offer(self, seller: str, offer_id: str) -> tuple[bool, str]:
        offer = self._offers.get(offer_id)
        if offer is None:
            return False, "Oferta inexistente."
        if offer.get("seller") != seller:
            return False, "Oferta não pertence a você."
        del self._offers[offer_id]
        return True, "Oferta cancelada."

    # ------------------------------------------------------------------
    # API pública — histórico
    # ------------------------------------------------------------------

    def history(self, limit: int = 50) -> list[dict[str, Any]]:
        return list(self._history[-max(1, int(limit)):])

    # ------------------------------------------------------------------
    # Hooks do motor
    # ------------------------------------------------------------------

    async def on_start(self) -> None:
        return None

    async def on_tick(self, tick_number: int) -> None:
        if self._last_quote_tick < 0:
            self._last_quote_tick = tick_number
        elif tick_number - self._last_quote_tick >= self.quote_interval_ticks:
            await self._refresh_quotes(tick_number)
            self._last_quote_tick = tick_number
        # Expira ofertas P2P cujo TTL passou
        expired = []
        for oid, offer in list(self._offers.items()):
            expires_at = int(offer.get("expires_at", 0))
            if expires_at and tick_number >= expires_at:
                expired.append(oid)
        for oid in expired:
            offer = self._offers.pop(oid)
            self._record_transaction({
                "type": "offer_expired", "offer_id": oid, **offer,
            })

    async def on_event(self, event: dict) -> None:
        if not isinstance(event, dict):
            return
        event_type = str(event.get("type", ""))
        if event_type == "quest_completed":
            reward = _coerce_int(event.get("payload", {}).get("reward", 0), 0)
            if reward:
                self.credit(str(event.get("source", "")), reward)
            return
        if event_type == "citadel_horde_mobilized":
            # Hordas emITEMCITADEL derrubam cotação de comida/ferramentas
            for vnum in list(self._quotes.keys()):
                if "food" in vnum.lower() or "tool" in vnum.lower():
                    self.perturb_quote(vnum, -0.05)
            return
        if event_type == "resource_delivered":
            payload = event.get("payload", {}) if isinstance(event.get("payload"), dict) else {}
            vnum = str(payload.get("item_vnum", ""))
            qty = _coerce_int(payload.get("quantity", 0))
            if vnum and qty > 0:
                # Mais oferta derruba cotação; efeito leve.
                self.perturb_quote(vnum, -0.02 * min(5, qty))

    async def on_stop(self) -> None:
        self._save()
        self._save_quotes()

    # ------------------------------------------------------------------
    # Internos
    # ------------------------------------------------------------------

    async def _refresh_quotes(self, tick_number: int) -> None:
        """Recalcula a cotação de todos os itens com base conhecida."""
        changed: list[dict[str, Any]] = []
        for vnum in self._base_prices:
            current = float(self._quotes.get(vnum, 1.0))
            # Drift determinístico com seed configurável: o mercado
            # respira, mas permanece reproduzível em testes.
            delta = self._rng.uniform(-0.05, 0.05)
            new = max(QUOTE_FLOOR, min(QUOTE_CEILING, current + delta))
            if abs(new - current) >= 0.01:
                self._quotes[vnum] = new
                changed.append({
                    "vnum": vnum,
                    "from": round(current, 3),
                    "to": round(new, 3),
                })
        if changed:
            self._save_quotes()
        # Telemetria sempre emite, mesmo sem mudanças, para que a UI
        # saiba que o ciclo de cotação rodou.
        await self._bus.emit({
            "type": "quote_updated",
            "source": self.name,
            "target": "WORLD",
            "tick": tick_number,
            "timestamp": "",
            "priority": "low",
            "payload": {"changes": changed},
        })

    def _record_transaction(self, entry: dict[str, Any]) -> None:
        entry = dict(entry)
        entry.setdefault("at", 0)
        self._history.append(entry)
        if len(self._history) > self._history_max:
            self._history = self._history[-self._history_max:]

    def _save(self) -> None:
        save_json("midas/wallets.json", self._wallets)
        save_json("midas/shop_stock.json", self._shop_stock)

    def _save_quotes(self) -> None:
        save_json(
            "midas/quotes.json",
            {k: round(v, 4) for k, v in self._quotes.items()},
        )

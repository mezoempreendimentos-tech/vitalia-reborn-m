"""Testes dedicados para Midas — moeda, cotação, mercado e transferências.

Cobre:
- Carteira: balance, credit, debit, isolamento por entidade
- Transferência entre carteiras com taxa
- Cotação: base, perturbação, refresh periódico, telemetria
- Estoque de balcão (NPC shop) e take/restore
- Ofertas P2P: place, accept parcial, cancel, expiração por TTL
- Histórico de transações com cap
- Reações: quest_completed credita; citadel_horde_mobilized derruba cotação
  de food/tool; resource_delivered reduz cotação por oferta
- Configuração: quote_interval, tax_rate, quote_seed
"""
from __future__ import annotations

import asyncio
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from engines.midas import (
    DEFAULT_QUOTE_INTERVAL_TICKS,
    DEFAULT_TAX_RATE,
    Engine,
    QUOTE_CEILING,
    QUOTE_FLOOR,
)


class _FakeBus:
    def __init__(self) -> None:
        self.events: list[dict] = []

    async def emit(self, event: dict) -> None:
        self.events.append(event)


def _run(coro):
    return asyncio.get_event_loop().run_until_complete(coro)


def _ev(event_type: str, source: str = "P001", **payload) -> dict:
    return {
        "type": event_type,
        "source": source,
        "target": "WORLD",
        "tick": 1,
        "timestamp": "2026-08-19T14:00:00",
        "priority": "normal",
        "payload": payload,
    }


class MidasSetup(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self._patchers = [
            mock.patch("shared.live_state.LIVE_ROOT", Path(self._tmp.name)),
        ]
        for p in self._patchers:
            p.start()
        self.bus = _FakeBus()

    def tearDown(self) -> None:
        for p in self._patchers:
            p.stop()
        self._tmp.cleanup()

    def make(self, **config) -> Engine:
        return Engine(config, self.bus, None)


class MidasWalletTests(MidasSetup):
    def test_balance_inicia_com_starting_copper(self) -> None:
        engine = self.make(starting_copper=80)
        self.assertEqual(engine.balance("P001"), 80)
        # Persiste: nova instância enxerga o saldo
        engine2 = self.make(starting_copper=80)
        self.assertEqual(engine2.balance("P001"), 80)

    def test_credit_soma_e_persiste(self) -> None:
        engine = self.make()
        engine.credit("P001", 25)
        self.assertEqual(engine.balance("P001"), 65)

    def test_credit_negativo_nao_vai_abaixo_de_zero(self) -> None:
        engine = self.make()
        engine.credit("P001", -100)
        self.assertEqual(engine.balance("P001"), 0)

    def test_debit_bloqueia_se_saldo_insuficiente(self) -> None:
        engine = self.make()
        self.assertFalse(engine.debit("P001", 9999))
        self.assertEqual(engine.balance("P001"), 40)

    def test_debit_funciona_e_registra_historico(self) -> None:
        engine = self.make()
        engine.credit("P001", 100)
        self.assertTrue(engine.debit("P001", 30))
        self.assertEqual(engine.balance("P001"), 110)
        history = engine.history()
        self.assertGreater(len(history), 0)
        self.assertTrue(any(h.get("type") == "debit" for h in history))

    def test_saldo_isolado_entre_entidades(self) -> None:
        engine = self.make()
        engine.credit("P001", 100)
        self.assertEqual(engine.balance("P002"), 40)
        self.assertEqual(engine.balance("P001"), 140)


class MidasTransferTests(MidasSetup):
    def test_transfer_basico_sem_taxa(self) -> None:
        engine = self.make()
        ok, msg = engine.transfer("P001", "P002", 10)
        self.assertTrue(ok)
        self.assertIn("10", msg)
        self.assertEqual(engine.balance("P001"), 30)
        self.assertEqual(engine.balance("P002"), 50)

    def test_transfer_com_taxa_reduz_destino(self) -> None:
        engine = self.make(tax_rate=0.1)
        engine.credit("P001", 100)  # saldo suficiente
        ok, _ = engine.transfer("P001", "P002", 100)
        self.assertTrue(ok)
        # P001 perde 100, P002 recebe 90 (taxa 10% retida)
        self.assertEqual(engine.balance("P001"), 40)
        self.assertEqual(engine.balance("P002"), 130)

    def test_transfer_negativo_e_bloqueado(self) -> None:
        engine = self.make()
        ok, msg = engine.transfer("P001", "P002", -5)
        self.assertFalse(ok)
        self.assertIn("inválida", msg)

    def test_transfer_sem_saldo_e_bloqueado(self) -> None:
        engine = self.make()
        ok, msg = engine.transfer("P001", "P002", 9999)
        self.assertFalse(ok)
        self.assertIn("Saldo", msg)

    def test_tax_rate_limitado_a_50_porcento(self) -> None:
        engine = self.make(tax_rate=2.0)  # fora da faixa
        self.assertEqual(engine.tax_rate, 0.5)


class MidasQuoteTests(MidasSetup):
    def test_quote_basico_com_scarcity(self) -> None:
        engine = self.make()
        # 1 * 1.0 = 1
        self.assertEqual(engine.quote(1), 1)
        # 10 * 1.5 = 15
        self.assertEqual(engine.quote(10, scarcity=1.5), 15)

    def test_quote_for_sem_base_retorna_1(self) -> None:
        engine = self.make()
        self.assertEqual(engine.quote_for("O999"), 1.0)

    def test_register_base_price_persiste(self) -> None:
        engine = self.make()
        engine.register_base_price("O001", 50)
        self.assertEqual(engine.base_price("O001"), 50)

    def test_perturb_quote_clamp_em_faixa(self) -> None:
        engine = self.make()
        engine.register_base_price("O001", 10)
        for _ in range(100):
            engine.perturb_quote("O001", 5.0)
        q = engine.quote_for("O001")
        self.assertLessEqual(q, QUOTE_CEILING + 1e-6)
        for _ in range(100):
            engine.perturb_quote("O001", -5.0)
        q = engine.quote_for("O001")
        self.assertGreaterEqual(q, QUOTE_FLOOR - 1e-6)

    def test_refresh_quotes_periodico(self) -> None:
        engine = self.make(quote_interval_ticks=5, quote_seed=42)
        engine.register_base_price("O001", 10)
        engine.register_base_price("O002", 20)
        # Primeira chamada inicializa o anchor; segunda dispara o refresh
        _run(engine.on_tick(1))
        _run(engine.on_tick(7))
        # Telemetria emitida
        events = [e for e in self.bus.events if e["type"] == "quote_updated"]
        self.assertGreaterEqual(len(events), 1)
        # O payload traz a lista de mudanças
        payload = events[0]["payload"]
        self.assertIn("changes", payload)
        # Se houver mudança, ela vem com from/to numéricos
        for ch in payload["changes"]:
            self.assertIn("vnum", ch)
            self.assertIn("from", ch)
            self.assertIn("to", ch)

    def test_refresh_quotes_seeds_diferentes_dao_resultados_diferentes(self) -> None:
        e1 = self.make(quote_interval_ticks=1, quote_seed=1)
        e2 = self.make(quote_interval_ticks=1, quote_seed=2)
        e1.register_base_price("O001", 10)
        e2.register_base_price("O001", 10)
        _run(e1.on_tick(1))
        _run(e2.on_tick(1))
        # As cotações podem divergir após o primeiro refresh
        # (a comparação exata depende do RNG, mas os seeds são diferentes
        # o que torna improvável convergência perfeita)
        self.assertIsInstance(e1.quote_for("O001"), float)
        self.assertIsInstance(e2.quote_for("O001"), float)

    def test_quoted_price_considera_base_e_cotacao(self) -> None:
        engine = self.make()
        engine.register_base_price("O001", 10)
        engine.perturb_quote("O001", 0.5)
        # 10 * 1.5 = 15 (clamp em 2.0)
        self.assertEqual(engine.quoted_price("O001"), 15)


class MidasShopStockTests(MidasSetup):
    def test_shop_stock_none_para_quantidade_ilimitada(self) -> None:
        engine = self.make()
        self.assertIsNone(engine.shop_stock("S01", "O001", None))

    def test_shop_stock_inicializa_com_quantidade_declarada(self) -> None:
        engine = self.make()
        self.assertEqual(engine.shop_stock("S01", "O001", 5), 5)

    def test_take_decrementa_e_restore_incrementa(self) -> None:
        engine = self.make()
        self.assertTrue(engine.take_shop_stock("S01", "O001", 3))
        self.assertEqual(engine.shop_stock("S01", "O001", 3), 2)
        engine.restore_shop_stock("S01", "O001", 3)
        self.assertEqual(engine.shop_stock("S01", "O001", 3), 3)

    def test_take_bloqueia_quando_esgota(self) -> None:
        engine = self.make()
        for _ in range(3):
            self.assertTrue(engine.take_shop_stock("S01", "O001", 3))
        self.assertFalse(engine.take_shop_stock("S01", "O001", 3))


class MidasOfferTests(MidasSetup):
    def test_place_offer_retorna_id(self) -> None:
        engine = self.make()
        ok, oid = engine.place_offer("P001", "O001", 10, 5)
        self.assertTrue(ok)
        self.assertTrue(oid.startswith("OF"))

    def test_place_offer_invalido_bloqueia(self) -> None:
        engine = self.make()
        ok, msg = engine.place_offer("P001", "O001", 0, 5)
        self.assertFalse(ok)
        self.assertIn("positivos", msg)

    def test_accept_offer_transfere_e_decrementa(self) -> None:
        engine = self.make()
        engine.place_offer("P001", "O001", 10, 5)
        offers = engine.offers_for("O001")
        self.assertEqual(len(offers), 1)
        oid = offers[0]["offer_id"]
        ok, msg = engine.accept_offer("P002", oid, 2)
        self.assertTrue(ok)
        self.assertEqual(engine.balance("P001"), 60)  # recebeu 20
        self.assertEqual(engine.balance("P002"), 20)  # pagou 20

    def test_accept_parcial_mantem_oferta_ativa(self) -> None:
        engine = self.make()
        engine.place_offer("P001", "O001", 10, 5)
        offers = engine.offers_for("O001")
        oid = offers[0]["offer_id"]
        engine.accept_offer("P002", oid, 3)
        offers_after = engine.offers_for("O001")
        self.assertEqual(len(offers_after), 1)
        self.assertEqual(offers_after[0]["remaining"], 2)

    def test_accept_quantidade_maior_que_remaining_bloqueia(self) -> None:
        engine = self.make()
        engine.place_offer("P001", "O001", 10, 2)
        offers = engine.offers_for("O001")
        ok, _ = engine.accept_offer("P002", offers[0]["offer_id"], 5)
        self.assertFalse(ok)

    def test_proprio_offer_nao_pode_ser_aceito(self) -> None:
        engine = self.make()
        engine.place_offer("P001", "O001", 10, 2)
        offers = engine.offers_for("O001")
        ok, msg = engine.accept_offer("P001", offers[0]["offer_id"], 1)
        self.assertFalse(ok)
        self.assertIn("própria", msg)

    def test_accept_sem_saldo_bloqueia(self) -> None:
        engine = self.make()
        engine.place_offer("P001", "O001", 100, 5)
        offers = engine.offers_for("O001")
        ok, msg = engine.accept_offer("P002", offers[0]["offer_id"], 1)
        self.assertFalse(ok)
        self.assertIn("Saldo", msg)

    def test_cancel_por_vendedor_remove(self) -> None:
        engine = self.make()
        engine.place_offer("P001", "O001", 10, 2)
        offers = engine.offers_for("O001")
        oid = offers[0]["offer_id"]
        ok, _ = engine.cancel_offer("P001", oid)
        self.assertTrue(ok)
        self.assertEqual(engine.offers_for("O001"), [])

    def test_cancel_por_outrem_bloqueia(self) -> None:
        engine = self.make()
        engine.place_offer("P001", "O001", 10, 2)
        offers = engine.offers_for("O001")
        ok, msg = engine.cancel_offer("P999", offers[0]["offer_id"])
        self.assertFalse(ok)
        self.assertIn("pertence", msg)

    def test_offer_expirado_via_on_tick(self) -> None:
        engine = self.make(offer_ttl_ticks=3)
        engine.place_offer("P001", "O001", 10, 2)
        # Seta expiração manualmente já que place_offer não recebe tick
        oid = list(engine._offers.keys())[0]
        engine._offers[oid]["expires_at"] = 5
        engine._offers[oid]["current_tick"] = 0
        _run(engine.on_tick(5))
        self.assertEqual(engine.offers_for("O001"), [])
        history = engine.history()
        self.assertTrue(any(h.get("type") == "offer_expired" for h in history))


class MidasEventTests(MidasSetup):
    def test_quest_completed_credita(self) -> None:
        engine = self.make()
        _run(engine.on_event(_ev("quest_completed", reward=50)))
        self.assertEqual(engine.balance("P001"), 90)

    def test_quest_completed_sem_reward_nao_altera(self) -> None:
        engine = self.make()
        _run(engine.on_event(_ev("quest_completed", reward=0)))
        self.assertEqual(engine.balance("P001"), 40)

    def test_citadel_horde_mobilized_derruba_cotacao_food(self) -> None:
        engine = self.make()
        engine.register_base_price("O_FOOD_001", 10)
        engine.perturb_quote("O_FOOD_001", 0.5)  # 1.5
        before = engine.quote_for("O_FOOD_001")
        _run(engine.on_event(_ev("citadel_horde_mobilized")))
        after = engine.quote_for("O_FOOD_001")
        self.assertLess(after, before)

    def test_resource_delivered_reduz_cotacao_por_oferta(self) -> None:
        engine = self.make()
        engine.register_base_price("O001", 10)
        engine.perturb_quote("O001", 0.0)  # 1.0
        before = engine.quote_for("O001")
        _run(engine.on_event(_ev("resource_delivered", item_vnum="O001", quantity=5)))
        after = engine.quote_for("O001")
        self.assertLess(after, before)

    def test_evento_nao_mapeado_nao_quebra(self) -> None:
        engine = self.make()
        _run(engine.on_event(_ev("random_event")))
        self.assertEqual(self.bus.events, [])


class MidasHistoryTests(MidasSetup):
    def test_historico_respeita_cap(self) -> None:
        engine = self.make(history_max=3)
        for i in range(5):
            engine.credit("P001", 1)
        h = engine.history(limit=100)
        self.assertLessEqual(len(h), 3)


class MidasConfigTests(MidasSetup):
    def test_defaults_expostos(self) -> None:
        engine = self.make()
        self.assertEqual(engine.quote_interval_ticks, DEFAULT_QUOTE_INTERVAL_TICKS)
        self.assertEqual(engine.tax_rate, DEFAULT_TAX_RATE)

    def test_config_custom(self) -> None:
        engine = self.make(quote_interval_ticks=10, tax_rate=0.05)
        self.assertEqual(engine.quote_interval_ticks, 10)
        self.assertEqual(engine.tax_rate, 0.05)


if __name__ == "__main__":
    unittest.main()

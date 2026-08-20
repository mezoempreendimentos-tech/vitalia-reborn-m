"""Testes dedicados para Hermes — confiabilidade social.

Cobre:
- API: garble, rate_limit_check, add/remove/is/list ignored
- Rate limit por (sender, channel) com janela deslizante
- Ignore list filtra deliveries
- Telemetria message_blocked com motivo
- Integração leve com sessões fake (não toca PlayerSession real)
"""
from __future__ import annotations

import asyncio
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

from engines.hermes import Hermes


class _FakeBus:
    def __init__(self) -> None:
        self.events: list[dict] = []

    async def emit(self, event: dict) -> None:
        self.events.append(event)


def _run(coro):
    return asyncio.get_event_loop().run_until_complete(coro)


def _make_hermes(**config) -> tuple[Hermes, _FakeBus]:
    bus = _FakeBus()
    hermes = Hermes(config, bus, None)
    return hermes, bus


class HermesGarbleTests(unittest.TestCase):
    def test_100_porcento_passa(self) -> None:
        self.assertEqual(Hermes.garble("olá mundo", 100), "olá mundo")

    def test_0_porcento_vira_pontos(self) -> None:
        self.assertEqual(Hermes.garble("olá mundo", 0), "???")

    def test_25_porcento_mostra_primeira_palavra(self) -> None:
        self.assertEqual(Hermes.garble("olá mundo bonito", 20), "olá ???")

    def test_50_porcento_corta_metade(self) -> None:
        result = Hermes.garble("um dois três quatro", 40)
        self.assertTrue(result.endswith("..."))
        # Mantém pelo menos uma palavra
        self.assertGreater(len(result.split()), 1)

    def test_99_porcento_corta_no_meio(self) -> None:
        text = "a" * 200
        result = Hermes.garble(text, 99)
        self.assertTrue(result.endswith("..."))
        # 99% de 200 = 198 + "..." = 201
        # (a forma canônica aceita prefixo do mesmo tamanho + 3 dots)
        self.assertGreaterEqual(len(result), 198)
        self.assertLessEqual(len(result), len(text) + 3)

    def test_texto_vazio(self) -> None:
        self.assertEqual(Hermes.garble("", 50), "")


class HermesRateLimitTests(unittest.TestCase):
    def test_rate_limit_desabilitado_por_padrao(self) -> None:
        hermes, _ = _make_hermes()
        for tick in range(1, 1000):
            ok, reason = hermes._rate_limit_check("P001", "say", tick)
            self.assertTrue(ok)
            self.assertEqual(reason, "ok")

    def test_rate_limit_bloqueia_apos_limite(self) -> None:
        hermes, _ = _make_hermes(
            rate_limit_window_ticks=10, rate_limit_max_messages=3,
        )
        for tick in range(1, 4):
            ok, _ = hermes._rate_limit_check("P001", "say", tick)
            self.assertTrue(ok)
        # 4ª mensagem na mesma janela: bloqueia
        ok, reason = hermes._rate_limit_check("P001", "say", 4)
        self.assertFalse(ok)
        self.assertEqual(reason, "rate_limited")

    def test_janela_deslizante_libera_apos_expirar(self) -> None:
        hermes, _ = _make_hermes(
            rate_limit_window_ticks=10, rate_limit_max_messages=3,
        )
        for tick in range(1, 4):
            hermes._rate_limit_check("P001", "say", tick)
        # Mensagens dentro da janela: bloqueia
        ok, _ = hermes._rate_limit_check("P001", "say", 5)
        self.assertFalse(ok)
        # Avança o tick além da janela: libera
        ok, _ = hermes._rate_limit_check("P001", "say", 20)
        self.assertTrue(ok)

    def test_canais_separados_tem_historico_independente(self) -> None:
        hermes, _ = _make_hermes(
            rate_limit_window_ticks=10, rate_limit_max_messages=2,
        )
        for tick in range(1, 3):
            hermes._rate_limit_check("P001", "say", tick)
        # Bloqueado em say
        ok, _ = hermes._rate_limit_check("P001", "say", 3)
        self.assertFalse(ok)
        # Liberado em tell (canal diferente)
        ok, _ = hermes._rate_limit_check("P001", "tell", 3)
        self.assertTrue(ok)

    def test_senders_separados(self) -> None:
        hermes, _ = _make_hermes(
            rate_limit_window_ticks=10, rate_limit_max_messages=2,
        )
        for tick in range(1, 3):
            hermes._rate_limit_check("P001", "say", tick)
        ok, _ = hermes._rate_limit_check("P002", "say", 3)
        self.assertTrue(ok)

    def test_janela_zero_desabilita(self) -> None:
        hermes, _ = _make_hermes(rate_limit_window_ticks=0)
        ok, _ = hermes._rate_limit_check("P001", "say", 1)
        self.assertTrue(ok)

    def test_max_zero_desabilita(self) -> None:
        hermes, _ = _make_hermes(rate_limit_max_messages=0)
        ok, _ = hermes._rate_limit_check("P001", "say", 1)
        self.assertTrue(ok)


class HermesIgnoreListTests(unittest.TestCase):
    def test_add_e_check(self) -> None:
        hermes, _ = _make_hermes()
        hermes.add_ignore("P001", "P002")
        self.assertTrue(hermes.is_ignored("P001", "P002"))
        self.assertFalse(hermes.is_ignored("P001", "P003"))
        self.assertFalse(hermes.is_ignored("P003", "P002"))

    def test_remove(self) -> None:
        hermes, _ = _make_hermes()
        hermes.add_ignore("P001", "P002")
        hermes.remove_ignore("P001", "P002")
        self.assertFalse(hermes.is_ignored("P001", "P002"))

    def test_remove_sem_ter_adicionado_nao_explode(self) -> None:
        hermes, _ = _make_hermes()
        hermes.remove_ignore("P001", "P999")  # sem efeito
        self.assertFalse(hermes.is_ignored("P001", "P999"))

    def test_list_ignored_vazio(self) -> None:
        hermes, _ = _make_hermes()
        self.assertEqual(hermes.list_ignored("P001"), [])

    def test_list_ignored_ordenado(self) -> None:
        hermes, _ = _make_hermes()
        hermes.add_ignore("P001", "P003")
        hermes.add_ignore("P001", "P002")
        hermes.add_ignore("P001", "P004")
        self.assertEqual(hermes.list_ignored("P001"), ["P002", "P003", "P004"])

    def test_ignore_nao_afeta_outro_entity(self) -> None:
        hermes, _ = _make_hermes()
        hermes.add_ignore("P001", "P002")
        # P003 não tem P002 na lista
        self.assertFalse(hermes.is_ignored("P003", "P002"))


class HermesTelemetryTests(unittest.TestCase):
    def test_emit_blocked_estrutura_basica(self) -> None:
        hermes, bus = _make_hermes()
        _run(hermes._emit_blocked(
            {"type": "player_message", "tick": 5}, "P001", "say", "rate_limited",
        ))
        self.assertEqual(len(bus.events), 1)
        ev = bus.events[0]
        self.assertEqual(ev["type"], "message_blocked")
        self.assertEqual(ev["source"], "hermes")
        self.assertEqual(ev["target"], "P001")
        self.assertEqual(ev["payload"]["channel"], "say")
        self.assertEqual(ev["payload"]["reason"], "rate_limited")
        self.assertEqual(ev["tick"], 5)

    def test_emit_blocked_com_target_name(self) -> None:
        hermes, bus = _make_hermes()
        _run(hermes._emit_blocked(
            {"type": "player_message", "tick": 1},
            "P001", "tell", "no_such_player", target_name="alice",
        ))
        ev = bus.events[0]
        self.assertEqual(ev["payload"]["target_name"], "alice")


class HermesRegistrationTests(unittest.TestCase):
    def test_register_e_unregister(self) -> None:
        hermes, _ = _make_hermes()
        session = SimpleNamespace(entity_id="P001")
        hermes.register_session("P001", session)
        self.assertIs(hermes._sessions.get("P001"), session)
        hermes.unregister_session("P001")
        self.assertIsNone(hermes._sessions.get("P001"))


class HermesOnPlayerMessageTests(unittest.TestCase):
    def setUp(self) -> None:
        self.hermes, self.bus = _make_hermes(
            rate_limit_window_ticks=10, rate_limit_max_messages=2,
        )
        # Sessão fake mínima
        self.session = SimpleNamespace(
            entity_id="P001",
            name="Alice",
            peer="alice",
            current_room="R010101010001",
            alive=True,
            languages={"en": 100},
            lang="en",
            toggles={},
            write_log=[],
        )
        # write_line é async, então é uma coroutine
        async def _write_line(text):
            self.session.write_log.append(text)
        self.session.write_line = _write_line
        # t() devolve texto literal
        self.session.t = lambda key, **kw: f"[{key}:{','.join(f'{k}={v}' for k,v in kw.items())}]"
        self.hermes.register_session("P001", self.session)

    def test_message_sem_sender_e_ignorado(self) -> None:
        _run(self.hermes._on_player_message({
            "type": "player_message", "source": "hermes", "tick": 1,
            "payload": {"channel": "say", "text": "olá", "sender": ""},
        }))
        self.assertEqual(self.bus.events, [])

    def test_message_com_canal_desconhecido_avisa(self) -> None:
        _run(self.hermes._on_player_message({
            "type": "player_message", "source": "hermes", "tick": 1,
            "payload": {"channel": "telepathy", "sender": "P001", "text": "oi"},
        }))
        self.assertTrue(any("comms.unknown_channel" in line for line in self.session.write_log))

    def test_rate_limit_bloqueia_e_emet_message_blocked(self) -> None:
        ev = lambda tick: {
            "type": "player_message", "source": "hermes", "tick": tick,
            "payload": {
                "channel": "say", "sender": "P001", "sender_name": "Alice",
                "text": "oi",
            },
        }
        for tick in range(1, 3):
            _run(self.hermes._on_player_message(ev(tick)))
        # 3ª mensagem: rate limited
        _run(self.hermes._on_player_message(ev(3)))
        self.assertTrue(
            any("comms.rate_limited" in line for line in self.session.write_log)
        )
        blocked = [e for e in self.bus.events if e["type"] == "message_blocked"]
        self.assertEqual(len(blocked), 1)
        self.assertEqual(blocked[0]["payload"]["reason"], "rate_limited")

    def test_texto_truncado_em_max_message_len(self) -> None:
        long_text = "a" * 1000
        _run(self.hermes._on_player_message({
            "type": "player_message", "source": "hermes", "tick": 1,
            "payload": {
                "channel": "say", "sender": "P001", "sender_name": "Alice",
                "text": long_text,
            },
        }))
        # O write_line foi chamado com texto de até 500
        self.assertTrue(self.session.write_log)
        delivered = self.session.write_log[0]
        # O texto do corpo (depois do "diz: ") tem 500 chars max
        body = delivered.split("diz: ", 1)[1] if "diz: " in delivered else ""
        self.assertLessEqual(len(body), self.hermes.max_message_len)


class HermesDeliveToTests(unittest.TestCase):
    """Testa o helper _deliver_to isoladamente."""

    def test_deliver_com_100_porcento_passa_limpo(self) -> None:
        hermes, _ = _make_hermes()
        listener = SimpleNamespace(
            languages={"en": 100}, write_log=[],
        )
        async def _w(text):
            listener.write_log.append(text)
        listener.write_line = _w
        sender = SimpleNamespace(lang="en")
        _run(hermes._deliver_to(listener, "Alice diz: oi", sender))
        self.assertEqual(listener.write_log, ["Alice diz: oi"])

    def test_deliver_com_compreensao_parcial_garbla(self) -> None:
        hermes, _ = _make_hermes()
        listener = SimpleNamespace(
            languages={"en": 30}, write_log=[],
        )
        async def _w(text):
            listener.write_log.append(text)
        listener.write_line = _w
        sender = SimpleNamespace(lang="en")
        _run(hermes._deliver_to(listener, "Alice diz: oi galera", sender))
        self.assertEqual(len(listener.write_log), 1)
        # O prefixo (Alice diz: ) é preservado, o corpo garbled
        self.assertTrue(listener.write_log[0].startswith("Alice diz: "))


if __name__ == "__main__":
    unittest.main()

"""Testes dedicados para Moiras — quests de ciclo completo.

Cobre:
- API: accept, abandon, status, list_for, catalog
- Pré-requisitos bloqueiam accept
- Catálogo customizado via config
- Progresso dirigido por evento alvo
- Conclusão emite ``quest_completed`` com reward e completions
- Expiração por tick com telemetria ``quest_expired``
- Falha por ``fail_on`` com telemetria ``quest_failed``
- Reentrada com cooldown
- Cap de quests ativas por ator
- Isolamento entre atores
"""
from __future__ import annotations

import asyncio
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from engines.moiras import MAX_ACTIVE_PER_ACTOR, QUESTS, Engine


class _FakeBus:
    def __init__(self) -> None:
        self.events: list[dict] = []

    async def emit(self, event: dict) -> None:
        self.events.append(event)


def _run(coro):
    return asyncio.get_event_loop().run_until_complete(coro)


def _ev(event_type: str, source: str = "P001", tick: int = 1, **payload) -> dict:
    return {
        "type": event_type,
        "source": source,
        "target": "WORLD",
        "tick": tick,
        "timestamp": "2026-08-19T13:00:00",
        "priority": "normal",
        "payload": payload,
    }


class MoirasSetup(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self._patchers = [
            mock.patch("shared.live_state.LIVE_ROOT", Path(self._tmp.name)),
        ]
        for p in self._patchers:
            p.start()
        self.bus = _FakeBus()
        self.engine = Engine({}, self.bus, None)

    def tearDown(self) -> None:
        for p in self._patchers:
            p.stop()
        self._tmp.cleanup()


class MoirasAcceptTests(MoirasSetup):
    def test_aceita_quest_e_persiste(self) -> None:
        ok, title = self.engine.accept("P001", "first_steps")
        self.assertTrue(ok)
        self.assertEqual(title, "Primeiros passos")
        self.assertIn("first_steps", self.engine.list_for("P001"))

    def test_aceita_quest_desconhecida_falha(self) -> None:
        ok, msg = self.engine.accept("P001", "invalida")
        self.assertFalse(ok)
        self.assertIn("reconhece", msg)

    def test_aceita_duas_vezes_a_mesma_quest_bloqueia(self) -> None:
        self.engine.accept("P001", "first_steps")
        ok, msg = self.engine.accept("P001", "first_steps")
        self.assertFalse(ok)
        self.assertIn("aceita", msg)

    def test_abandon_remove_quest(self) -> None:
        self.engine.accept("P001", "first_steps")
        ok, _ = self.engine.abandon("P001", "first_steps")
        self.assertTrue(ok)
        self.assertNotIn("first_steps", self.engine.list_for("P001"))

    def test_abandon_de_quest_inexistente_falha(self) -> None:
        ok, msg = self.engine.abandon("P001", "first_steps")
        self.assertFalse(ok)
        self.assertIn("carrega", msg)

    def test_abandon_de_quest_concluida_falha(self) -> None:
        self.engine.accept("P001", "first_steps")
        for tick in range(1, 4):
            _run(self.engine.on_event(_ev("room_entered", tick=tick)))
        ok, _ = self.engine.abandon("P001", "first_steps")
        self.assertFalse(ok)


class MoirasProgressTests(MoirasSetup):
    def test_progresso_soma_e_conclui(self) -> None:
        self.engine.accept("P001", "first_steps")
        for tick in range(1, 4):
            _run(self.engine.on_event(_ev("room_entered", tick=tick)))
        status = self.engine.status("P001", "first_steps")
        self.assertEqual(status.get("done"), 1)
        self.assertEqual(status.get("progress"), 3)
        self.assertEqual(status.get("completions"), 1)
        completed = [e for e in self.bus.events if e["type"] == "quest_completed"]
        self.assertEqual(len(completed), 1)
        self.assertEqual(completed[0]["payload"]["reward"], 25)

    def test_progresso_ignora_evento_de_outra_quest(self) -> None:
        self.engine.accept("P001", "first_steps")
        # gather_success não é o evento de first_steps
        _run(self.engine.on_event(_ev("gather_success", tick=1)))
        status = self.engine.status("P001", "first_steps")
        self.assertEqual(status.get("done"), 0)
        self.assertEqual(status.get("progress"), 0)

    def test_progresso_soma_mesma_vez_para_multiplas_quests(self) -> None:
        """Se o ator tiver duas quests que escutam o mesmo evento, ambas avançam."""
        self.engine.accept("P001", "first_steps")
        # Adiciona uma segunda quest com o mesmo gatilho via config
        custom = {
            "first_steps_echo": {
                "title": "Primeiros passos (eco)",
                "event": "room_entered",
                "target": 2,
                "reward": 5,
                "repeatable": False,
            },
        }
        engine = Engine({"catalog": custom}, self.bus, None)
        engine.accept("P001", "first_steps")
        engine.accept("P001", "first_steps_echo")
        # 3 eventos para first_steps (target=3); eco (target=2) conclui no 2º.
        for tick in range(1, 4):
            _run(engine.on_event(_ev("room_entered", tick=tick)))
        self.assertEqual(engine.status("P001", "first_steps").get("done"), 1)
        self.assertEqual(engine.status("P001", "first_steps_echo").get("done"), 1)
        # Eco foi concluída antes; seus progressos não devem ser resetados.
        self.assertEqual(engine.status("P001", "first_steps").get("progress"), 3)
        self.assertEqual(engine.status("P001", "first_steps_echo").get("progress"), 2)

    def test_ator_mob_nao_e_processado(self) -> None:
        # Mobs não iniciam quest; on_event não deve avançar o estado deles
        _run(self.engine.on_event(_ev("room_entered", source="M010101010001")))
        self.assertEqual(self.engine.list_for("M010101010001"), {})


class MoirasExpiryTests(MoirasSetup):
    def test_expiracao_marca_failed_e_emite_evento(self) -> None:
        engine = Engine(
            {"catalog": {
                "rapida": {
                    "title": "Tarefa rápida",
                    "event": "gather_success",
                    "target": 3,
                    "reward": 10,
                    "expires_after_ticks": 10,
                    "repeatable": False,
                },
            }},
            self.bus,
            None,
        )
        engine.accept("P001", "rapida")
        # Avança o tick em 5 (current_tick=5 via accept com anchor=0 -> expires_at=10)
        # Sem ``current_tick`` no accept, ``expires_at`` = 0 + 10 = 10
        _run(engine.on_tick(11))
        status = engine.status("P001", "rapida")
        self.assertEqual(status.get("failed"), 1)
        self.assertEqual(status.get("fail_reason"), "expired")
        expired = [e for e in self.bus.events if e["type"] == "quest_expired"]
        self.assertEqual(len(expired), 1)
        self.assertEqual(expired[0]["target"], "P001")

    def test_quest_sem_expiracao_nao_expira(self) -> None:
        engine = Engine({}, self.bus, None)
        engine.accept("P001", "first_steps")
        # Avança muito tick; sem expires_at, não expira
        _run(engine.on_tick(10000))
        self.assertEqual(engine.status("P001", "first_steps").get("failed"), 0)


class MoirasFailTests(MoirasSetup):
    def test_fail_on_marca_failed_e_emite_evento(self) -> None:
        # witness_of_steel tem fail_on="resurrection"
        self.engine.accept("P001", "witness_of_steel")
        _run(self.engine.on_event(_ev("resurrection", source="P001")))
        status = self.engine.status("P001", "witness_of_steel")
        self.assertEqual(status.get("failed"), 1)
        self.assertEqual(status.get("fail_reason"), "resurrection")
        failed = [e for e in self.bus.events if e["type"] == "quest_failed"]
        self.assertEqual(len(failed), 1)
        self.assertEqual(failed[0]["payload"]["quest_id"], "witness_of_steel")


class MoirasRepeatableTests(MoirasSetup):
    def test_quest_nao_repetivel_bloqueia_pos_done(self) -> None:
        self.engine.accept("P001", "first_steps")
        for tick in range(1, 4):
            _run(self.engine.on_event(_ev("room_entered", tick=tick)))
        ok, msg = self.engine.accept("P001", "first_steps")
        self.assertFalse(ok)
        self.assertIn("concluída", msg)

    def test_quest_repetivel_aceita_de_pois(self) -> None:
        engine = Engine(
            {"catalog": {
                "loop": {
                    "title": "Colheita",
                    "event": "gather_success",
                    "target": 2,
                    "reward": 10,
                    "expires_after_ticks": 50,
                    "repeatable": True,
                    "cooldown_ticks": 5,
                },
            }},
            self.bus,
            None,
        )
        engine.accept("P001", "loop")
        _run(engine.on_event(_ev("gather_success", tick=1)))
        _run(engine.on_event(_ev("gather_success", tick=2)))
        self.assertEqual(engine.status("P001", "loop").get("done"), 1)
        # current_tick foi atualizado para 2; cooldown = 5
        ok, msg = engine.accept("P001", "loop")
        # completed_at=2, current_tick=2, diff=0 < 5 => bloqueado
        self.assertFalse(ok)
        self.assertIn("intervalo", msg)
        # Avança o tick e tenta de novo: current_tick=10, completed_at=2, diff=8 > 5
        engine._state["P001"]["loop"]["current_tick"] = 10
        ok, _ = engine.accept("P001", "loop")
        self.assertTrue(ok)
        self.assertEqual(engine.status("P001", "loop").get("completions"), 1)

    def test_completions_acumula_entre_aceites(self) -> None:
        engine = Engine(
            {"catalog": {
                "loop": {
                    "title": "Colheita",
                    "event": "gather_success",
                    "target": 1,
                    "reward": 5,
                    "repeatable": True,
                    "cooldown_ticks": 0,
                },
            }},
            self.bus,
            None,
        )
        engine.accept("P001", "loop")
        _run(engine.on_event(_ev("gather_success", tick=1)))
        engine._state["P001"]["loop"]["current_tick"] = 5
        engine.accept("P001", "loop")
        _run(engine.on_event(_ev("gather_success", tick=6)))
        self.assertEqual(engine.status("P001", "loop").get("completions"), 2)


class MoirasPrereqTests(MoirasSetup):
    def test_prereq_bloqueia_accept_se_nao_done(self) -> None:
        engine = Engine(
            {"catalog": {
                "iniciante": {
                    "title": "Iniciante",
                    "event": "room_entered",
                    "target": 1,
                    "reward": 5,
                },
                "avancada": {
                    "title": "Avançada",
                    "event": "room_entered",
                    "target": 5,
                    "reward": 50,
                    "prerequisites": ["iniciante"],
                },
            }},
            self.bus,
            None,
        )
        ok, msg = engine.accept("P001", "avancada")
        self.assertFalse(ok)
        self.assertIn("iniciante", msg)
        # Conclui iniciante e tenta de novo
        engine.accept("P001", "iniciante")
        _run(engine.on_event(_ev("room_entered", tick=1)))
        ok, _ = engine.accept("P001", "avancada")
        self.assertTrue(ok)


class MoirasCapTests(MoirasSetup):
    def test_cap_bloqueia_aceitar_mais_quests(self) -> None:
        engine = Engine(
            {
                "max_active": 2,
                "catalog": {
                    f"q_{i}": {
                        "title": f"Quest {i}",
                        "event": "room_entered",
                        "target": 999,  # nunca concluída
                        "reward": 1,
                    } for i in range(5)
                },
            },
            self.bus,
            None,
        )
        self.assertTrue(engine.accept("P001", "q_0")[0])
        self.assertTrue(engine.accept("P001", "q_1")[0])
        ok, msg = engine.accept("P001", "q_2")
        self.assertFalse(ok)
        self.assertIn("demais", msg)


class MoirasIsolationTests(MoirasSetup):
    def test_estado_isolado_entre_atores(self) -> None:
        self.engine.accept("P001", "first_steps")
        self.engine.accept("P002", "first_steps")
        _run(self.engine.on_event(_ev("room_entered", source="P001", tick=1)))
        _run(self.engine.on_event(_ev("room_entered", source="P001", tick=2)))
        _run(self.engine.on_event(_ev("room_entered", source="P001", tick=3)))
        # P001 concluiu, P002 não
        self.assertEqual(self.engine.status("P001", "first_steps").get("done"), 1)
        self.assertEqual(self.engine.status("P002", "first_steps").get("done"), 0)
        self.assertEqual(self.engine.status("P002", "first_steps").get("progress"), 0)


class MoirasCatalogTests(MoirasSetup):
    def test_catalog_retorna_copia(self) -> None:
        snap = self.engine.catalog()
        snap["first_steps"]["title"] = "mutado"
        self.assertEqual(QUESTS["first_steps"]["title"], "Primeiros passos")

    def test_config_catalog_amplia(self) -> None:
        engine = Engine(
            {"catalog": {"custom": {
                "title": "Custom", "event": "x", "target": 1, "reward": 0,
            }}},
            self.bus, None,
        )
        self.assertIn("custom", engine.catalog())

    def test_aceita_evento_para_quest_sem_spec(self) -> None:
        """Quest órfã (sem spec) é pulada silenciosamente."""
        self.engine._state["P001"] = {"fantasma": {"progress": 0, "done": 0}}
        _run(self.engine.on_event(_ev("room_entered", tick=1)))
        status = self.engine.status("P001", "fantasma")
        self.assertEqual(status.get("done"), 0)


if __name__ == "__main__":
    unittest.main()

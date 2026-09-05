"""Testes dedicados para Týr — reputação reativa e vínculo com facções.

Cobre:
- API de pledge e standings com isolamento por entidade
- Regras declarativas: friendly fire, zone owner, citadel
- Cap diário por facção e global
- Emissão de ``reputation_changed`` no barramento
- Configuração sobrescreve caps sem reinstalar o motor
"""
from __future__ import annotations

import asyncio
import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

from engines.tyr import (
    DAILY_CAP_GLOBAL,
    DAILY_CAP_PER_FACTION,
    ENEMY_FACTIONS,
    FACTIONS,
    REPUTATION_RULES,
    Engine,
    _ally_of_faction_from_event,
    _zone_owner_for_room,
)


class _FakeBus:
    def __init__(self) -> None:
        self.events: list[dict] = []

    async def emit(self, event: dict) -> None:
        self.events.append(event)


class _FakeTagStore:
    def __init__(self) -> None:
        self._data: dict[str, dict[str, str]] = {}

    def set(self, scope: str, key: str, value: str) -> None:
        self._data.setdefault(scope, {})[key] = value

    def get(self, scope: str, key: str, default: str = "") -> str:
        return self._data.get(scope, {}).get(key, default)

    def entities(self) -> list[str]:
        return list({entity for entities in self._data.values() for entity in entities})


def _run(coro):  # helper para ``async def`` em testes síncronos
    # Slice 3 (2026-09-05): asyncio.run em vez de get_event_loop
    # (Python 3.12 deprecou get_event_loop, e o estado compartilhado
    # de event loop entre testes quebra quando asyncio.run é usado
    # em outro test do mesmo run).
    return asyncio.run(coro)


class TyrApiTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self._patchers = [
            mock.patch("shared.live_state.LIVE_ROOT", Path(self._tmp.name)),
        ]
        for p in self._patchers:
            p.start()
        self.bus = _FakeBus()
        self.tags = _FakeTagStore()
        self.engine = Engine({}, self.bus, self.tags)

    def tearDown(self) -> None:
        for p in self._patchers:
            p.stop()
        self._tmp.cleanup()

    def test_factoes_canonicas(self) -> None:
        self.assertEqual(FACTIONS, ("dawnwardens", "saltbound", "whispered"))
        # whispered é inimiga de ambas — sem repetir aliases implícitos
        self.assertIn("dawnwardens", ENEMY_FACTIONS["whispered"])
        self.assertIn("saltbound", ENEMY_FACTIONS["whispered"])
        # As duas facções "ordeiras" compartilham o mesmo inimigo
        self.assertEqual(ENEMY_FACTIONS["dawnwardens"], ("whispered",))
        self.assertEqual(ENEMY_FACTIONS["saltbound"], ("whispered",))

    def test_standings_isolados_por_entidade(self) -> None:
        a = self.engine.standings("P001")
        b = self.engine.standings("P002")
        a["dawnwardens"] = 25
        # Ledger de ``b`` permanece intocado
        self.assertEqual(b, {f: 0 for f in FACTIONS})

    def test_pledge_soma_e_persiste(self) -> None:
        ok, faction = self.engine.pledge("P001", "dawnwardens")
        self.assertTrue(ok)
        self.assertEqual(faction, "dawnwardens")
        self.assertEqual(self.engine.standings("P001")["dawnwardens"], 10)

    def test_pledge_rejeita_faccao_desconhecida(self) -> None:
        ok, msg = self.engine.pledge("P001", "shadow")
        self.assertFalse(ok)
        self.assertIn("desconhecida", msg)

    def test_zone_owner_resolve_district(self) -> None:
        self.assertEqual(_zone_owner_for_room("R010101010001"), "dawnwardens")
        self.assertEqual(_zone_owner_for_room("R010201010001"), "saltbound")
        self.assertEqual(_zone_owner_for_room("R010301010001"), "whispered")

    def test_zone_owner_rejeita_vnum_invalido(self) -> None:
        self.assertIsNone(_zone_owner_for_room(None))
        self.assertIsNone(_zone_owner_for_room("XYZ"))
        self.assertIsNone(_zone_owner_for_room("R"))


class TyrReactiveTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self._patchers = [
            mock.patch("shared.live_state.LIVE_ROOT", Path(self._tmp.name)),
        ]
        for p in self._patchers:
            p.start()
        self.bus = _FakeBus()
        self.tags = _FakeTagStore()
        self.engine = Engine({}, self.bus, self.tags)
        self.actor = "P001"

    def tearDown(self) -> None:
        for p in self._patchers:
            p.stop()
        self._tmp.cleanup()

    def _event(self, event_type: str, **payload) -> dict:
        return {
            "type": event_type,
            "source": self.actor,
            "target": "WORLD",
            "tick": 1,
            "timestamp": "2026-08-19T10:00:00",
            "priority": "low",
            "payload": payload,
        }

    def test_friendly_fire_penaliza_sem_afetar_inimigo(self) -> None:
        ev = self._event(
            "attack",
            target_faction="dawnwardens",
            target_tags={"dawnwardens_ally": True},
        )
        _run(self.engine.on_event(ev))
        # Penalidade total: -15. Sem cap positivo envolvido.
        self.assertEqual(self.engine.standings(self.actor)["dawnwardens"], -15)
        # Inimiga não recebe bônus colateral
        self.assertEqual(self.engine.standings(self.actor)["whispered"], 0)
        # Telemetria emitida
        events = [e for e in self.bus.events if e["type"] == "reputation_changed"]
        self.assertEqual(len(events), 1)
        self.assertEqual(events[0]["payload"]["deltas"], {"dawnwardens": -15})

    def test_attack_sem_aliado_nao_altera_reputacao(self) -> None:
        ev = self._event(
            "attack",
            target_faction="dawnwardens",
            target_tags={"dawnwardens_ally": False},
        )
        _run(self.engine.on_event(ev))
        for f in FACTIONS:
            self.assertEqual(self.engine.standings(self.actor)[f], 0)
        self.assertFalse(
            [e for e in self.bus.events if e["type"] == "reputation_changed"]
        )

    def test_morte_em_zona_protegida_penaliza(self) -> None:
        ev = self._event("death", room="R010201010007")  # distrito de Saltbound
        _run(self.engine.on_event(ev))
        self.assertEqual(self.engine.standings(self.actor)["saltbound"], -5)

    def test_room_entered_da_reputacao_por_distrito(self) -> None:
        ev = self._event("room_entered", room="R010301010099")  # whispered
        _run(self.engine.on_event(ev))
        self.assertEqual(self.engine.standings(self.actor)["whispered"], 1)

    def test_gather_success_premia_owner(self) -> None:
        ev = self._event("gather_success", room="R010101010001")
        _run(self.engine.on_event(ev))
        self.assertEqual(self.engine.standings(self.actor)["dawnwardens"], 2)

    def test_citadel_project_premia_faccao_declarada(self) -> None:
        ev = self._event("citadel_project_completed", citadel_faction="saltbound")
        _run(self.engine.on_event(ev))
        self.assertEqual(self.engine.standings(self.actor)["saltbound"], 8)

    def test_evento_desconhecido_e_ignorado(self) -> None:
        ev = self._event("unrelated_event")
        _run(self.engine.on_event(ev))
        for f in FACTIONS:
            self.assertEqual(self.engine.standings(self.actor)[f], 0)
        self.assertFalse(
            [e for e in self.bus.events if e["type"] == "reputation_changed"]
        )

    def test_atores_sao_isolados_entre_si(self) -> None:
        ev = self._event("gather_success", room="R010101010001")
        _run(self.engine.on_event(ev))
        # Outro ator no mesmo dia não deve herdar o saldo positivo
        other = "P002"
        for f in FACTIONS:
            self.assertEqual(self.engine.standings(other)[f], 0)


class TyrAntiFarmTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self._patchers = [
            mock.patch("shared.live_state.LIVE_ROOT", Path(self._tmp.name)),
        ]
        for p in self._patchers:
            p.start()
        self.bus = _FakeBus()
        self.tags = _FakeTagStore()
        # Caps reduzidos para forçar o limite em poucas interações
        self.engine = Engine(
            {"daily_cap_per_faction": 6, "daily_cap_global": 12},
            self.bus,
            self.tags,
        )
        self.actor = "P001"

    def tearDown(self) -> None:
        for p in self._patchers:
            p.stop()
        self._tmp.cleanup()

    def _ev(self, **payload) -> dict:
        return {
            "type": "gather_success",
            "source": self.actor,
            "target": "WORLD",
            "tick": 1,
            "timestamp": "2026-08-19T10:00:00",
            "priority": "low",
            "payload": payload,
        }

    def test_cap_por_faccao_bloqueia_farming(self) -> None:
        for _ in range(10):
            _run(self.engine.on_event(self._ev(room="R010101010001")))
        # Cap = 6; cada gather_success dá 2 pontos → 3 aceitos
        self.assertEqual(self.engine.standings(self.actor)["dawnwardens"], 6)

    def test_cap_global_bloqueia_antes_do_por_faccao(self) -> None:
        # Soma cap global = 12; intercalando facções esgota o global
        for _ in range(8):
            _run(self.engine.on_event(self._ev(room="R010101010001")))
            _run(self.engine.on_event(self._ev(room="R010201010001")))
        total = sum(self.engine.standings(self.actor).values())
        self.assertLessEqual(total, 12)
        # Nenhuma facção deve ter passado do cap individual
        for f in FACTIONS:
            self.assertLessEqual(self.engine.standings(self.actor)[f], 6)

    def test_penalidades_nao_consomem_cap_positivo(self) -> None:
        # Consome cap positivo primeiro
        for _ in range(4):
            _run(self.engine.on_event(self._ev(room="R010101010001")))
        self.assertEqual(self.engine.standings(self.actor)["dawnwardens"], 6)
        # Agora um friendly fire não é bloqueado pelo cap (deloc é negativo)
        _run(self.engine.on_event({
            "type": "attack",
            "source": self.actor,
            "target": "WORLD",
            "tick": 1,
            "timestamp": "2026-08-19T10:00:00",
            "priority": "low",
            "payload": {
                "target_faction": "dawnwardens",
                "target_tags": {"dawnwardens_ally": True},
            },
        }))
        # -15 sobre os 6 acumulados → -9 final
        self.assertEqual(self.engine.standings(self.actor)["dawnwardens"], -9)


class TyrConfigTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self._patchers = [
            mock.patch("shared.live_state.LIVE_ROOT", Path(self._tmp.name)),
        ]
        for p in self._patchers:
            p.start()
        self.bus = _FakeBus()
        self.tags = _FakeTagStore()

    def tearDown(self) -> None:
        for p in self._patchers:
            p.stop()
        self._tmp.cleanup()

    def test_config_sobrescreve_caps(self) -> None:
        engine = Engine(
            {"daily_cap_per_faction": 1, "daily_cap_global": 2},
            self.bus,
            self.tags,
        )
        self.assertEqual(engine.daily_cap_per_faction, 1)
        self.assertEqual(engine.daily_cap_global, 2)

    def test_rules_custom_mesclam_com_canonicas(self) -> None:
        engine = Engine(
            {
                "rules": {
                    "attack": [
                        {"name": "test_bonus", "delta": 4, "applies": "ally_of_faction"},
                    ],
                },
            },
            self.bus,
            self.tags,
        )
        # Regra canônica continua presente
        self.assertIn("friendly_fire", [r["name"] for r in REPUTATION_RULES["attack"]])
        # Regra custom entrou no catálogo global, não em cópia local
        names = [r["name"] for r in REPUTATION_RULES["attack"]]
        self.assertIn("test_bonus", names)


class TyrHelpersTests(unittest.TestCase):
    def test_ally_check_lida_com_tags_invalidos(self) -> None:
        ev = {"payload": {"target_tags": None}}
        self.assertFalse(_ally_of_faction_from_event(ev, "dawnwardens"))
        ev = {"payload": {}}
        self.assertFalse(_ally_of_faction_from_event(ev, "dawnwardens"))


if __name__ == "__main__":
    unittest.main()

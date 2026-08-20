"""Testes dedicados para Izanami — pós-vida, ritos de ressurgimento e morte permanente.

Cobre:
- Catálogo de rituais: consulta, registro, config
- Validação de rito (can_resurrect_by_ritual)
- Execução de rito (resurrect_by_ritual) com custo, HP ratio, cooldown
- Telemetria de início e conclusão
- Morte permanente: marcação, bloqueio de ressurreição
- Recuperação de cadáver sem magia
- Integração com Midas para custo
- Compat com on_event death + spell_cast (já coberto pelo test_world_expansion;
  aqui validamos rituais como nova camada)
"""
from __future__ import annotations

import asyncio
import unittest
from types import SimpleNamespace
from unittest import mock

from engines.izanami import (
    DEFAULT_RITUAL_COOLDOWN,
    RESURRECTION_RITUALS,
    Izanami,
)


class _FakeBus:
    def __init__(self) -> None:
        self.events: list[dict] = []

    async def emit(self, event: dict) -> None:
        self.events.append(event)


class _FakeTagStore:
    """TagStore mínimo com get_keys e get_by_prefix."""

    def __init__(self) -> None:
        self._data: dict[str, dict[str, str]] = {}

    def set(self, scope_or_entity: str, key: str, value: str) -> None:
        self._data.setdefault(scope_or_entity, {})[key] = value

    def get(self, scope_or_entity: str, key: str, default: str = "") -> str:
        return self._data.get(scope_or_entity, {}).get(key, default)

    def delete(self, scope_or_entity: str, key: str) -> None:
        if scope_or_entity in self._data:
            self._data[scope_or_entity].pop(key, None)

    def get_keys(self, entity_id: str) -> list[str]:
        return list(self._data.get(entity_id, {}).keys())

    def get_by_prefix(self, scope: str, prefix: str) -> dict[str, str]:
        return {k: v for k, v in self._data.get(scope, {}).items() if k.startswith(prefix)}

    def entities(self) -> list[str]:
        return list(self._data.keys())


def _run(coro):
    return asyncio.get_event_loop().run_until_complete(coro)


def _make_player_store(bus: _FakeBus) -> tuple[Izanami, _FakeTagStore]:
    tags = _FakeTagStore()
    izanami = Izanami(
        {
            "auto_resurrect": False,  # desabilita auto pra controlar nos testes
            "ghost_duration_ticks": 50,
            "corpse_decay_ticks": 30,
        },
        bus,
        tags,
    )
    return izanami, tags


def _setup_dead_player(izanami: Izanami, tags: _FakeTagStore, entity_id: str) -> None:
    """Cria o estado mínimo de uma personagem morta com alma extraída."""
    from yggdrasil import component
    from yggdrasil.component import Component
    # Character component é o que identifica jogador
    component.attach(
        tags, entity_id, Component(name="Character", tags={"name": entity_id, "level": 1}),
    )
    # Health component para a ressurreição
    component.attach(
        tags, entity_id, Component(name="Health", tags={"hp": 0, "max_hp": 100}),
    )
    # Soul extraída
    component.attach(
        tags, entity_id, Component(name="Soul", tags={"bound": True, "extracted": True, "extracted_at": 1}),
    )
    # Ghost state via Soul (izanami.ghost.is_ghost checa outro componente;
    # aqui simulamos diretamente via extracted=True)
    izanami._tag_store = tags  # garante que o izanami enxerga nosso store


class IzanamiRitualCatalogTests(unittest.TestCase):
    def setUp(self) -> None:
        self.bus = _FakeBus()
        self.izanami = Izanami({}, self.bus, _FakeTagStore())

    def test_catalogo_canonico_tem_4_ritos(self) -> None:
        self.assertEqual(
            set(RESURRECTION_RITUALS.keys()),
            {"temple_three_flames", "ritual_of_return", "phoenix_ash", "auto_return"},
        )

    def test_rituals_devolve_copia(self) -> None:
        snap = self.izanami.rituals()
        snap["temple_three_flames"]["title"] = "mutado"
        self.assertEqual(
            RESURRECTION_RITUALS["temple_three_flames"]["title"],
            "Santuário das Três Chamas",
        )

    def test_register_ritual_adiciona(self) -> None:
        self.izanami.register_ritual("custom", {
            "title": "Custom", "method": "magic",
            "cost_copper": 10, "hp_ratio": 0.5,
        })
        self.assertIn("custom", self.izanami.rituals())

    def test_config_rituals_amplia_no_init(self) -> None:
        izanami = Izanami(
            {"rituals": {"experimental": {
                "title": "Exp", "method": "item", "cost_copper": 0, "hp_ratio": 1.0,
            }}},
            self.bus, _FakeTagStore(),
        )
        self.assertIn("experimental", izanami.rituals())


class IzanamiRitualValidationTests(unittest.TestCase):
    def setUp(self) -> None:
        self.bus = _FakeBus()
        self.izanami, self.tags = _make_player_store(self.bus)

    def test_rito_desconhecido_e_rejeitado(self) -> None:
        ok, msg = self.izanami.can_resurrect_by_ritual("P001", "nao_existe", caster="C01", tick=10)
        self.assertFalse(ok)
        self.assertIn("desconhecido", msg)

    def test_rito_sem_alma_bloqueia(self) -> None:
        # P001 não tem Soul
        ok, msg = self.izanami.can_resurrect_by_ritual("P001", "temple_three_flames", caster="C01", tick=10)
        self.assertFalse(ok)
        self.assertIn("vinculada", msg)

    def test_rito_com_alma_viva_bloqueia(self) -> None:
        from yggdrasil import component
        from yggdrasil.component import Component
        component.attach(
            self.tags, "P001",
            Component(name="Soul", tags={"bound": True, "extracted": False}),
        )
        ok, msg = self.izanami.can_resurrect_by_ritual("P001", "temple_three_flames", caster="C01", tick=10)
        self.assertFalse(ok)
        self.assertIn("extraída", msg)

    def test_rito_com_morte_permanente_bloqueia(self) -> None:
        _setup_dead_player(self.izanami, self.tags, "P001")
        self.izanami.mark_permanent_death("P001", reason="pact")
        ok, msg = self.izanami.can_resurrect_by_ritual("P001", "temple_three_flames", caster="C01", tick=10)
        self.assertFalse(ok)
        self.assertIn("permanente", msg)

    def test_rito_com_cooldown_bloqueia(self) -> None:
        _setup_dead_player(self.izanami, self.tags, "P001")
        # ritual_of_return tem cooldown 30
        ok1, _ = self.izanami.can_resurrect_by_ritual(
            "P001", "ritual_of_return", caster="C01", tick=100,
        )
        self.assertTrue(ok1)
        # Simula uso
        self.izanami._ritual_cooldowns.setdefault("C01", {})["ritual_of_return"] = 100
        ok2, msg = self.izanami.can_resurrect_by_ritual(
            "P001", "ritual_of_return", caster="C01", tick=110,  # 10 < 30
        )
        self.assertFalse(ok2)
        self.assertIn("recarga", msg)
        ok3, _ = self.izanami.can_resurrect_by_ritual(
            "P001", "ritual_of_return", caster="C01", tick=140,  # 40 > 30
        )
        self.assertTrue(ok3)

    def test_rito_com_prereq_bloqueia(self) -> None:
        _setup_dead_player(self.izanami, self.tags, "P001")
        # phoenix_ash tem prereq "item_phoenix_ash_used"
        ok, msg = self.izanami.can_resurrect_by_ritual("P001", "phoenix_ash", caster="C01", tick=10)
        self.assertFalse(ok)
        self.assertIn("pré-requisito", msg)
        # Marca o pré-requisito
        self.izanami.note_prerequisite("item_phoenix_ash_used")
        ok2, _ = self.izanami.can_resurrect_by_ritual("P001", "phoenix_ash", caster="C01", tick=10)
        self.assertTrue(ok2)

    def test_rito_valido_passa(self) -> None:
        _setup_dead_player(self.izanami, self.tags, "P001")
        ok, msg = self.izanami.can_resurrect_by_ritual("P001", "temple_three_flames", caster="C01", tick=10)
        self.assertTrue(ok, msg)


class IzanamiRitualExecutionTests(unittest.TestCase):
    def setUp(self) -> None:
        self.bus = _FakeBus()
        self.izanami, self.tags = _make_player_store(self.bus)

    def test_ritual_shrine_sem_custo_executa(self) -> None:
        _setup_dead_player(self.izanami, self.tags, "P001")
        ok, msg = _run(self.izanami.resurrect_by_ritual(
            "P001", "temple_three_flames", caster="C01", tick=10,
        ))
        self.assertTrue(ok, msg)
        # Alma foi liberada
        from engines.izanami.soul import is_extracted
        self.assertFalse(is_extracted(self.tags, "P001"))
        # Telemetria emitida (started + completed)
        types = [e["type"] for e in self.bus.events]
        self.assertIn("resurrection_ritual_started", types)
        self.assertIn("resurrection_ritual_completed", types)
        self.assertIn("resurrection", types)

    def test_ritual_com_custo_cobra_de_midas(self) -> None:
        _setup_dead_player(self.izanami, self.tags, "P001")
        # Cria mock de Midas
        midas = SimpleNamespace()
        midas.debit = mock.MagicMock(return_value=True)
        self.izanami.set_midas(midas)
        ok, _ = _run(self.izanami.resurrect_by_ritual(
            "P001", "ritual_of_return", caster="C01", tick=10,
        ))
        self.assertTrue(ok)
        midas.debit.assert_called_once_with("C01", 200)

    def test_ritual_com_custo_e_saldo_insuficiente_bloqueia(self) -> None:
        _setup_dead_player(self.izanami, self.tags, "P001")
        midas = SimpleNamespace()
        midas.debit = mock.MagicMock(return_value=False)
        self.izanami.set_midas(midas)
        ok, msg = _run(self.izanami.resurrect_by_ritual(
            "P001", "ritual_of_return", caster="C01", tick=10,
        ))
        self.assertFalse(ok)
        self.assertIn("coberto", msg)
        # Alma continua extraída
        from engines.izanami.soul import is_extracted
        self.assertTrue(is_extracted(self.tags, "P001"))

    def test_ritual_define_cooldown(self) -> None:
        _setup_dead_player(self.izanami, self.tags, "P001")
        _run(self.izanami.resurrect_by_ritual(
            "P001", "ritual_of_return", caster="C01", tick=100,
        ))
        # Cooldown foi marcado
        self.assertEqual(
            self.izanami._ritual_cooldowns.get("C01", {}).get("ritual_of_return"),
            100,
        )

    def test_ritual_com_prereq_satisfeito_funciona(self) -> None:
        _setup_dead_player(self.izanami, self.tags, "P001")
        self.izanami.note_prerequisite("item_phoenix_ash_used")
        ok, _ = _run(self.izanami.resurrect_by_ritual(
            "P001", "phoenix_ash", caster="C01", tick=10,
        ))
        self.assertTrue(ok)


class IzanamiPermanentDeathTests(unittest.TestCase):
    def setUp(self) -> None:
        self.bus = _FakeBus()
        self.izanami, self.tags = _make_player_store(self.bus)

    def test_marca_morte_permanente(self) -> None:
        _setup_dead_player(self.izanami, self.tags, "P001")
        self.izanami.mark_permanent_death("P001", reason="soul_sealed")
        self.assertTrue(self.izanami.has_permanent_death("P001"))
        # Motivo preservado
        soul = self.izanami._tag_store
        from yggdrasil import component
        s = component.get(self.tags, "P001", "Soul")
        self.assertEqual(s.get("permanent_death_reason"), "soul_sealed")

    def test_sem_morte_permanente_retorna_false(self) -> None:
        _setup_dead_player(self.izanami, self.tags, "P001")
        self.assertFalse(self.izanami.has_permanent_death("P001"))

    def test_morte_permanente_bloqueia_todos_os_ritos(self) -> None:
        _setup_dead_player(self.izanami, self.tags, "P001")
        self.izanami.mark_permanent_death("P001")
        for name in ("temple_three_flames", "ritual_of_return", "phoenix_ash"):
            self.izanami.note_prerequisite("item_phoenix_ash_used")
            ok, _ = _run(self.izanami.resurrect_by_ritual(
                "P001", name, caster="C01", tick=10,
            ))
            self.assertFalse(ok, f"Ritual {name} deveria ter sido bloqueado")

    def test_marca_em_entidade_sem_soul(self) -> None:
        # Cria soul via mark_permanent_death
        self.izanami.mark_permanent_death("P002", reason="limbo_judgment")
        self.assertTrue(self.izanami.has_permanent_death("P002"))


class IzanamiCorpseRecoveryTests(unittest.TestCase):
    def setUp(self) -> None:
        self.bus = _FakeBus()
        self.izanami, self.tags = _make_player_store(self.bus)

    def test_recover_corpse_ressuscita(self) -> None:
        _setup_dead_player(self.izanami, self.tags, "P001")
        # Para recover_corpse funcionar, precisa estar em ghost state
        # is_ghost checa Ghost component com is_ghost=True.
        from yggdrasil import component
        from yggdrasil.component import Component
        component.attach(
            self.tags, "P001",
            Component(name="Ghost", tags={"is_ghost": True, "expires_at": 100, "entered_at": 1, "original_entity": "P001"}),
        )
        ok, msg = _run(self.izanami.recover_corpse("P001", by="P001", tick=10))
        self.assertTrue(ok, msg)

    def test_recover_corpse_sem_ghost_bloqueia(self) -> None:
        _setup_dead_player(self.izanami, self.tags, "P001")
        # Sem Ghost component, is_ghost = False
        ok, msg = _run(self.izanami.recover_corpse("P001", by="P001", tick=10))
        self.assertFalse(ok)


class IzanamiCorpseSnapshotTests(unittest.TestCase):
    def setUp(self) -> None:
        self.bus = _FakeBus()
        self.izanami, self.tags = _make_player_store(self.bus)

    def test_corpse_for_retorna_none_sem_cadaver(self) -> None:
        _setup_dead_player(self.izanami, self.tags, "P001")
        self.assertIsNone(self.izanami.corpse_for("P001"))

    def test_corpse_for_com_cadaver(self) -> None:
        from engines.izanami.corpse import create_corpse
        _setup_dead_player(self.izanami, self.tags, "P001")
        create_corpse(
            self.tags, of="P001", killed_by="M001", room="R010101010001",
            tick=1, decay_in=30, fertility=1.0, possessions="{}", death_room="R010101010001",
        )
        snap = self.izanami.corpse_for("P001")
        self.assertIsNotNone(snap)
        self.assertEqual(snap.get("of"), "P001")


class IzanamiPrerequisiteTrackingTests(unittest.TestCase):
    def test_note_prereq_adiciona(self) -> None:
        izanami = Izanami({}, _FakeBus(), _FakeTagStore())
        self.assertNotIn("foo", izanami._prerequisites_seen)
        izanami.note_prerequisite("foo")
        self.assertIn("foo", izanami._prerequisites_seen)

    def test_clear_prereqs_remove_tudo(self) -> None:
        izanami = Izanami({}, _FakeBus(), _FakeTagStore())
        izanami.note_prerequisite("a")
        izanami.note_prerequisite("b")
        izanami.clear_prerequisites()
        self.assertEqual(izanami._prerequisites_seen, set())


class IzanamiIntegrationTests(unittest.TestCase):
    """Smoke end-to-end: morte via evento, depois ressurreição por ritual."""

    def test_fluxo_morte_ritual(self) -> None:
        bus = _FakeBus()
        tags = _FakeTagStore()
        izanami = Izanami(
            {"auto_resurrect": False, "ghost_duration_ticks": 50, "corpse_decay_ticks": 30},
            bus, tags,
        )
        # Mock mínimo de mob_loader/zone_manifest/room_loader para
        # o on_event de death não falhar.
        izanami._mob_loader = None
        izanami._zone_manifest = None
        izanami._room_loader = None
        # Cria player
        from yggdrasil import component
        from yggdrasil.component import Component
        component.attach(
            tags, "P001",
            Component(name="Character", tags={"name": "Test", "level": 1}),
        )
        component.attach(
            tags, "P001",
            Component(name="Health", tags={"hp": 0, "max_hp": 100, "izanami_base_max_hp": 100}),
        )
        # Dispara death
        _run(izanami.on_event({
            "type": "death", "source": "M001", "target": "P001",
            "tick": 1, "timestamp": "t1", "priority": "high",
            "payload": {"entity": "P001", "killer": "M001", "room": "R010101010001"},
        }))
        # Confirma extração
        from engines.izanami.soul import is_extracted
        self.assertTrue(is_extracted(tags, "P001"))
        # Ressuscita via ritual
        ok, _ = _run(izanami.resurrect_by_ritual(
            "P001", "temple_three_flames", caster="C01", tick=10,
        ))
        self.assertTrue(ok)
        self.assertFalse(is_extracted(tags, "P001"))


if __name__ == "__main__":
    unittest.main()

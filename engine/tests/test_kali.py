"""Testes dedicados para Kali — mutações declarativas e telemetria.

Cobre:
- API legada preservada (``apply`` / ``describe``)
- API nova (``list_mutations``, ``clear``)
- Fontes de mutação: spell_cast, gather_success, item_used, death, citadel
- Empilhamento: replace, stack, refresh
- Cap de mutações simultâneas
- Expiração por tick com telemetria ``mutation_expired``
- Emissão de ``mutation_applied`` no barramento
"""
from __future__ import annotations

import asyncio
import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

from engines.kali import (
    MAX_MUTATIONS_PER_ENTITY,
    MUTATION_SOURCES,
    Engine,
    _death_mutation,
    _gather_mutation,
    _item_used_mutation,
    _spell_cast_mutation,
)


class _FakeBus:
    def __init__(self) -> None:
        self.events: list[dict] = []

    async def emit(self, event: dict) -> None:
        self.events.append(event)


class _FakeTagStore:
    """TagStore mínimo para os testes de Kali."""

    def __init__(self) -> None:
        self._data: dict[str, dict[str, str]] = {}

    def set(self, entity_id: str, key: str, value: str) -> None:
        self._data.setdefault(entity_id, {})[key] = value

    def get(self, entity_id: str, key: str, default: str = "") -> str:
        return self._data.get(entity_id, {}).get(key, default)

    def delete(self, entity_id: str, key: str) -> None:
        if entity_id in self._data:
            self._data[entity_id].pop(key, None)

    def get_keys(self, entity_id: str) -> list[str]:
        return list(self._data.get(entity_id, {}).keys())

    def entities(self) -> list[str]:
        return list(self._data.keys())


def _run(coro):
    return asyncio.get_event_loop().run_until_complete(coro)


def _ev(event_type: str, source: str = "P001", target: str = "WORLD", **payload) -> dict:
    return {
        "type": event_type,
        "source": source,
        "target": target,
        "tick": 100,
        "timestamp": "2026-08-19T12:00:00",
        "priority": "low",
        "payload": payload,
    }


class KaliApiCompatTests(unittest.TestCase):
    def setUp(self) -> None:
        self.bus = _FakeBus()
        self.tags = _FakeTagStore()
        self.engine = Engine({}, self.bus, self.tags)

    def test_apply_legado_cria_snapshot(self) -> None:
        self.engine.apply("P001", "blessing_of_aetherion", 200)
        # API legada ``describe`` ainda funciona
        info = self.engine.describe("P001")
        self.assertEqual(info["name"], "blessing_of_aetherion")
        self.assertEqual(info["expires_at"], 200)
        # API nova mostra a mutação presente
        self.assertEqual(len(self.engine.list_mutations("P001")), 1)

    def test_describe_vazio_para_entidade_sem_mutacao(self) -> None:
        self.assertEqual(self.engine.describe("P999"), {})

    def test_clear_remove_tudo(self) -> None:
        self.engine.apply("P001", "curse_a", 200)
        self.engine.apply("P001", "curse_b", 250)
        removed = self.engine.clear("P001")
        self.assertEqual(removed, 2)
        self.assertEqual(self.engine.list_mutations("P001"), [])

    def test_apply_trunca_nome_longo(self) -> None:
        self.engine.apply("P001", "x" * 80, 200)
        info = self.engine.describe("P001")
        self.assertEqual(len(info["name"]), 48)


class KaliSourcesTests(unittest.TestCase):
    def setUp(self) -> None:
        self.bus = _FakeBus()
        self.tags = _FakeTagStore()
        self.engine = Engine({}, self.bus, self.tags)
        self.actor = "P001"

    def test_spell_cast_gera_mutacao_se_declarada(self) -> None:
        ev = _ev("spell_cast", mutation="silencio", mutation_duration=80)
        _run(self.engine.on_event(ev))
        snapshot = self.engine.list_mutations(self.actor)
        self.assertEqual(len(snapshot), 1)
        self.assertEqual(snapshot[0]["name"], "silencio")
        self.assertEqual(snapshot[0]["source"], "spell_cast")
        self.assertEqual(snapshot[0]["expires_at"], 100 + 80)

    def test_spell_cast_sem_payload_de_mutacao_e_ignorado(self) -> None:
        ev = _ev("spell_cast", damage=12)
        _run(self.engine.on_event(ev))
        self.assertEqual(self.engine.list_mutations(self.actor), [])

    def test_gather_em_bioma_contaminado_aplica_residuo(self) -> None:
        ev = _ev(
            "gather_success",
            biome="marsh",
            mutates_on_gather="frio_do_subsolo",
            mutation_duration=15,
        )
        _run(self.engine.on_event(ev))
        snapshot = self.engine.list_mutations(self.actor)
        self.assertEqual(snapshot[0]["name"], "frio_do_subsolo")
        self.assertEqual(snapshot[0]["source"], "gather_success")

    def test_gather_em_bioma_neutro_nao_aplica(self) -> None:
        ev = _ev("gather_success", biome="plains", node="berry_bush")
        _run(self.engine.on_event(ev))
        self.assertEqual(self.engine.list_mutations(self.actor), [])

    def test_item_cursed_aplica_polaridade_negativa(self) -> None:
        ev = _ev("item_used", item_flag="cursed", item_vnum="O001")
        _run(self.engine.on_event(ev))
        snapshot = self.engine.list_mutations(self.actor)
        self.assertEqual(snapshot[0]["name"], "item_cursed")
        self.assertEqual(snapshot[0]["polarity"], 1)

    def test_item_blessed_aplica_polaridade_neutra(self) -> None:
        ev = _ev("item_used", item_flag="blessed", item_vnum="O002")
        _run(self.engine.on_event(ev))
        snapshot = self.engine.list_mutations(self.actor)
        self.assertEqual(snapshot[0]["polarity"], 0)

    def test_item_flag_invalido_e_ignorado(self) -> None:
        ev = _ev("item_used", item_flag="mundane")
        _run(self.engine.on_event(ev))
        self.assertEqual(self.engine.list_mutations(self.actor), [])

    def test_death_aplica_residuo_na_vitima(self) -> None:
        ev = _ev("death", source="M0101", target=self.actor)
        _run(self.engine.on_event(ev))
        snapshot = self.engine.list_mutations(self.actor)
        self.assertEqual(snapshot[0]["name"], "spirit_residue")
        self.assertEqual(snapshot[0]["source"], "death")

    def test_citadel_completed_aplica_bencao(self) -> None:
        ev = _ev("citadel_project_completed", blessing="fertility")
        _run(self.engine.on_event(ev))
        snapshot = self.engine.list_mutations(self.actor)
        self.assertEqual(snapshot[0]["name"], "citadel_fertility")

    def test_citadel_sem_blessing_e_ignorado(self) -> None:
        ev = _ev("citadel_project_completed")
        _run(self.engine.on_event(ev))
        self.assertEqual(self.engine.list_mutations(self.actor), [])

    def test_evento_nao_mapeado_nao_aplica(self) -> None:
        ev = _ev("room_entered")
        _run(self.engine.on_event(ev))
        self.assertEqual(self.engine.list_mutations(self.actor), [])

    def test_helpers_isolados(self) -> None:
        # Helpers puros: smoke dos módulos sem o motor
        self.assertEqual(_spell_cast_mutation({"payload": {}}), [])
        self.assertEqual(_gather_mutation({"payload": {}}), [])
        self.assertEqual(_item_used_mutation({"payload": {}}), [])
        self.assertEqual(_death_mutation({}), [])

    def test_catalogo_contem_fontes_canonicas(self) -> None:
        for event_type in (
            "spell_cast", "gather_success", "item_used", "death",
            "citadel_project_completed",
        ):
            self.assertIn(event_type, MUTATION_SOURCES)


class KaliStackingTests(unittest.TestCase):
    def setUp(self) -> None:
        self.bus = _FakeBus()
        self.tags = _FakeTagStore()
        self.actor = "P001"

    def test_replace_sobrescreve(self) -> None:
        engine = Engine({"stacking": "replace"}, self.bus, self.tags)
        engine.apply(self.actor, "silencio", 200)
        _run(engine.on_event(_ev("spell_cast", mutation="silencio", mutation_duration=10)))
        snapshot = engine.list_mutations(self.actor)
        self.assertEqual(len(snapshot), 1)
        self.assertEqual(snapshot[0]["expires_at"], 100 + 10)

    def test_stack_soma_intensidade_e_extende_expiracao(self) -> None:
        engine = Engine({"stacking": "stack"}, self.bus, self.tags)
        engine.apply(self.actor, "frio_do_subsolo", 200)
        _run(engine.on_event(_ev(
            "gather_success",
            biome="marsh",
            mutates_on_gather="frio_do_subsolo",
            mutation_intensity=3,
            mutation_duration=50,
        )))
        snapshot = engine.list_mutations(self.actor)
        self.assertEqual(len(snapshot), 1)
        # 1 (legado) + 3 (evento) = 4
        self.assertEqual(snapshot[0]["intensity"], 4)
        # Expiração: max(200, 150) = 200
        self.assertEqual(snapshot[0]["expires_at"], 200)

    def test_refresh_mantem_maior_expiracao(self) -> None:
        engine = Engine({"stacking": "refresh"}, self.bus, self.tags)
        engine.apply(self.actor, "blessing", 300)
        _run(engine.on_event(_ev("citadel_project_completed", blessing="blessing")))
        snapshot = engine.list_mutations(self.actor)
        # replace do conteúdo, mas ``expires_at`` nunca regride
        self.assertEqual(snapshot[0]["expires_at"], 300)


class KaliCapTests(unittest.TestCase):
    def setUp(self) -> None:
        self.bus = _FakeBus()
        self.tags = _FakeTagStore()
        self.engine = Engine({"max_mutations": 2}, self.bus, self.tags)
        self.actor = "P001"

    def test_cap_bloqueia_novos_nomes_mas_permite_refresh(self) -> None:
        engine = self.engine
        _run(engine.on_event(_ev("spell_cast", mutation="a")))
        _run(engine.on_event(_ev("spell_cast", mutation="b")))
        # Terceiro nome distinto deve ser bloqueado
        _run(engine.on_event(_ev("spell_cast", mutation="c")))
        snapshot = engine.list_mutations(self.actor)
        self.assertEqual(len(snapshot), 2)
        self.assertEqual({m["name"] for m in snapshot}, {"a", "b"})

    def test_cap_eh_global_por_engine_nao_por_evento(self) -> None:
        engine = Engine({"max_mutations": 1}, self.bus, self.tags)
        _run(engine.on_event(_ev("spell_cast", mutation="a")))
        # Refresh do mesmo nome não conta como adição nova
        _run(engine.on_event(_ev("citadel_project_completed", blessing="a")))
        snapshot = engine.list_mutations(self.actor)
        self.assertEqual(len(snapshot), 1)


class KaliExpiryTests(unittest.TestCase):
    def setUp(self) -> None:
        self.bus = _FakeBus()
        self.tags = _FakeTagStore()
        self.engine = Engine({}, self.bus, self.tags)
        self.actor = "P001"

    def test_expiracao_remove_e_emite_telemetria(self) -> None:
        self.engine.apply(self.actor, "veneno", 100)
        _run(self.engine.on_tick(150))
        self.assertEqual(self.engine.list_mutations(self.actor), [])
        expired = [e for e in self.bus.events if e["type"] == "mutation_expired"]
        self.assertEqual(len(expired), 1)
        self.assertEqual(expired[0]["payload"]["name"], "veneno")

    def test_multiplas_mutacoes_expiram_individualmente(self) -> None:
        self.engine.apply(self.actor, "curse_a", 100)
        self.engine.apply(self.actor, "blessing", 200)
        _run(self.engine.on_tick(150))
        snapshot = self.engine.list_mutations(self.actor)
        self.assertEqual([m["name"] for m in snapshot], ["blessing"])

    def test_applied_event_e_emitido(self) -> None:
        _run(self.engine.on_event(_ev("citadel_project_completed", blessing="abundance")))
        applied = [e for e in self.bus.events if e["type"] == "mutation_applied"]
        self.assertEqual(len(applied), 1)
        self.assertEqual(applied[0]["payload"]["name"], "citadel_abundance")

    def test_tick_sem_mutacoes_nao_quebra(self) -> None:
        # TagStore vazio não pode estourar
        _run(self.engine.on_tick(1))
        self.assertEqual(self.bus.events, [])

    def test_legacy_snapshot_segue_sendo_lido(self) -> None:
        """Dados legados em tags simples (name/expires_at) ainda carregam."""
        # Escreve no formato antigo diretamente
        from yggdrasil import component
        from yggdrasil.component import Component
        component.attach(
            self.tags,
            self.actor,
            Component(name="Mutation", tags={"name": "antigo", "expires_at": 999}),
        )
        snapshot = self.engine.list_mutations(self.actor)
        self.assertEqual(snapshot[0]["name"], "antigo")
        self.assertEqual(snapshot[0]["expires_at"], 999)


if __name__ == "__main__":
    unittest.main()

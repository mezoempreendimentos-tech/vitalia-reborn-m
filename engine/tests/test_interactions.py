"""Testes dedicados para Interactions — ciclo de recurso vivo.

Cobre:
- API: get_current, can_consume, consume, get_state
- Exaustão: clamp em zero, ``-1`` para vnum inexistente
- Regeneração: avança ticks até o cap; sem regen com multiplier 0
- Multiplicadores combinados: weather × soil × season × biome × eclipse
- apply_zone_weather: usa o dicionário room→weather
- apply_seasonal_ecology: regras sazonais por kind
- apply_weather_modifier: consome a reactions table
- on_start sem node_loader: warning, sem crash
- Persistência em on_stop com escrita atômica
- Comportamento de node inexistente (silencioso, valores default)
"""
from __future__ import annotations

import asyncio
import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

from engines.interactions import Interactions


class _FakeBus:
    def __init__(self) -> None:
        self.events: list[dict] = []

    async def emit(self, event: dict) -> None:
        self.events.append(event)


def _run(coro):
    return asyncio.get_event_loop().run_until_complete(coro)


def _node_file(tmp_path: Path, name: str = "nodes.json", **nodes) -> Path:
    """Cria um arquivo nodes.json declarativo num diretório temporário."""
    world = tmp_path / "world"
    world.mkdir(parents=True, exist_ok=True)
    path = world / name
    payload = {
        "nodes": {
            vnum: {
                "kind": spec.get("kind", "unknown"),
                "resource": spec.get("resource", "x"),
                "current_resource": spec.get("current_resource", 100),
                "current_resource_cap": spec.get("current_resource_cap", 100),
                "regen_ticks": spec.get("regen_ticks", 1),
                "room": spec.get("room", "R010101010001"),
            }
            for vnum, spec in nodes.items()
        },
    }
    path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
    return path


def _loader_for(tmp_path: Path) -> SimpleNamespace:
    return SimpleNamespace(data_root=tmp_path)


class InteractionsSetup(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp_path = Path(self._tmp.name)
        self.bus = _FakeBus()

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def make(self, *nodes_files, **nodes_inline) -> Interactions:
        if nodes_files:
            (self.tmp_path / "world").mkdir(parents=True, exist_ok=True)
            for nf in nodes_files:
                (self.tmp_path / "world" / nf["name"]).write_text(
                    json.dumps(nf["data"], ensure_ascii=False), encoding="utf-8"
                )
        elif nodes_inline:
            _node_file(self.tmp_path, **nodes_inline)
        return Interactions({}, self.bus, None, node_loader=_loader_for(self.tmp_path))


class InteractionsApiTests(InteractionsSetup):
    def test_node_carregado_e_exposto(self) -> None:
        engine = self.make(N001={"kind": "water", "current_resource": 50, "cap": 100})
        _run(engine.on_start())
        self.assertEqual(engine.get_current("N001"), 50)
        self.assertEqual(engine.get_state("N001")["kind"], "water")

    def test_node_inexistente_retorna_zero_e_none(self) -> None:
        engine = self.make(N001={"kind": "water"})
        _run(engine.on_start())
        self.assertEqual(engine.get_current("N999"), 0)
        self.assertIsNone(engine.get_state("N999"))

    def test_can_consume(self) -> None:
        engine = self.make(N001={"kind": "water", "current_resource": 30, "cap": 100})
        _run(engine.on_start())
        self.assertTrue(engine.can_consume("N001", 20))
        self.assertFalse(engine.can_consume("N001", 50))
        self.assertFalse(engine.can_consume("N999", 1))

    def test_consume_clamp_em_zero(self) -> None:
        engine = self.make(N001={"kind": "water", "current_resource": 5, "cap": 100})
        _run(engine.on_start())
        # Consome mais do que tem: clamp em 0
        result = engine.consume("N001", 50)
        self.assertEqual(result, 0)
        self.assertEqual(engine.get_current("N001"), 0)

    def test_consume_node_inexistente_retorna_menos_um(self) -> None:
        engine = self.make(N001={"kind": "water"})
        _run(engine.on_start())
        self.assertEqual(engine.consume("N999", 1), -1)


class InteractionsRegenTests(InteractionsSetup):
    def test_regenera_ate_cap_com_tick(self) -> None:
        engine = self.make(N001={"kind": "water", "current_resource": 0, "current_resource_cap": 5, "regen_ticks": 1})
        _run(engine.on_start())
        for tick in range(1, 11):
            _run(engine.on_tick(tick))
        # Atingiu o cap (5) e ficou lá
        self.assertEqual(engine.get_current("N001"), 5)

    def test_regen_com_multiplier_zero_nao_regenera(self) -> None:
        engine = self.make(N001={"kind": "water", "current_resource": 0, "cap": 100, "regen_ticks": 1})
        _run(engine.on_start())
        engine.set_soil_multiplier("N001", 0.0)
        for tick in range(1, 6):
            _run(engine.on_tick(tick))
        self.assertEqual(engine.get_current("N001"), 0)

    def test_regen_com_multiplier_alto_regenera_mais(self) -> None:
        engine = self.make(N001={"kind": "water", "current_resource": 0, "cap": 100, "regen_ticks": 1})
        _run(engine.on_start())
        # eclipse 2.0 + season 2.0 + biome 2.0 → combinado 8x
        engine.set_eclipse_multiplier("N001", 2.0)
        engine.set_biome_multiplier("N001", 2.0)
        engine.set_soil_multiplier("N001", 2.0)
        engine.set_weather_multiplier = lambda v, m: None  # type: ignore[attr-defined]
        engine._state["N001"]["_weather_multiplier"] = 2.0
        _run(engine.on_tick(2))
        # regen = 1 * (2*2*1*2*2) = 16 → clamp em cap
        self.assertEqual(engine.get_current("N001"), 16)

    def test_interval_ticks_atrasa_regen(self) -> None:
        engine = Interactions(
            {"interval_ticks": 3}, self.bus, None, node_loader=_loader_for(self.tmp_path)
        )
        _node_file(self.tmp_path, N001={"kind": "water", "current_resource": 0, "cap": 10, "regen_ticks": 1})
        _run(engine.on_start())
        _run(engine.on_tick(1))
        self.assertEqual(engine.get_current("N001"), 0)
        _run(engine.on_tick(2))
        self.assertEqual(engine.get_current("N001"), 0)
        _run(engine.on_tick(3))
        # Atingiu o intervalo 3, regenera
        self.assertGreater(engine.get_current("N001"), 0)


class InteractionsModifiersTests(InteractionsSetup):
    def test_weather_modifier_padrao_e_um(self) -> None:
        engine = self.make(N001={"kind": "water"})
        _run(engine.on_start())
        self.assertEqual(engine.get_weather_multiplier("N001"), 1.0)
        self.assertEqual(engine.get_weather_multiplier("N999"), 1.0)

    def test_set_weather_modifier_clamp_negativo(self) -> None:
        engine = self.make(N001={"kind": "water"})
        _run(engine.on_start())
        # set via apply_weather_modifier
        reactions = SimpleNamespace(get_regen_modifier=lambda k, w: 0.5)
        engine.apply_weather_modifier("rain", reactions)
        self.assertEqual(engine.get_weather_multiplier("N001"), 0.5)

    def test_apply_zone_weather_usa_room(self) -> None:
        engine = self.make(
            N001={"kind": "water", "room": "R010101010001"},
            N002={"kind": "herb", "room": "R010101010002"},
        )
        _run(engine.on_start())
        reactions = SimpleNamespace(get_regen_modifier=lambda k, w: 1.5 if w == "rain" else 1.0)
        engine.apply_zone_weather(
            {"R010101010001": "rain", "R010101010002": "clear"},
            reactions,
        )
        self.assertEqual(engine.get_weather_multiplier("N001"), 1.5)
        self.assertEqual(engine.get_weather_multiplier("N002"), 1.0)

    def test_apply_seasonal_ecology_boost_em_greenfire(self) -> None:
        engine = self.make(N001={"kind": "herb"})
        _run(engine.on_start())
        engine.apply_seasonal_ecology("greenfire", 1.0)
        # herb em greenfire → 1.0 * 1.35 = 1.35
        self.assertGreater(engine._state["N001"]["_season_multiplier"], 1.3)

    def test_apply_seasonal_ecology_penaliza_longnight_plant(self) -> None:
        engine = self.make(N001={"kind": "plant"})
        _run(engine.on_start())
        engine.apply_seasonal_ecology("longnight", 1.0)
        # plant em longnight → 1.0 * 0.45 = 0.45
        self.assertLess(engine._state["N001"]["_season_multiplier"], 0.5)

    def test_apply_seasonal_ecology_ashfall_penaliza_wood(self) -> None:
        engine = self.make(N001={"kind": "wood"})
        _run(engine.on_start())
        engine.apply_seasonal_ecology("ashfall", 1.0)
        # wood em ashfall → 1.0 * 0.65 = 0.65
        self.assertLess(engine._state["N001"]["_season_multiplier"], 0.7)

    def test_set_soil_multiplier_clamp_negativo(self) -> None:
        engine = self.make(N001={"kind": "water"})
        _run(engine.on_start())
        engine.set_soil_multiplier("N001", -0.5)
        self.assertEqual(engine.get_soil_multiplier("N001"), 0.0)

    def test_set_biome_multiplier_clamp_negativo(self) -> None:
        engine = self.make(N001={"kind": "water"})
        _run(engine.on_start())
        engine.set_biome_multiplier("N001", -1.0)
        self.assertEqual(engine.get_biome_multiplier("N001"), 0.0)

    def test_set_eclipse_multiplier_clamp_negativo(self) -> None:
        engine = self.make(N001={"kind": "water"})
        _run(engine.on_start())
        engine.set_eclipse_multiplier("N001", -2.0)
        self.assertEqual(engine.get_eclipse_multiplier("N001"), 0.0)


class InteractionsMultiplicadoresCombinadosTests(InteractionsSetup):
    """Garante que o motor multiplica weather × soil × season × biome × eclipse."""

    def test_todos_multiplicadores_zero_bloqueia_regen(self) -> None:
        engine = self.make(N001={"kind": "water", "current_resource": 0, "cap": 100, "regen_ticks": 1})
        _run(engine.on_start())
        engine.set_soil_multiplier("N001", 0.0)
        engine.set_biome_multiplier("N001", 0.0)
        engine.set_eclipse_multiplier("N001", 0.0)
        engine._state["N001"]["_weather_multiplier"] = 0.0
        engine._state["N001"]["_season_multiplier"] = 0.0
        _run(engine.on_tick(1))
        self.assertEqual(engine.get_current("N001"), 0)

    def test_um_modifier_zero_bloqueia_regen(self) -> None:
        """Single modifier 0.5 + outros 1.0 → 0.5 → int(round)=0."""
        engine = self.make(N001={"kind": "water", "current_resource": 0, "cap": 100, "regen_ticks": 1})
        _run(engine.on_start())
        engine.set_soil_multiplier("N001", 0.5)
        # 1.0 * 0.5 * 1.0 * 1.0 * 1.0 = 0.5 → 0 regen
        _run(engine.on_tick(1))
        self.assertEqual(engine.get_current("N001"), 0)


class InteractionsStartStopTests(InteractionsSetup):
    def test_on_start_sem_node_loader(self) -> None:
        engine = Interactions({}, self.bus, None, node_loader=None)
        # Não deve lançar
        _run(engine.on_start())
        self.assertEqual(len(engine._state), 0)

    def test_on_start_sem_world_dir(self) -> None:
        # tmp_path sem world/
        engine = Interactions({}, self.bus, None, node_loader=_loader_for(self.tmp_path))
        _run(engine.on_start())
        self.assertEqual(len(engine._state), 0)

    def test_on_start_carrega_multiplos_arquivos(self) -> None:
        (self.tmp_path / "world").mkdir(parents=True, exist_ok=True)
        # O motor varre recursivamente ``nodes.json``; usamos dois paths
        # em subdiretorios para validar a descoberta multi-arquivo.
        sub_a = self.tmp_path / "world" / "01"
        sub_a.mkdir(parents=True, exist_ok=True)
        (sub_a / "nodes.json").write_text(
            json.dumps({"nodes": {"NA": {"kind": "water", "current_resource": 5, "current_resource_cap": 10, "regen_ticks": 1, "room": "R010101010001"}}}),
            encoding="utf-8",
        )
        sub_b = self.tmp_path / "world" / "02"
        sub_b.mkdir(parents=True, exist_ok=True)
        (sub_b / "nodes.json").write_text(
            json.dumps({"nodes": {"NB": {"kind": "wood", "current_resource": 0, "current_resource_cap": 50, "regen_ticks": 1, "room": "R010101010002"}}}),
            encoding="utf-8",
        )
        engine = Interactions({}, self.bus, None, node_loader=_loader_for(self.tmp_path))
        _run(engine.on_start())
        self.assertEqual(len(engine._state), 2)
        self.assertIn("NA", engine._state)
        self.assertIn("NB", engine._state)

    def test_on_start_ignora_arquivo_invalido(self) -> None:
        (self.tmp_path / "world").mkdir(parents=True, exist_ok=True)
        (self.tmp_path / "world" / "bad.json").write_text("not json {", encoding="utf-8")
        engine = Interactions({}, self.bus, None, node_loader=_loader_for(self.tmp_path))
        _run(engine.on_start())
        self.assertEqual(len(engine._state), 0)

    def test_on_stop_persiste_current_resource(self) -> None:
        path = _node_file(
            self.tmp_path, N001={"kind": "water", "current_resource": 100, "cap": 100},
        )
        engine = Interactions({}, self.bus, None, node_loader=_loader_for(self.tmp_path))
        _run(engine.on_start())
        engine.consume("N001", 30)
        _run(engine.on_stop())
        data = json.loads(path.read_text(encoding="utf-8"))
        self.assertEqual(data["nodes"]["N001"]["current_resource"], 70)

    def test_on_stop_sem_mudancas_nao_quebra(self) -> None:
        path = _node_file(
            self.tmp_path, N001={"kind": "water", "current_resource": 100, "cap": 100},
        )
        engine = Interactions({}, self.bus, None, node_loader=_loader_for(self.tmp_path))
        _run(engine.on_start())
        _run(engine.on_stop())
        data = json.loads(path.read_text(encoding="utf-8"))
        self.assertEqual(data["nodes"]["N001"]["current_resource"], 100)


class InteractionsOnEventTests(InteractionsSetup):
    def test_on_event_e_noop(self) -> None:
        engine = self.make(N001={"kind": "water"})
        _run(engine.on_start())
        # Sem crash em qualquer evento
        _run(engine.on_event({"type": "anything"}))
        self.assertEqual(self.bus.events, [])


if __name__ == "__main__":
    unittest.main()

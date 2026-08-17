from __future__ import annotations

import asyncio
import json
import os
import re
import sys
import tempfile
import unittest
from pathlib import Path


ENGINE_ROOT = Path(__file__).resolve().parents[1]
TEST_LIVE_ROOT = tempfile.TemporaryDirectory()
os.environ["AETHERNUS_LIVE_ROOT"] = TEST_LIVE_ROOT.name
sys.path.insert(0, str(ENGINE_ROOT / "src"))

from engines.athena import Engine as AthenaEngine
from engines.ares import Ares
from engines.hecate import Hecate
from engines.hecate.mana import init_mana
from engines.kali import Engine as KaliEngine
from engines.kairos import Engine as KairosEngine
from engines.midas import Engine as MidasEngine
from engines.moiras import Engine as MoirasEngine
from engines.tyr import Engine as TyrEngine
from commands.progression import register as register_progression
from commands.registry import CommandRegistry
from shared.live_state import load_json, player_path, save_json
from yggdrasil import character, heritage, skills
from yggdrasil.bus import EventBus
from yggdrasil.component import Component, attach
from yggdrasil.tag_store import TagStore


WORLD_ROOT = ENGINE_ROOT / "data" / "world"
VNUM = re.compile(r"^[RMNOT]01\d{2}\d{2}\d{2}\d{4}$")


class WorldExpansionTests(unittest.TestCase):
    def setUp(self) -> None:
        self.manifest = json.loads((WORLD_ROOT / "world_manifest.json").read_text(encoding="utf-8"))

    def test_twenty_playable_zones_are_registered(self) -> None:
        zones = self.manifest["zones"]
        self.assertEqual(20, len(zones))
        self.assertEqual("01/01/01/01", self.manifest["limbo"])
        self.assertEqual(20, len({zone["path"] for zone in zones}))

    def test_zone_rooms_use_valid_vnums_and_have_bidirectional_paths(self) -> None:
        all_rooms: dict[str, dict] = {}
        for zone in self.manifest["zones"]:
            path = WORLD_ROOT / zone["path"] / "rooms.json"
            rooms = json.loads(path.read_text(encoding="utf-8"))["rooms"]
            self.assertEqual(4, len(rooms))
            all_rooms.update(rooms)
            for room_vnum in rooms:
                self.assertRegex(room_vnum, VNUM)
                self.assertNotEqual("R010101010001", room_vnum)

        inverse = {"north": "south", "south": "north", "east": "west", "west": "east"}
        for room_vnum, room in all_rooms.items():
            for direction, target in room.get("exits", {}).items():
                if target in all_rooms and direction in inverse:
                    self.assertEqual(room_vnum, all_rooms[target]["exits"].get(inverse[direction]))

    def test_every_zone_has_content_and_spawn_manifest(self) -> None:
        for zone in self.manifest["zones"]:
            root = WORLD_ROOT / zone["path"]
            for filename in ("zone.json", "objects.json", "materials.json", "nodes.json", "mobs.json"):
                self.assertTrue((root / filename).exists(), f"{zone['path']} sem {filename}")
            spawn = json.loads((root / "zone.json").read_text(encoding="utf-8"))["spawn"]
            self.assertEqual({"mob", "node"}, {entry["type"] for entry in spawn})

    def test_midas_persiste_carteira_por_personagem(self) -> None:
        bus, tags = EventBus(), TagStore()
        midas = MidasEngine({"starting_copper": 40}, bus, tags)
        self.assertGreaterEqual(midas.balance("PTEST_A"), 40)

    def test_moiras_isola_quests_por_personagem(self) -> None:
        moiras = MoirasEngine({}, EventBus(), TagStore())
        self.assertEqual((True, "Primeiros passos"), moiras.accept("PTEST_A", "first_steps"))

    def test_tyr_isola_reputacao_por_personagem(self) -> None:
        tyr = TyrEngine({}, EventBus(), TagStore())
        self.assertEqual((True, "dawnwardens"), tyr.pledge("PTEST_A", "dawnwardens"))
        self.assertNotEqual(tyr.standings("PTEST_A"), tyr.standings("PTEST_B"))

    def test_kali_persiste_mutacao_por_personagem(self) -> None:
        kali = KaliEngine({}, EventBus(), TagStore())
        kali.apply("PTEST_A", "veins_of_ember", 5)
        self.assertEqual("veins_of_ember", kali.describe("PTEST_A")["name"])

    def test_all_expansion_engines_are_enabled_and_kairos_updates_world_time(self) -> None:
        engines_toml = (ENGINE_ROOT / "src" / "yggdrasil" / "engines.toml").read_text(encoding="utf-8")
        for engine_name in ("kairos", "midas", "moiras", "athena", "tyr", "kali"):
            self.assertIn(f"[engines.{engine_name}]", engines_toml)
        tags = TagStore()
        kairos = KairosEngine({"phase_ticks": 2}, EventBus(), tags)
        asyncio.run(kairos.on_tick(6))
        self.assertEqual("night", tags.get("WORLD", "kairos.phase"))

    def test_athena_define_intencao_para_npc_posicionado(self) -> None:
        tags = TagStore()
        attach(tags, "MTEST_GUARD", Component(name="Position", tags={"room": "R010201000001"}))
        athena = AthenaEngine({"decision_interval_ticks": 4}, EventBus(), tags)
        asyncio.run(athena.on_tick(4))
        self.assertEqual("guard", tags.get("MTEST_GUARD", "athena.intent"))
        asyncio.run(athena.on_tick(12))
        self.assertEqual("patrol", tags.get("MTEST_GUARD", "athena.intent"))

    def test_cacador_persegue_jogador_entre_salas_e_fica_mais_forte_ao_vencer(self) -> None:
        tags, bus = TagStore(), EventBus()
        hunter, player = "MTEST_HUNTER", "PTEST_PREY"
        attach(tags, hunter, Component(name="Health", tags={"hp": 20, "max_hp": 20}))
        attach(tags, hunter, Component(name="Position", tags={"room": "RA"}))
        attach(tags, player, Component(name="Health", tags={"hp": 20, "max_hp": 20}))
        attach(tags, player, Component(name="Position", tags={"room": "RB"}))
        attach(tags, player, Component(name="Character", tags={"level": 3}))
        tags.set(hunter, "athena.hunter", True)
        tags.set(hunter, "athena.rank", 2)

        class Rooms:
            def get(self, room: str) -> dict:
                return {"RA": {"exits": {"east": "RB"}}, "RB": {"exits": {"west": "RA"}}}.get(room, {})

        attacks: list[dict] = []

        async def observe_attack(event: dict) -> None:
            attacks.append(event)

        async def simulate() -> None:
            bus.subscribe("attack", observe_attack)
            athena = AthenaEngine({"decision_interval_ticks": 1, "hunter_interval_ticks": 1}, bus, tags, room_loader=Rooms())
            await athena.on_start()
            await athena.on_tick(1)
            await athena.on_tick(2)
            await bus.emit({"type": "death", "payload": {"killer": hunter}})

        asyncio.run(simulate())
        self.assertEqual("RB", tags.get(hunter, "component.Position.room"))
        self.assertEqual("engage", tags.get(hunter, "athena.intent"))
        self.assertEqual(player, tags.get(hunter, "athena.target"))
        self.assertTrue(attacks)
        self.assertEqual(3, int(tags.get(hunter, "athena.rank")))
        self.assertEqual(24, int(tags.get(hunter, "component.Health.max_hp")))

    def test_hecate_aplica_dano_em_alvo_e_automaticamente_escolhe_hostil(self) -> None:
        tags, bus = TagStore(), EventBus()
        caster, hostile = "PTEST_MAGO", "MTEST_ALVO"
        attach(tags, caster, Component(name="Health", tags={"hp": 30, "max_hp": 30}))
        attach(tags, caster, Component(name="Position", tags={"room": "R010201000001"}))
        init_mana(tags, caster, max_mp=80)
        attach(tags, hostile, Component(name="Health", tags={"hp": 30, "max_hp": 30}))
        attach(tags, hostile, Component(name="Position", tags={"room": "R010201000001"}))
        attach(tags, hostile, Component(name="Mob", tags={"is_hostile": True}))

        async def cast() -> None:
            ares = Ares({}, bus, tags)
            hecate = Hecate({}, bus, tags, data_root=ENGINE_ROOT / "data", live_root=Path(TEST_LIVE_ROOT.name))
            await ares.on_start()
            await hecate.on_start()
            await bus.emit({
                "type": "cast_attempt",
                "source": caster,
                "payload": {"caster": caster, "raw_input": "cast ignis"},
            })

        asyncio.run(cast())
        self.assertLess(int(tags.get(hostile, "component.Health.hp")), 30)
        self.assertEqual(30, int(tags.get(caster, "component.Health.hp")))

    def test_heranca_e_vocacao_persistem_bonus_e_tecnicas_da_personagem(self) -> None:
        tags, player = TagStore(), "PTEST_HERITAGE"
        attach(tags, player, Component(name="Health", tags={"hp": 100, "max_hp": 100}))
        attach(tags, player, Component(name="Mana", tags={"mp": 100, "max_mp": 100}))
        attach(tags, player, Component(name="Stamina", tags={"stamina": 100, "max_stamina": 100}))
        heritage.init_identity(tags, player)

        self.assertEqual((True, "Silvano"), heritage.choose_heritage(tags, player, "silvano"))
        self.assertEqual((True, "Arcanista"), heritage.choose_vocation(tags, player, "arcanist"))
        profile = heritage.describe(tags, player)

        self.assertEqual("silvano", profile["heritage"])
        self.assertEqual("arcanist", profile["vocation"])
        self.assertIn("arcana", profile["abilities"])
        self.assertEqual(128, int(tags.get(player, "component.Mana.max_mp")))
        self.assertEqual((False, "Sua vocação já foi assumida e não pode ser trocada."), heritage.choose_vocation(tags, player, "vanguard"))

    def test_arvore_de_vocacao_desbloqueia_tecnicas_por_treino_progressivo(self) -> None:
        tags, player = TagStore(), "PTEST_VOCATION_TREE"
        attach(tags, player, Component(name="Health", tags={"hp": 100, "max_hp": 100}))
        attach(tags, player, Component(name="Mana", tags={"mp": 100, "max_mp": 100}))
        attach(tags, player, Component(name="Stamina", tags={"stamina": 100, "max_stamina": 100}))
        skills.init_skills(tags, player)
        heritage.init_identity(tags, player)
        heritage.choose_vocation(tags, player, "vanguard")

        initial = heritage.vocation_tree(tags, player)
        self.assertTrue(initial[0]["unlocked"])
        self.assertFalse(initial[1]["unlocked"])
        skills.add_xp(tags, player, "weapon_mastery", 15)
        self.assertEqual(["impacto"], heritage.refresh_vocation_progress(tags, player))
        self.assertIn("tactics", heritage.describe(tags, player)["abilities"])
        skills.add_xp(tags, player, "tactics", 25)
        self.assertEqual(["bastiao"], heritage.refresh_vocation_progress(tags, player))
        self.assertTrue(heritage.vocation_tree(tags, player)[2]["unlocked"])

    def test_arvore_de_vocacao_permanece_desperta_apos_salvar_e_reconectar(self) -> None:
        player = "PTEST_VOCATION_RECONNECT"
        tags = TagStore()
        attach(tags, player, Component(name="Health", tags={"hp": 100, "max_hp": 100}))
        attach(tags, player, Component(name="Mana", tags={"mp": 100, "max_mp": 100}))
        attach(tags, player, Component(name="Stamina", tags={"stamina": 100, "max_stamina": 100}))
        skills.init_skills(tags, player)
        heritage.init_identity(tags, player)
        heritage.choose_vocation(tags, player, "vanguard")
        skills.add_xp(tags, player, "weapon_mastery", 15)
        heritage.refresh_vocation_progress(tags, player)
        save_json(player_path(player), {"tags": tags.get_all(player)})

        reconnected = TagStore()
        persisted = load_json(player_path(player), {})
        reconnected._tags[player] = persisted["tags"]
        self.assertEqual((True, "Vanguarda"), heritage.choose_vocation(reconnected, player, "vanguard"))
        restored = heritage.vocation_tree(reconnected, player)
        self.assertTrue(restored[0]["unlocked"])
        self.assertTrue(restored[1]["unlocked"])
        self.assertIn("tactics", heritage.describe(reconnected, player)["abilities"])

    def test_curva_xp_sobe_nivel_sem_ultrapassar_o_limite(self) -> None:
        tags, player = TagStore(), "PTEST_XP"
        character.init_character(tags, player)
        required_at_one = character.xp_required(1)
        required_at_twenty = character.xp_required(20)

        self.assertGreater(required_at_twenty, required_at_one)
        self.assertEqual((True, False), character.add_xp(tags, player, required_at_one))
        self.assertEqual(2, character.get_level(tags, player))

        attach(tags, player, Component(name="Character", tags={"level": 99, "xp": 0, "remort_count": 0, "ascension_points": 0}))
        self.assertEqual((True, True), character.add_xp(tags, player, character.xp_required(99)))
        self.assertEqual(100, character.get_level(tags, player))
        self.assertEqual((False, False), character.add_xp(tags, player, 999_999))

    def test_treino_de_skill_aplica_proficiencia_e_respeita_recarga(self) -> None:
        tags, player = TagStore(), "PTEST_TRAIN"
        attach(tags, player, Component(name="Health", tags={"hp": 100, "max_hp": 100}))
        attach(tags, player, Component(name="Mana", tags={"mp": 100, "max_mp": 100}))
        attach(tags, player, Component(name="Stamina", tags={"stamina": 100, "max_stamina": 100}))
        heritage.init_identity(tags, player)
        skills.init_skills(tags, player)

        class Session:
            def __init__(self) -> None:
                self._tag_store = tags
                self.entity_id = player
                self.lines: list[str] = []

            async def write_line(self, line: str) -> None:
                self.lines.append(line)

            def t(self, key: str) -> str:
                return key

        session = Session()
        registry = CommandRegistry()
        register_progression(registry)
        self.assertEqual(("train", ["survival"]), registry.resolve("treinar survival"))
        asyncio.run(registry.dispatch(session, "treinar survival"))
        self.assertEqual(1, skills.get_level(tags, player, "survival"))
        self.assertIn("0 → 1", session.lines[-1])
        asyncio.run(registry.dispatch(session, "treinar survival"))
        self.assertIn("ainda está assimilando", session.lines[-1])


if __name__ == "__main__":
    unittest.main()

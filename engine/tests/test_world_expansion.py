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
from engines.kali import Engine as KaliEngine
from engines.kairos import Engine as KairosEngine
from engines.midas import Engine as MidasEngine
from engines.moiras import Engine as MoirasEngine
from engines.tyr import Engine as TyrEngine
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


if __name__ == "__main__":
    unittest.main()

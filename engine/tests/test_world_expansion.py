from __future__ import annotations

import asyncio
import json
import os
import re
import sys
import tempfile
import unittest
from unittest import mock
from pathlib import Path
from types import SimpleNamespace


ENGINE_ROOT = Path(__file__).resolve().parents[1]
TEST_LIVE_ROOT = tempfile.TemporaryDirectory()
os.environ["AETHERNUS_LIVE_ROOT"] = TEST_LIVE_ROOT.name
sys.path.insert(0, str(ENGINE_ROOT / "src"))

from engines.athena import Engine as AthenaEngine
from engines.angra import Angra
from engines.angra.craft import try_craft
from engines.angra.quality import BY_KEY, bias_quality_roll, claim_masterpiece, masterpiece_record, roll_normal, select_crafted_quality, validate_divine_grant
from engines.ares import Ares
from engines.ares.damage import calculate_damage, mitigate_damage
from engines.citadel import Engine as CitadelEngine
from engines.hecate import Hecate
from engines.hecate.mana import init_mana
from engines.kali import Engine as KaliEngine
from engines.kairos import Engine as KairosEngine
from engines.jordh import Jordh as JordhEngine
from engines.jordh.reactions import Reactions
from engines.jordh.state import DAYS_PER_MONTH, DAYS_PER_SEASON, MONTHS, SEASONS, TICKS_PER_DAY, derive_state
from engines.limbo_trade import LimboTradeEngine
from engines.midas import Engine as MidasEngine
from engines.moiras import Engine as MoirasEngine
from engines.tlaloc import Tlaloc
from engines.interactions import Interactions
from engines.izanami import Izanami
from engines.izanami.corpse import corpse_metadata, get_corpse_for
from engines.izanami.spheres import add_sphere, get_sphere_bonuses, list_spheres
from engines.tyr import Engine as TyrEngine
from commands.movement import register as register_movement
from commands.progression import register as register_progression
from commands.items import register as register_items
from commands.look import register as register_look
from commands.registry import CommandRegistry
from commands.world import register as register_world
from commands._helpers import parse_ordinal, spawn_mobs_in_room, spawn_npcs_in_room
from session.player import PlayerSession, _strip_legacy_devkit
from shared.live_state import load_json, player_path, save_json
from yggdrasil import character, component, heritage, inventory as inv_mod, movement as movement_mod, skills
from yggdrasil import position as position_mod
from yggdrasil.bus import EventBus
from yggdrasil.component import Component, attach
from yggdrasil.engine_host import EngineHost
from yggdrasil.material_loader import MaterialLoader
from yggdrasil.mob_loader import MobLoader
from yggdrasil.node_loader import NodeLoader
from yggdrasil.npc_loader import NpcLoader
from yggdrasil.npc_spawn import spawn_npc
from yggdrasil.object_loader import ObjectLoader
from yggdrasil.recipe_loader import RecipeLoader
from yggdrasil.room_loader import RoomLoader
from yggdrasil.speech_loader import SpeechLoader
from yggdrasil.tag_store import TagStore
from yggdrasil.tick import TickGenerator
from yggdrasil.zone_manifest import ZoneManifest


WORLD_ROOT = ENGINE_ROOT / "data" / "world"
VNUM = re.compile(r"^[RMONAES]01\d{2}\d{2}\d{2}\d{4}$")


class WorldExpansionTests(unittest.TestCase):
    def setUp(self) -> None:
        self.manifest = json.loads((WORLD_ROOT / "world_manifest.json").read_text(encoding="utf-8"))

    def test_twenty_playable_zones_are_registered(self) -> None:
        zones = self.manifest["zones"]
        self.assertEqual(20, len(zones))
        self.assertEqual("01/01/01/01", self.manifest["limbo"])
        self.assertEqual(20, len({zone["path"] for zone in zones}))
        self.assertEqual(
            [f"01/01/01/{zone:02d}" for zone in range(2, 22)],
            [zone["path"] for zone in zones],
        )
        self.assertTrue(all(zone["continent"] == "Thariel" for zone in zones))
        self.assertTrue(all(zone["region"] == "Marca de Sarn" for zone in zones))

    def test_zone_rooms_use_valid_vnums_and_have_bidirectional_paths(self) -> None:
        all_rooms: dict[str, dict] = {}
        for zone in self.manifest["zones"]:
            path = WORLD_ROOT / zone["path"] / "rooms.json"
            rooms = json.loads(path.read_text(encoding="utf-8"))["rooms"]
            self.assertGreaterEqual(len(rooms), 8)
            all_rooms.update(rooms)
            for room_vnum in rooms:
                self.assertRegex(room_vnum, VNUM)
                self.assertNotEqual("R010101010001", room_vnum)
                self.assertIn("lore", rooms[room_vnum])
                self.assertIn("Environment", rooms[room_vnum]["components"])

        inverse = {"north": "south", "south": "north", "east": "west", "west": "east"}
        for room_vnum, room in all_rooms.items():
            for direction, target in room.get("exits", {}).items():
                if target in all_rooms and direction in inverse:
                    self.assertEqual(room_vnum, all_rooms[target]["exits"].get(inverse[direction]))

    def test_every_zone_has_content_and_spawn_manifest(self) -> None:
        for zone in self.manifest["zones"]:
            root = WORLD_ROOT / zone["path"]
            for filename in ("zone.json", "objects.json", "materials.json", "nodes.json", "mobs.json", "recipes.json"):
                self.assertTrue((root / filename).exists(), f"{zone['path']} sem {filename}")
            spawn = json.loads((root / "zone.json").read_text(encoding="utf-8"))["spawn"]
            self.assertEqual({"mob", "node", "npc"}, {entry["type"] for entry in spawn})
            materials = json.loads((root / "materials.json").read_text(encoding="utf-8"))["materials"]
            self.assertGreaterEqual(len(materials), 3)
            for material_vnum, material in materials.items():
                self.assertRegex(material_vnum, VNUM)
                self.assertEqual("A", material_vnum[0])
                self.assertTrue(material.get("category"))
                self.assertIn("flavor", material)
                self.assertTrue(material.get("tags"))
            recipes = json.loads((root / "recipes.json").read_text(encoding="utf-8"))["recipes"]
            self.assertGreaterEqual(len(recipes), 1)
            for recipe_vnum, recipe in recipes.items():
                self.assertRegex(recipe_vnum, VNUM)
                self.assertEqual("E", recipe_vnum[0])
                self.assertEqual(recipe_vnum, recipe["vnum"])
                self.assertEqual(recipe_vnum, recipe["id"])
                self.assertTrue(recipe.get("legacy_ids"))
                self.assertGreaterEqual(len(recipe["inputs"]), 3)
                self.assertEqual("worldwide", recipe["ingredient_policy"]["scope"])
                self.assertEqual("category", recipe["ingredient_policy"]["matching"])
                self.assertTrue(all(entry.get("category") and entry.get("role") for entry in recipe["inputs"]))
                self.assertTrue(all(not entry.get("allowed_vnums") for entry in recipe["inputs"]))
                self.assertIn(recipe["default_style"], recipe["styles"])
            if root.name == "02":
                self.assertGreaterEqual(len(json.loads((root / "rooms.json").read_text(encoding="utf-8"))["rooms"]), 48)
                sword = recipes["E010101020002"]
                self.assertEqual([5, 1, 1, 1], [entry["qty"] for entry in sword["inputs"]])
                self.assertEqual(["metal", "wood", "leather", "gem"], [entry["category"] for entry in sword["inputs"]])
                self.assertIn("elfic_longblade", sword["styles"])
            objects = json.loads((root / "objects.json").read_text(encoding="utf-8"))["objects"]
            craftable_outputs = {
                obj["vnum"] for obj in objects.values()
                if "crafted" in obj.get("tags", []) or "recipe-capable" in obj.get("tags", [])
            }
            recipe_outputs = {recipe["output"]["vnum"] for recipe in recipes.values()}
            self.assertTrue(craftable_outputs.issubset(recipe_outputs))
            nodes = json.loads((root / "nodes.json").read_text(encoding="utf-8"))["nodes"]
            self.assertTrue({"gatherable", "station"}.issubset({node["kind"] for node in nodes.values()}))
            if root.name == "21":
                corruption_nodes = [node for node in nodes.values() if node.get("angra_corruption")]
                self.assertEqual(1, len(corruption_nodes))
                self.assertEqual(12, corruption_nodes[0]["angra_corruption"]["amount"])
                self.assertEqual("obsidiana_de_khar", corruption_nodes[0]["angra_corruption"]["source"])

    def test_valedouro_has_recurring_civilians_guards_and_local_threats(self) -> None:
        """Slice 3 (2026-09-05): recorrentes separam-se em NPC (civis/guarda)
        e MOB (hostis). Cada um mora no seu arquivo e tem seu spawn."""
        root = WORLD_ROOT / "01/01/01/02"
        mobs = json.loads((root / "mobs.json").read_text(encoding="utf-8"))["mobs"]
        npcs = json.loads((root / "npcs.json").read_text(encoding="utf-8"))["npcs"]
        spawns = json.loads((root / "zone.json").read_text(encoding="utf-8"))["spawn"]
        mob_spawn_by_vnum = {entry["vnum"]: entry for entry in spawns if entry["type"] == "mob"}
        npc_spawn_by_vnum = {entry["vnum"]: entry for entry in spawns if entry["type"] == "npc"}

        # Recorrentes separam: NPC civís (recorrentes, mas imortais)
        npc_recurring = {
            "N010101020019", "N010101020020", "N010101020021", "N010101020022",
            "N010101020023", "N010101020029",
        }
        # MOB recorrentes: inclui hostis (024, 026-028) E não-hostis (025: cão de rua)
        mob_recurring = {
            "M010101020024", "M010101020025", "M010101020026",
            "M010101020027", "M010101020028",
        }
        self.assertTrue(npc_recurring.issubset(npcs))
        self.assertTrue(mob_recurring.issubset(mobs))
        self.assertTrue(all("recurring" in npcs[vnum]["tags"] for vnum in npc_recurring))
        self.assertTrue(all("recurring" in mobs[vnum]["tags"] for vnum in mob_recurring))
        self.assertTrue(npc_recurring.issubset(npc_spawn_by_vnum))
        self.assertTrue(mob_recurring.issubset(mob_spawn_by_vnum))

        # Hostilidade: NPC é sempre não-hostil; MOBs hostis (024, 026-028) são
        # hostis; MOB 025 (cão de rua) é não-hostil.
        self.assertTrue(all(npcs[vnum].get("is_hostile") in (False, None) for vnum in npc_recurring))
        mob_hostile = {"M010101020024", "M010101020026", "M010101020027", "M010101020028"}
        mob_non_hostile = {"M010101020025"}
        self.assertTrue(all(mobs[vnum]["is_hostile"] for vnum in mob_hostile))
        self.assertTrue(all(not mobs[vnum]["is_hostile"] for vnum in mob_non_hostile))
        # NPCs (civis) têm is_attackable=False
        self.assertTrue(all(npcs[vnum].get("is_attackable") is False for vnum in npc_recurring))
        # Spawns de NPC/MOB preservam qty/rooms originais
        self.assertEqual(2, npc_spawn_by_vnum["N010101020019"]["qty"])
        self.assertIn("R010101020001", npc_spawn_by_vnum["N010101020019"]["rooms"])
        self.assertEqual(3, mob_spawn_by_vnum["M010101020026"]["qty"])
        self.assertEqual(["R010101020040"], mob_spawn_by_vnum["M010101020028"]["rooms"])

    def test_valedouro_declara_falas_s_e_comercio_sem_texto_nos_mobs(self) -> None:
        root = WORLD_ROOT / "01/01/01/02"
        speeches = json.loads((root / "speeches.json").read_text(encoding="utf-8"))["speeches"]
        mobs = json.loads((root / "mobs.json").read_text(encoding="utf-8"))["mobs"]
        npcs = json.loads((root / "npcs.json").read_text(encoding="utf-8"))["npcs"]
        loader = SpeechLoader(ENGINE_ROOT / "data")

        for vnum, speech in speeches.items():
            self.assertRegex(vnum, VNUM)
            self.assertEqual("S", vnum[0])
            self.assertEqual(vnum, speech["vnum"])
            self.assertTrue(speech.get("opening"))
            self.assertIsNotNone(loader.get(vnum))
        # Slice 3 (2026-09-05): civis com fala migraram pra npcs.json.
        for npc_vnum in {"N010101020019", "N010101020020", "N010101020021", "N010101020022", "N010101020023"}:
            self.assertIn("speech", npcs[npc_vnum])
            self.assertIn(npcs[npc_vnum]["speech"], speeches)
            self.assertNotIn("dialogue", npcs[npc_vnum])
        merchant_speech = speeches[npcs["N010101020021"]["speech"]]
        service = merchant_speech["services"]["street_stall"]
        self.assertEqual("shop", service["kind"])
        self.assertTrue(service["buyback"])
        self.assertTrue(all(offer["object"].startswith("O01010102") for offer in service["offers"]))

        recipes = json.loads((root / "recipes.json").read_text(encoding="utf-8"))["recipes"]
        materials = json.loads((root / "materials.json").read_text(encoding="utf-8"))["materials"]
        # Slice 3 (2026-09-05): artesãos (Beren Dobraferro, Ilyon Merê) migraram
        # pra npcs.json (são NPCs imortais com ofício, não MOBs).
        for npc_vnum, service_id, output in (
            ("N010101020030", "forge_counter", "O010101020009"),
            ("N010101020014", "apothecary_counter", "O010101020010"),
        ):
            artisan = npcs[npc_vnum]
            self.assertIn("artisan", artisan)
            self.assertIn(service_id, artisan["artisan"]["services"])
            artisan_speech = speeches[artisan["speech"]]
            crafted_service = artisan_speech["services"][service_id]
            self.assertEqual("crafted_shop", crafted_service["kind"])
            job = crafted_service["production"][0]
            self.assertEqual(output, job["output"])
            self.assertIn(job["recipe"], recipes)
            self.assertEqual(len(recipes[job["recipe"]]["inputs"]), len(job["supplies"]))
            self.assertEqual(
                {entry["vnum"] for entry in job["supplies"]},
                set(job["slot_choices"].values()),
            )
            self.assertGreaterEqual(job["cadence_cycles"], 1)
            self.assertGreaterEqual(job["stock_target"], 1)
            self.assertGreaterEqual(job["order_cycles"], 1)
            for supply in job["supplies"]:
                self.assertIn(supply["vnum"], materials)
                self.assertGreater(supply["quantity"], 0)

    def test_dialogo_do_mercador_abre_comercio_declarativo_e_compra_provisao(self) -> None:
        from yggdrasil.mob_spawn import spawn_mob

        class Host:
            def __init__(self, midas: MidasEngine) -> None:
                self.midas = midas

            def get(self, name: str):
                return self.midas if name == "midas" else None

        tags = TagStore()
        data_root = ENGINE_ROOT / "data"
        manifest = ZoneManifest.load_all(data_root)
        mob_loader = MobLoader(data_root, manifest=manifest)
        npc_loader = NpcLoader(data_root, manifest=manifest)
        object_loader = ObjectLoader(data_root)
        midas = MidasEngine({"starting_copper": 40}, EventBus(), tags, object_loader)
        # Slice 3: mercador ambulante é NPC (imortal), não MOB.
        merchant = npc_loader.get("N010101020021")
        self.assertIsNotNone(merchant)
        spawn_npc(tags, merchant, room="R010101020001", entity_id="N010101020021")

        session = PlayerSession.__new__(PlayerSession)
        session._tag_store = tags
        session.entity_id = "PTEST_SPEECH_SHOP"
        session.current_room = "R010101020001"
        session.lang = "pt"
        session._mob_loader = mob_loader
        session._npc_loader = npc_loader  # Slice 3: mercador é NPC
        session._object_loader = object_loader
        session._material_loader = None
        session._speech_loader = SpeechLoader(data_root)
        session.dialogue_context = None
        session.craft_state = None
        session.pick = lambda value, lang: value.get(lang) or value.get("pt") or value.get("en") if isinstance(value, dict) else str(value)
        session.t = lambda key: key
        lines: list[str] = []

        async def capture(text: str) -> None:
            lines.append(text)

        session.write_line = capture
        inv_mod.Inventory.init(tags, session.entity_id)
        registry = CommandRegistry()
        register_world(registry, host=Host(midas))

        asyncio.run(registry.dispatch(session, "falar mercador ambulante 1"))
        self.assertEqual("street_stall", session.dialogue_context["service"])
        self.assertTrue(any("pão do dique" in line for line in lines))
        asyncio.run(registry.dispatch(session, "comprar pão"))
        self.assertEqual(37, midas.balance(session.entity_id))
        self.assertEqual("O010101020006", inv_mod.Inventory.get_items(tags, session.entity_id)[0]["vnum"])

    def test_carregadores_resolvem_conteudo_na_arvore_vnum_da_marca_de_sarn(self) -> None:
        data_root = ENGINE_ROOT / "data"
        manifest = ZoneManifest.load_all(data_root)
        room_loader = RoomLoader(data_root)
        node_loader = NodeLoader(data_root, manifest=manifest)
        material_loader = MaterialLoader(data_root)
        object_loader = ObjectLoader(data_root)
        recipe_loader = RecipeLoader(data_root)

        self.assertIn("01/01/01/21", manifest.all_zones())
        self.assertEqual("Portão do Dique", room_loader.get("R010101020001")["name"]["pt"])
        zone = room_loader.zone_for_room("R010101020001")
        self.assertIsNotNone(zone)
        self.assertEqual("Valedouro", zone["zone_name"]["pt"])
        self.assertEqual("01/01/01/02", zone["zone_path"])
        context = room_loader.location_context("R010101020001")
        self.assertEqual("R010101020001", context["room_id"])
        self.assertEqual("Portão do Dique", context["room_name"]["pt"])
        self.assertEqual("Valedouro", context["zone_name"]["pt"])
        self.assertEqual("Dique de Valedouro", context["district_name"])
        self.assertEqual(
            ["N010101210801"],
            [node["vnum"] for node in node_loader.get_in_room("R010101210003")],
        )
        self.assertEqual("crystal", material_loader.get("A010101210001")["category"])
        self.assertEqual("kit de vigia", object_loader.get("O010101020001")["name"]["pt"])

        recipe = recipe_loader.get("E010101020001")
        self.assertIsNotNone(recipe)
        self.assertEqual("E010101020001", recipe["vnum"])
        self.assertEqual("O010101020001", recipe["output"]["vnum"])
        self.assertEqual(recipe, recipe_loader.get("sarn_02_oficio"))

    def test_sessao_anuncia_apenas_a_travessia_para_outra_zona(self) -> None:
        session = PlayerSession.__new__(PlayerSession)
        session._room_loader = RoomLoader(ENGINE_ROOT / "data")
        session.current_room = "R010101020001"
        session.lang = "pt"
        messages: list[str] = []

        async def capture(message: str) -> None:
            messages.append(message)

        session.write_line = capture  # type: ignore[method-assign]
        asyncio.run(session._announce_zone_transition("R010101010001"))
        self.assertEqual(1, len(messages))
        self.assertIn("O horizonte se altera", messages[0])
        self.assertIn("Valedouro", messages[0])

        asyncio.run(session._announce_zone_transition("R010101020002"))
        self.assertEqual(1, len(messages))

    def test_receita_interzonal_aceita_material_de_outra_zona_da_mesma_categoria(self) -> None:
        tags, player = TagStore(), "PTEST_REGIONAL_CRAFT"
        character.init_character(tags, player)
        skills.init_skills(tags, player)
        inv_mod.Inventory.init(tags, player)

        recipe = {
            "id": "E010101020001", "vnum": "E010101020001", "legacy_ids": ["kit_vigia"], "level_min": 1, "skill_required": "craft", "skill_min": 0,
            "difficulty": 1, "station_required": "sarn-station-02", "tool_required": "workknife",
            "ingredient_policy": {"scope": "worldwide", "matching": "category", "provenance": "metadata_only"},
            "effects": {"damage": 2, "fire_resist": 2},
            "inputs": [
                {"slot": "madeira", "role": "primary", "category": "wood", "qty": 1, "weight": 1.0},
                {"slot": "resina", "role": "secondary", "category": "reagent", "qty": 1, "weight": 0.5},
            ],
            "primary_slot": "madeira", "output": {"vnum": "O010101020001", "qty": 1},
        }

        class RecipeLoader:
            def get(self, recipe_ref: str) -> dict | None:
                return recipe if recipe_ref in ("E010101020001", "kit_vigia") else None

        class MaterialLoader:
            def get(self, material_vnum: str) -> dict | None:
                if material_vnum == "A010101020001":
                    return {"vnum": material_vnum, "category": "wood", "name": {"pt": "madeira de brasa"}, "effects": {"damage": 1}, "origin": {"zone": 2}}
                if material_vnum == "A010101030001":
                    return {"vnum": material_vnum, "category": "wood", "name": {"pt": "madeira de vale"}, "effects": {"damage": 3, "water_resist": 1}, "origin": {"zone": 3}}
                if material_vnum == "A010101050002":
                    return {"vnum": material_vnum, "category": "reagent", "name": {"pt": "resina de sal"}, "effects": {"damage": 1, "water_resist": 3}, "origin": {"zone": 5}}
                return None

        class Objects:
            def get(self, object_vnum: str) -> dict | None:
                if object_vnum == "O010101020001":
                    return {"vnum": object_vnum, "is_stackable": True, "effects": {"damage": 99}, "weight": 1}
                return None

        class Nodes:
            def get_in_room(self, room_vnum: str) -> list[dict]:
                return [{"kind": "station", "tags": ["sarn-station-02"], "tools_provided": ["workknife"]}]

        self.assertTrue(inv_mod.Inventory.add_item(
            tags, player, "A010101030001", 1, is_stackable=True, object_loader=Objects(),
        ))
        self.assertTrue(inv_mod.Inventory.add_item(
            tags, player, "A010101050002", 1, is_stackable=True, object_loader=Objects(),
        ))
        result = try_craft(
            tags, player, "E010101020001", {"madeira": "A010101030001", "resina": "A010101050002"}, "R010101020004",
            node_loader=Nodes(), recipe_loader=RecipeLoader(), material_loader=MaterialLoader(), object_loader=Objects(),
            skill_check_fn=lambda _skill, _difficulty: ("success", 20), xp_per_success=1, xp_per_critical=2, xp_per_narrow=0,
            quality_rng=lambda: 0.0,
        )

        self.assertTrue(result["ok"])
        self.assertEqual("A010101030001", result["used"][0][0])
        self.assertEqual({"damage": 5.5, "fire_resist": 2, "water_resist": 2.5}, result["effects"])
        crafted = inv_mod.Inventory.get_crafted_item(tags, player, result["crafted_id"])
        self.assertEqual(result["effects"], crafted["effects"])
        self.assertEqual("E010101020001", result["recipe_vnum"])
        self.assertEqual("E010101020001", crafted["metadata"]["recipe_vnum"])
        self.assertEqual({"zone": 3}, crafted["metadata"]["ingredients"][0]["origin"])
        self.assertEqual({"zone": 5}, crafted["metadata"]["ingredients"][1]["origin"])

    def test_espada_longa_aplica_estilo_conhecido_sobre_materiais_e_receita(self) -> None:
        tags, player = TagStore(), "PTEST_LONGSWORD_STYLE"
        character.init_character(tags, player)
        skills.init_skills(tags, player)
        inv_mod.Inventory.init(tags, player)
        tags.set(player, "component.Skills.forge", 20)
        self.assertTrue(skills.learn_craft_style(tags, player, "elfic_longblade"))
        recipe = {
            "id": "E010101020002", "vnum": "E010101020002", "level_min": 1,
            "skill_required": "forge", "skill_min": 0, "difficulty": 1,
            "station_required": "sarn-station-02", "tool_required": "forge_hammer",
            "effects": {"damage": 3, "armor_penetration": 0.5},
            "inputs": [
                {"slot": "metal", "category": "metal", "qty": 5, "weight": 1.0},
                {"slot": "madeira", "category": "wood", "qty": 1, "weight": 0.25},
                {"slot": "couro", "category": "leather", "qty": 1, "weight": 0.25},
                {"slot": "gema", "category": "gem", "qty": 1, "weight": 0.5},
            ],
            "primary_slot": "metal", "output": {"vnum": "O010101020003", "qty": 1},
            "default_style": "sarn_standard",
            "styles": {
                "sarn_standard": {"id": "sarn_standard", "effects": {}, "effect_multipliers": {}},
                "elfic_longblade": {
                    "id": "elfic_longblade", "name": {"pt": "Lâmina longa élfica"},
                    "name_suffix": "élfica", "description_append": {"pt": "A escola élfica privilegia precisão."},
                    "effect_multipliers": {"damage": 1.2, "armor_penetration": 1.15, "magic": 1.3},
                    "effects": {"accuracy": 2, "magic": 1},
                },
            },
        }

        material_data = {
            "A010101130001": {"category": "metal", "name": {"pt": "ferro rubro"}, "effects": {"damage": 2}, "origin": {"zone": 13}},
            "A010101070001": {"category": "wood", "name": {"pt": "madeira de tior"}, "effects": {"armor_bonus": 1}, "origin": {"zone": 7}},
            "A010101100001": {"category": "leather", "name": {"pt": "pele de enguia"}, "effects": {"armor_bonus": 2}, "origin": {"zone": 10}},
            "A010101190001": {"category": "gem", "name": {"pt": "pérola cinzenta"}, "effects": {"magic": 3}, "origin": {"zone": 19}},
        }

        class RecipeLoader:
            def get(self, recipe_ref: str) -> dict | None:
                return recipe if recipe_ref == "E010101020002" else None

        class Materials:
            def get(self, material_vnum: str) -> dict | None:
                return material_data.get(material_vnum)

        class Objects:
            def get(self, object_vnum: str) -> dict | None:
                return {"vnum": object_vnum, "is_stackable": False, "effects": {}} if object_vnum == "O010101020003" else None

        class Nodes:
            def get_in_room(self, room_vnum: str) -> list[dict]:
                return [{"kind": "station", "tags": ["sarn-station-02"], "tools_provided": ["forge_hammer"]}]

        for vnum, quantity in (("A010101130001", 5), ("A010101070001", 1), ("A010101100001", 1), ("A010101190001", 1)):
            self.assertTrue(inv_mod.Inventory.add_item(tags, player, vnum, quantity, is_stackable=True, object_loader=Objects()))
        result = try_craft(
            tags, player, "E010101020002",
            {"metal": "A010101130001", "madeira": "A010101070001", "couro": "A010101100001", "gema": "A010101190001"},
            "R010101020004", "elfic_longblade", node_loader=Nodes(), recipe_loader=RecipeLoader(), material_loader=Materials(), object_loader=Objects(),
            skill_check_fn=lambda _skill, _difficulty: ("success", 20), xp_per_success=1, xp_per_critical=2, xp_per_narrow=0,
            quality_rng=lambda: 0.0,
        )

        self.assertTrue(result["ok"])
        self.assertEqual("elfic_longblade", result["style_id"])
        self.assertEqual({"damage": 6, "armor_penetration": 0.575, "armor_bonus": 0.75, "magic": 2.95, "accuracy": 2}, result["effects"])
        crafted = inv_mod.Inventory.get_crafted_item(tags, player, result["crafted_id"])
        self.assertTrue(crafted["name"].endswith("élfica"))
        self.assertEqual("elfic_longblade", crafted["metadata"]["style_id"])
        self.assertEqual({13, 7, 10, 19}, {item["origin"]["zone"] for item in crafted["metadata"]["ingredients"]})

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
        self.assertIn('listen_to = ["angra_corruption_apply"]', engines_toml)
        tags = TagStore()
        kairos = KairosEngine({"phase_ticks": 2}, EventBus(), tags)
        asyncio.run(kairos.on_tick(6))
        self.assertEqual("night", tags.get("WORLD", "kairos.phase"))

    def test_calendario_de_aetherion_tem_treze_meses_sete_estacoes_e_duas_luas(self) -> None:
        self.assertEqual(13, len(MONTHS))
        self.assertEqual(28, DAYS_PER_MONTH)
        self.assertEqual(7, len(SEASONS))
        first = derive_state(0)
        self.assertEqual((1, "Elarin", "ashfall"), (first["year"], first["month_name"], first["season"]))
        second_month = derive_state(TICKS_PER_DAY * DAYS_PER_MONTH)
        self.assertEqual("Thaelor", second_month["month_name"])
        found_seasons = {derive_state(TICKS_PER_DAY * DAYS_PER_SEASON * index)["season"] for index in range(7)}
        self.assertEqual(set(SEASONS), found_seasons)
        self.assertEqual({"vael", "dusca"}, {first["moon_a_name"], first["moon_b_name"]})

    def test_jordh_publica_calendario_e_relogio_recupera_ticks_offline(self) -> None:
        tags = TagStore()
        jordh = JordhEngine({}, EventBus(), tags)
        asyncio.run(jordh.on_tick(TICKS_PER_DAY * DAYS_PER_SEASON * 4))
        calendar = json.loads(tags.get("WORLD", "jordh.calendar", "{}"))
        self.assertEqual("Longa Noite", calendar["seasonName"])
        self.assertEqual("Vael", calendar["moons"]["vael"]["name"])
        self.assertGreater(calendar["influences"]["food_consumption_multiplier"], 1.0)

    def test_tlaloc_publica_microclimas_por_sala_e_jordh_os_propaga(self) -> None:
        tags = TagStore()
        bus = EventBus()
        tlaloc = Tlaloc({}, bus, tags, room_loader=RoomLoader(ENGINE_ROOT / "data"))
        tags.set("WORLD", "jordh.calendar", json.dumps({"season": "highsun", "influences": {}}))
        asyncio.run(tlaloc.on_tick(1))
        published = json.loads(tags.get("WORLD", "tlaloc.zone_weather", "{}"))
        valedouro = published["01/01/01/02"]
        self.assertEqual(48, len(valedouro))
        self.assertGreater(len(set(valedouro.values())), 1)
        self.assertEqual(
            valedouro["R010101020001"],
            component.get(tags, "R010101020001", "Environment").get("weather"),
        )

        class EcologySpy:
            def __init__(self) -> None:
                self.zone_weather: dict[str, str] = {}
                self.season: tuple[str, float] | None = None

            def apply_zone_weather(self, weather_by_room: dict[str, str], _reactions: Reactions) -> None:
                self.zone_weather = weather_by_room

            def apply_seasonal_ecology(self, season: str, multiplier: float) -> None:
                self.season = (season, multiplier)

        ecology = EcologySpy()
        jordh = JordhEngine({}, bus, tags)
        jordh.set_interactions(ecology)
        asyncio.run(jordh.on_tick(1))
        self.assertEqual(valedouro, {room: ecology.zone_weather[room] for room in valedouro})
        self.assertEqual(jordh.describe(1)["season"], ecology.season[0])
        self.assertGreater(ecology.season[1], 0.0)

    def test_tlaloc_avanca_uma_etapa_por_vez_e_magia_pode_forcar_clima(self) -> None:
        tags, bus = TagStore(), EventBus()
        room = "R010101020001"
        tlaloc = Tlaloc(
            {"transition_interval_ticks": 1, "forecast_ticks": 1},
            bus, tags, room_loader=None,
        )
        tlaloc.room_vnum = room
        tlaloc._room_sectors = {room: "heart"}
        tags.set("WORLD", "jordh.calendar", json.dumps({"season": "ashfall", "influences": {}}))

        asyncio.run(tlaloc.on_tick(1))
        self.assertEqual("heat_haze", tlaloc.weather_for_room(room))
        asyncio.run(tlaloc.on_tick(2))
        # A previsão já pede tempestade, mas a cadeia exige passar pela chuva.
        self.assertEqual("rain", tlaloc.weather_for_room(room))
        self.assertNotEqual("storm", tlaloc.weather_for_room(room))
        self.assertEqual("rain", json.loads(tags.get("WORLD", "tlaloc.weather_state", "{}"))[room])

        asyncio.run(tlaloc.on_event({
            "type": "weather_force", "tick": 3,
            "payload": {"magical": True, "weather_force": "storm", "room": room},
        }))
        self.assertEqual("storm", tlaloc.weather_for_room(room))

    def test_interactions_aplica_clima_local_e_pressao_sazonal_por_node(self) -> None:
        interactions = Interactions({}, EventBus(), TagStore())
        interactions._state = {
            "N010101020001": {"room": "R010101020001", "kind": "tree", "current_resource": 0, "cap": 10},
            "N010101020002": {"room": "R010101020009", "kind": "herb", "current_resource": 0, "cap": 10},
        }
        reactions = Reactions(ENGINE_ROOT / "data" / "jordh" / "reactions.json")
        interactions.apply_zone_weather({"R010101020001": "storm", "R010101020009": "rain"}, reactions)
        interactions.apply_seasonal_ecology("longnight", 0.48)
        self.assertEqual(0.0, interactions.get_weather_multiplier("N010101020001"))
        self.assertEqual(1.0, interactions.get_weather_multiplier("N010101020002"))
        self.assertEqual(0.48, interactions.get_state("N010101020001")["_season_multiplier"])
        self.assertAlmostEqual(0.216, interactions.get_state("N010101020002")["_season_multiplier"])

    def test_izanami_separa_corpo_e_alma_preserva_esferas_e_ressuscita_no_templo(self) -> None:
        tags = TagStore()
        bus = EventBus()
        player = "P_herdeiro"
        character.init_character(tags, player)
        component.attach(tags, player, Component(name="Health", tags={"hp": 0, "max_hp": 80, "regen": 0}))
        component.attach(tags, player, Component(name="Inventory", tags={"body_slots": 10, "body_weight": 50.0, "body_weight_current": 1.0, "items": '[{"vnum":"O010101020001","qty":1,"container":null}]', "containers": ""}))
        component.attach(tags, player, Component(name="CraftedItems", tags={"items": '[{"crafted_id":"crafted-1","vnum":"O010101020001","qty":1}]'}))
        init_mana(tags, player, max_mp=80)
        position_mod.set_position(tags, player, "R010101020003", tick=4)
        izanami = Izanami({"ghost_duration_ticks": 10}, bus, tags)
        asyncio.run(izanami._on_death({"target": player, "tick": 5, "payload": {"entity": player}}))

        self.assertEqual("R010101000001", position_mod.get_position(tags, player))
        corpse_id = get_corpse_for(tags, player)
        corpse = component.get(tags, corpse_id, "Corpse")
        self.assertEqual("R010101020016", corpse.get("room"))
        self.assertEqual("R010101020003", corpse.get("death_room"))
        self.assertEqual("", component.get(tags, player, "Inventory").get("items"))

        self.assertTrue(add_sphere(player, "strength")["ok"])
        self.assertEqual("evolved", add_sphere(player, "strength")["action"])
        self.assertEqual("evolved", add_sphere(player, "strength")["action"])
        self.assertEqual(0.12, get_sphere_bonuses(player)["physical_damage"])
        self.assertEqual(3, list_spheres(player)[0]["level"])
        self.assertTrue(add_sphere(player, "resistance")["ok"])
        self.assertEqual("evolved", add_sphere(player, "resistance")["action"])
        self.assertEqual("evolved", add_sphere(player, "resistance")["action"])
        self.assertTrue(add_sphere(player, "aether")["ok"])
        self.assertEqual("evolved", add_sphere(player, "aether")["action"])
        self.assertEqual("evolved", add_sphere(player, "aether")["action"])

        self.assertTrue(asyncio.run(izanami.resurrect_player(player, tick=8, method="magic", caster="P_clerigo")))
        self.assertEqual("R010101020016", position_mod.get_position(tags, player))
        self.assertEqual(90, component.get(tags, player, "Health").get("max_hp"))
        self.assertEqual(22, component.get(tags, player, "Health").get("hp"))
        self.assertEqual(90, component.get(tags, player, "Mana").get("max_mp"))
        self.assertEqual(22, component.get(tags, player, "Mana").get("mp"))
        self.assertIn("O010101020001", component.get(tags, player, "Inventory").get("items"))

    def test_izanami_decompoe_corpo_no_prazo_e_publica_contexto_da_sala(self) -> None:
        from engines.izanami.corpse import create_corpse

        tags, bus = TagStore(), EventBus()
        events: list[dict] = []

        async def capture(event: dict) -> None:
            events.append(event)

        bus.subscribe("corpse_decayed", capture)
        corpse_id = create_corpse(
            tags, of="MTEST_DECAY", killed_by="PTEST", room="R010101010003",
            tick=5, decay_in=2,
        )
        izanami = Izanami({"corpse_decay_ticks": 2}, bus, tags)
        asyncio.run(izanami.on_tick(6))
        self.assertIsNotNone(component.get(tags, corpse_id, "Corpse"))
        asyncio.run(izanami.on_tick(7))

        self.assertIsNone(component.get(tags, corpse_id, "Corpse"))
        self.assertEqual("R010101010003", events[0]["payload"]["room"])
        self.assertEqual("MTEST_DECAY", events[0]["payload"]["of"])
        self.assertEqual(corpse_id, events[0]["payload"]["corpse"])

    def test_esferas_modificam_os_consumidores_canônicos_sem_duplicar_estados(self) -> None:
        tags = TagStore()
        attacker, defender = "P_ESFERA_FORCA", "P_ALVO"
        for entity in (attacker, defender):
            character.init_character(tags, entity)
            component.attach(tags, entity, Component(name="Health", tags={"hp": 200, "max_hp": 200, "regen": 0}))
        component.attach(tags, attacker, Component(name="Weapon", tags={"damage_dice": "1d100", "damage_type": "slash", "speed": 5}))
        self.assertTrue(add_sphere(attacker, "strength")["ok"])
        self.assertEqual("evolved", add_sphere(attacker, "strength")["action"])
        self.assertEqual("evolved", add_sphere(attacker, "strength")["action"])
        with mock.patch("engines.ares.damage.roll_dice", return_value=100):
            damage = calculate_damage(tags, attacker, defender)
        self.assertEqual(112, damage["amount"])
        self.assertEqual(1.12, damage["sphere_physical_multiplier"])

        brave = "P_ESFERA_CORAGEM"
        character.init_character(tags, brave)
        self.assertTrue(add_sphere(brave, "courage")["ok"])
        self.assertEqual("evolved", add_sphere(brave, "courage")["action"])
        self.assertEqual("evolved", add_sphere(brave, "courage")["action"])
        corrupted = Angra({}, EventBus(), tags).apply_corruption(brave, amount=50, duration_seconds=30, now=1)
        self.assertEqual(44, corrupted["added"])

        scholar = "P_ESFERA_SABEDORIA"
        skills.init_skills(tags, scholar)
        self.assertTrue(add_sphere(scholar, "wisdom")["ok"])
        self.assertEqual("evolved", add_sphere(scholar, "wisdom")["action"])
        self.assertEqual("evolved", add_sphere(scholar, "wisdom")["action"])
        skills.add_xp(tags, scholar, "gather", 10)
        self.assertEqual(1.0, skills.get_xp(tags, scholar, "gather"))
        self.assertEqual(0.87912, bias_quality_roll(lambda: 0.999, 0.12))

    def test_hecate_ressuscita_por_efeito_declarativo_no_santuario(self) -> None:
        tags, bus = TagStore(), EventBus()
        caster, soul = "PTEST_RITUAL", "PTEST_ALMA"
        for entity, room in ((caster, "R010101020016"), (soul, "R010101020003")):
            character.init_character(tags, entity)
            attach(tags, entity, Component(name="Health", tags={"hp": 40, "max_hp": 40, "regen": 0}))
            position_mod.set_position(tags, entity, room, tick=0)
        init_mana(tags, caster, max_mp=80)

        class SoulSession:
            entity_id = soul
            web_session = {"displayName": "herdeiro"}

        class Sessions:
            @staticmethod
            def all():
                return [SoulSession()]

        async def cast_rite() -> None:
            izanami = Izanami({"ghost_duration_ticks": 10}, bus, tags)
            hecate = Hecate(
                {}, bus, tags, data_root=ENGINE_ROOT / "data",
                live_root=Path(TEST_LIVE_ROOT.name), session_registry=Sessions(),
            )
            bus.subscribe("death", izanami.on_event)
            bus.subscribe("spell_cast", izanami.on_event)
            await izanami.on_start()
            await bus.emit({"type": "death", "target": soul, "tick": 1, "payload": {"entity": soul}})
            self.assertEqual("R010101000001", position_mod.get_position(tags, soul))
            await hecate.on_start()
            await bus.emit({
                "type": "cast_attempt", "source": caster,
                "payload": {"caster": caster, "raw_input": "abjure aqua no alvo herdeiro"},
            })

        asyncio.run(cast_rite())
        self.assertEqual("R010101020016", position_mod.get_position(tags, soul))
        self.assertEqual(10, int(component.get(tags, soul, "Health").get("hp")))

    def test_izanami_reconstroi_alma_errante_pelo_manifesto_e_executa_comportamento(self) -> None:
        tags, bus = TagStore(), EventBus()
        data_root = ENGINE_ROOT / "data"
        manifest = ZoneManifest.load_all(data_root)
        rooms = RoomLoader(data_root)
        mobs = MobLoader(data_root, manifest)
        soul_id = "M010101000001"
        from yggdrasil.mob_spawn import spawn_mob

        spawn_mob(tags, mobs.get(soul_id) or {}, room="R010101000002", tick=1)
        izanami = Izanami(
            {"soul_behavior_interval_ticks": 1}, bus, tags,
            mob_loader=mobs, zone_manifest=manifest, room_loader=rooms,
        )

        async def cycle() -> None:
            await izanami._on_death({"target": soul_id, "tick": 4, "payload": {"entity": soul_id, "killer": "P_ghost"}})
            self.assertIsNone(component.get(tags, soul_id, "Mob"))
            self.assertEqual(12, tags.get("WORLD", f"izanami.soul_respawn.{soul_id}"))
            await izanami.on_tick(12)

        asyncio.run(cycle())
        mob = component.get(tags, soul_id, "Mob")
        self.assertIsNotNone(mob)
        self.assertEqual("flee", mob.get("soul_behavior"))
        self.assertEqual("evade", mob.get("intent"))
        self.assertNotEqual("R010101000002", position_mod.get_position(tags, soul_id))

    def test_qualidades_de_angra_respeitam_probabilidades_unicidade_e_divino(self) -> None:
        self.assertEqual("common", roll_normal(lambda: 0.0).key)
        self.assertEqual("uncommon", roll_normal(lambda: 0.50).key)
        self.assertEqual("rare", roll_normal(lambda: 0.85).key)
        self.assertEqual("epic", roll_normal(lambda: 0.95).key)
        self.assertEqual("legendary", roll_normal(lambda: 0.999).key)
        self.assertEqual(100.0, sum(BY_KEY[key].chance for key in ("common", "uncommon", "rare", "epic", "legendary")))

        recipe_vnum = "E010101020002"
        self.assertEqual("masterpiece", select_crafted_quality(recipe_vnum, lambda: 0.0, allow_masterpiece=True).key)
        self.assertTrue(claim_masterpiece(recipe_vnum, "N010101020003", "Mestre Forjador", "craf_test"))
        self.assertEqual("Mestre Forjador", masterpiece_record(recipe_vnum)["creator_name"])
        self.assertFalse(claim_masterpiece(recipe_vnum, "PTEST", "Jogador", "craf_second"))
        self.assertNotEqual("masterpiece", select_crafted_quality(recipe_vnum, lambda: 0.0, allow_masterpiece=True).key)
        with self.assertRaises(PermissionError):
            validate_divine_grant("divine", admin_event=False)
        self.assertEqual("divine", validate_divine_grant("divine", admin_event=True).key)

        tags = TagStore()
        angra = Angra({}, EventBus(), tags, object_loader=ObjectLoader(ENGINE_ROOT / "data"))
        angra._quality_rng = lambda: 0.999
        spawned = angra.spawn_item("PQUALITY", "O010101020001")
        self.assertTrue(spawned["ok"])
        self.assertEqual("legendary", spawned["quality"])
        save_json("admin/controls.json", {"quality": {"spawn": False, "craft": True, "masterpiece": True}})
        common_spawn = angra.spawn_item("PQUALITY", "O010101020001")
        self.assertTrue(common_spawn["ok"])
        self.assertEqual("common", common_spawn["quality"])
        divine = angra.grant_divine_item("PQUALITY", "O010101020001", event_id="aurora-001", admin_event=True)
        self.assertTrue(divine["ok"])
        self.assertEqual("divine", divine["quality"])

    def test_controles_persistidos_pausam_motor_sem_apagar_estado(self) -> None:
        class ControlledEngine:
            name = "angra"
            def __init__(self) -> None: self.ticks = 0
            async def on_start(self) -> None: return None
            async def on_stop(self) -> None: return None
            async def on_event(self, event: dict) -> None: return None
            async def on_tick(self, tick_number: int) -> None: self.ticks += 1

        save_json("admin/controls.json", {"engines": {"angra": False}, "quality": {"spawn": True, "craft": True, "masterpiece": True}})
        host, engine = EngineHost(EventBus()), ControlledEngine()
        host.register(engine)
        asyncio.run(host.tick_all(1))
        self.assertEqual(0, engine.ticks)
        save_json("admin/controls.json", {"engines": {"angra": True}})
        asyncio.run(host.tick_all(2))
        self.assertEqual(1, engine.ticks)

        save_json("world/test-calendar.json", {"tick": 12, "saved_at": 100.0})
        clock = TickGenerator(EventBus(), interval_seconds=3, state_path="world/test-calendar.json", clock=lambda: 115.0)
        clock._recover_offline_ticks()
        self.assertEqual(17, clock.tick_number)
        persisted = load_json("world/test-calendar.json", {})
        self.assertEqual(5, persisted["recovered_ticks"])

    def test_athena_define_intencao_para_npc_posicionado(self) -> None:
        tags = TagStore()
        attach(tags, "MTEST_GUARD", Component(name="Position", tags={"room": "R010101020001"}))
        athena = AthenaEngine({"decision_interval_ticks": 4}, EventBus(), tags)
        asyncio.run(athena.on_tick(4))
        self.assertEqual("guard", tags.get("MTEST_GUARD", "athena.intent"))
        asyncio.run(athena.on_tick(12))
        self.assertEqual("patrol", tags.get("MTEST_GUARD", "athena.intent"))

    def test_athena_mantem_artesao_no_posto_sem_allow_roam_explicito(self) -> None:
        tags = TagStore()
        artisan, counter = "MTEST_ARTISAN", "R010101020014"
        attach(tags, artisan, Component(name="Position", tags={"room": counter}))
        attach(tags, artisan, Component(name="Mob", tags={
            "civic_role": "artisan",
            "agenda": json.dumps({"day": ["R010101020001"], "night": [counter]}),
        }))
        athena = AthenaEngine({"decision_interval_ticks": 1}, EventBus(), tags)

        asyncio.run(athena.on_tick(4))

        self.assertEqual(counter, tags.get(artisan, "component.Position.room"))
        self.assertEqual("stationary", tags.get(artisan, "athena.intent"))

    def test_spawn_de_sala_nao_clona_npc_unico_ja_existente(self) -> None:
        # Slice 3 (2026-09-05): artesão (Ilyon Merê) é NPC imortal, não MOB.
        data_root = ENGINE_ROOT / "data"
        npc_loader = NpcLoader(data_root, manifest=ZoneManifest.load_all(data_root))
        artisan = npc_loader.get("N010101020014")
        self.assertIsNotNone(artisan)

        class SingleArtisanLoader:
            @staticmethod
            def spawn_entries_in_room(room: str):
                return [(artisan, 1)]

        tags = TagStore()
        first = spawn_npcs_in_room(SingleArtisanLoader(), tags, "R010101020014", tick=1)
        position_mod.set_position(tags, "N010101020014", "R010101020001", tick=2)
        second = spawn_npcs_in_room(SingleArtisanLoader(), tags, "R010101020014", tick=3)

        self.assertEqual(["N010101020014"], first)
        self.assertEqual([], second)
        # NPC não tem Health (é imortal)
        self.assertFalse(component.has(tags, "N010101020014", "Health"))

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
        attach(tags, caster, Component(name="Position", tags={"room": "R010101020001"}))
        init_mana(tags, caster, max_mp=80)
        attach(tags, hostile, Component(name="Health", tags={"hp": 30, "max_hp": 30}))
        attach(tags, hostile, Component(name="Position", tags={"room": "R010101020001"}))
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
        self.assertEqual(hostile, component.get(tags, caster, "Combat").get("target_id"))
        self.assertEqual(caster, component.get(tags, hostile, "Combat").get("target_id"))

    def test_morte_de_espectro_materializa_cadaver_com_loot_de_esfolamento(self) -> None:
        from yggdrasil.mob_spawn import spawn_mob

        tags, bus = TagStore(), EventBus()
        data_root = ENGINE_ROOT / "data"
        specter = spawn_mob(
            tags,
            MobLoader(data_root).get("M010101010001") or {},
            room="R010101010003",
            tick=7,
        )
        self.assertIsNotNone(specter)
        self.assertTrue(any(
            item["vnum"] == "A010101010007"
            for item in inv_mod.Inventory.get_items(tags, str(specter))
        ))
        izanami = Izanami({}, bus, tags)

        async def die() -> None:
            await izanami._on_death({
                "type": "death",
                "target": str(specter),
                "tick": 8,
                "payload": {"entity": str(specter), "killer": "PTEST_MAGE"},
            })

        asyncio.run(die())
        corpse_id = get_corpse_for(tags, str(specter))
        self.assertIsNotNone(corpse_id)
        corpse = corpse_metadata(tags, str(corpse_id))
        self.assertEqual("R010101010003", corpse["room"])
        self.assertEqual("R010101010003", position_mod.get_position(tags, str(corpse_id)))
        possessions = json.loads(corpse["possessions"])
        carried = json.loads(possessions["inventory"]["items"])
        self.assertTrue(any(item["vnum"] == "A010101010007" for item in carried))
        self.assertTrue((MobLoader(data_root).get("M010101010001") or {})["gather_on_corpse"]["enabled"])

    def test_esfolar_espectro_premia_o_loot_declarado_no_cadaver(self) -> None:
        from engines.angra.gather import try_skin
        from yggdrasil.character import init_character
        from yggdrasil.skills import init_skills

        tags, player = TagStore(), "PTEST_SKINNER"
        data_root = ENGINE_ROOT / "data"
        object_loader = ObjectLoader(data_root)
        init_character(tags, player)
        init_skills(tags, player)
        skills = component.get(tags, player, "Skills")
        self.assertIsNotNone(skills)
        skills.tags["skin"] = 1
        component.attach(tags, player, skills)
        inv_mod.Inventory.init(tags, player)
        # A faca de esfolar (O010101010011) tem tool: "skin" — é o que o
        # espectro exige (M010101010001.gather_on_corpse.actions.skin.tool_required).
        self.assertTrue(inv_mod.Inventory.add_item(
            tags, player, "O010101010011", is_stackable=False, object_loader=object_loader,
        ))

        result = try_skin(
            tags, player, "M010101010001",
            mob_loader=MobLoader(data_root), material_loader=MaterialLoader(data_root),
            object_loader=object_loader, skill_check_fn=lambda _level: ("success", 100),
            xp_per_success=2, xp_per_critical=4, xp_per_narrow=1, current_tick=5,
        )

        self.assertTrue(result["ok"])
        self.assertEqual([{"vnum": "A010101010007", "qty": 1}], result["yields"])

    def test_skin_esgota_corpse_apos_skin_count(self) -> None:
        """Binding 2026-08-24: corpse com skin_count=N aceita N skins,
        depois retorna 'empty' (cadaver esfolado)."""
        from engines.angra.gather import try_skin
        from engines.izanami.corpse import create_corpse, corpse_metadata
        from yggdrasil import component as component_mod
        from yggdrasil.character import init_character
        from yggdrasil.skills import init_skills

        tags, player = TagStore(), "PTEST_SKIN_EXHAUST"
        data_root = ENGINE_ROOT / "data"
        object_loader = ObjectLoader(data_root)
        init_character(tags, player)
        init_skills(tags, player)
        skills = component.get(tags, player, "Skills")
        skills.tags["skin"] = 1
        component.attach(tags, player, skills)
        inv_mod.Inventory.init(tags, player)
        # faca de esfolar (tool: skin)
        inv_mod.Inventory.add_item(
            tags, player, "O010101010011", is_stackable=False, object_loader=object_loader,
        )
        # Cria corpse com skin_remaining=2 (espectro blueprint: skin_count=2)
        room = "R010101010003"
        from yggdrasil.component import Component
        cid = create_corpse(
            tags, of="M010101000001", killed_by=player, room=room, tick=0,
            skin_remaining=2,
        )
        corpse = corpse_metadata(tags, cid)
        self.assertEqual(2, corpse.get("skin_remaining"))

        # Skin #1: ok, decrementa pra 1
        r1 = try_skin(
            tags, player, "M010101010001",
            corpse_id=cid,
            mob_loader=MobLoader(data_root), material_loader=MaterialLoader(data_root),
            object_loader=object_loader, skill_check_fn=lambda _l: ("success", 100),
            xp_per_success=2, xp_per_critical=4, xp_per_narrow=1, current_tick=5,
        )
        self.assertTrue(r1["ok"], f"skin #1 falhou: {r1}")
        self.assertEqual(1, r1["remaining"])
        self.assertEqual(1, corpse_metadata(tags, cid).get("skin_remaining"))

        # Skin #2: ok, decrementa pra 0
        r2 = try_skin(
            tags, player, "M010101010001",
            corpse_id=cid,
            mob_loader=MobLoader(data_root), material_loader=MaterialLoader(data_root),
            object_loader=object_loader, skill_check_fn=lambda _l: ("success", 100),
            xp_per_success=2, xp_per_critical=4, xp_per_narrow=1, current_tick=10,
        )
        self.assertTrue(r2["ok"], f"skin #2 falhou: {r2}")
        self.assertEqual(0, r2["remaining"])

        # Skin #3: empty (esfolado ate o ultimo retalho)
        r3 = try_skin(
            tags, player, "M010101010001",
            corpse_id=cid,
            mob_loader=MobLoader(data_root), material_loader=MaterialLoader(data_root),
            object_loader=object_loader, skill_check_fn=lambda _l: ("success", 100),
            xp_per_success=2, xp_per_critical=4, xp_per_narrow=1, current_tick=15,
        )
        self.assertFalse(r3["ok"])
        self.assertEqual("empty", r3["reason"])

    def test_pegar_largar_e_examinar_cadaver_respeitam_sala_e_aliases(self) -> None:
        from engines.izanami.corpse import create_corpse, get_corpse_in_room

        tags, data_root = TagStore(), ENGINE_ROOT / "data"
        room, elsewhere = "R010101010001", "R010101010003"
        objects, mobs = ObjectLoader(data_root), MobLoader(data_root)
        session = PlayerSession.__new__(PlayerSession)
        session._tag_store = tags
        session.entity_id = "PTEST_GROUND"
        session.current_room = room
        session.lang = "pt"
        session._object_loader = objects
        session._material_loader = MaterialLoader(data_root)
        session._mob_loader = mobs
        session._node_loader = None
        session.pick = lambda value, _lang: value.get("pt") or value.get("en") if isinstance(value, dict) else str(value)
        session.t = lambda key, **kwargs: key.format(**kwargs) if kwargs else key
        session._mob_display_name = lambda vnum: session.pick((mobs.get(vnum) or {}).get("name", {}), "pt") or vnum
        lines: list[str] = []

        async def capture(text: str) -> None:
            lines.append(text)

        session.write_line = capture
        inv_mod.Inventory.init(tags, session.entity_id)
        inv_mod.Inventory.init(tags, f"GROUND::{room}", body_slots=10_000, body_weight=1_000_000.0)
        self.assertTrue(inv_mod.Inventory.add_item(tags, f"GROUND::{room}", "O010101010001", is_stackable=False, object_loader=objects))
        attach(tags, "MTEST_SPECTER", Component(name="Mob", tags={"vnum": "M010101010001"}))
        possessions = json.dumps({
            "inventory": {"items": json.dumps([{"vnum": "O010101010001", "qty": 1, "container": None}])},
            "crafted": {"items": "[]"},
        })
        corpse_id = create_corpse(
            tags, of="MTEST_SPECTER", killed_by=session.entity_id, room=room,
            tick=5, possessions=possessions,
        )

        registry = CommandRegistry()
        register_items(registry, host=None)
        register_look(registry, host=None)
        asyncio.run(registry.dispatch(session, "pegar faca"))
        self.assertTrue(any(item["vnum"] == "O010101010001" for item in inv_mod.Inventory.get_items(tags, session.entity_id)))
        asyncio.run(registry.dispatch(session, "largar faca"))
        self.assertTrue(any(item["vnum"] == "O010101010001" for item in inv_mod.Inventory.get_items(tags, f"GROUND::{room}")))
        asyncio.run(registry.dispatch(session, "exa cadaver"))
        asyncio.run(registry.dispatch(session, "exa espectro"))
        asyncio.run(registry.dispatch(session, "saquear tudo espectro"))
        asyncio.run(registry.dispatch(session, "exa espectro"))
        self.assertGreaterEqual(sum("Cadáver de" in line for line in lines), 2)
        self.assertIn("Conteúdo restante:", lines)
        self.assertTrue(any("faca" in line.casefold() for line in lines))
        self.assertTrue(any("saqueia tudo" in line for line in lines))
        self.assertIn("O cadáver já foi completamente saqueado.", lines)
        self.assertEqual(1, sum(item["vnum"] == "O010101010001" for item in inv_mod.Inventory.get_items(tags, session.entity_id)))
        self.assertFalse(any(corpse_id in line for line in lines))

        position_mod.set_position(tags, corpse_id, elsewhere, tick=6)
        self.assertNotIn(corpse_id, get_corpse_in_room(tags, room))
        self.assertIn(corpse_id, get_corpse_in_room(tags, elsewhere))

    def test_hecate_resolve_blueprint_para_entidade_runtime_viva(self) -> None:
        tags, bus = TagStore(), EventBus()
        caster, runtime_mob = "PTEST_CONJURADOR", "MTEST_RATO_1"
        attach(tags, caster, Component(name="Position", tags={"room": "R010101020001"}))
        attach(tags, runtime_mob, Component(name="Position", tags={"room": "R010101020001"}))
        attach(tags, runtime_mob, Component(name="Health", tags={"hp": 9, "max_hp": 9}))
        attach(tags, runtime_mob, Component(name="Mob", tags={"vnum": "MTEST_RATO", "is_hostile": True}))

        class Loader:
            @staticmethod
            def find_by_name(room: str, target: str) -> dict:
                return {"vnum": "MTEST_RATO", "name": {"pt": "rato de teste"}}

        hecate = Hecate({}, bus, tags, data_root=ENGINE_ROOT / "data", live_root=Path(TEST_LIVE_ROOT.name), mob_loader=Loader())
        target, name = hecate._resolve_target(caster, "rato", SimpleNamespace(scope="single"))

        self.assertEqual(runtime_mob, target)
        self.assertEqual("rato de teste", name)

    def test_izanami_deixa_o_saque_do_mob_no_cadaver_da_sala(self) -> None:
        tags, bus = TagStore(), EventBus()
        mob = "MTEST_GOBLIN_LOOT"
        component.attach(tags, mob, Component(name="Health", tags={"hp": 0, "max_hp": 12, "regen": 0}))
        component.attach(tags, mob, Component(name="Mob", tags={"vnum": "MTEST_GOBLIN", "is_hostile": True}))
        position_mod.set_position(tags, mob, "R010101020005", tick=3)
        inv_mod.Inventory.init(tags, mob)
        self.assertTrue(inv_mod.Inventory.add_item(tags, mob, "A010101020002", 2, is_stackable=True))

        izanami = Izanami({}, bus, tags)
        asyncio.run(izanami._on_death({"target": mob, "tick": 4, "payload": {"entity": mob}}))

        corpse = corpse_metadata(tags, get_corpse_for(tags, mob))
        possessions = json.loads(corpse["possessions"])
        self.assertEqual("R010101020005", corpse["room"])
        self.assertEqual("A010101020002", json.loads(possessions["inventory"]["items"])[0]["vnum"])
        self.assertEqual("", component.get(tags, mob, "Inventory").get("items"))

    def test_ares_mitiga_dano_elemental_por_resistencia_e_escudo(self) -> None:
        tags, target = TagStore(), "MTEST_WARDED"
        attach(tags, target, Component(name="Resistance", tags={"fire": 50}))
        tags.set(target, "component.SpellEffect", json.dumps([{
            "resistance_pct": 25,
            "resist_types": ["fire"],
            "absorb_dice": "1d1",
            "absorb_types": ["fire"],
        }]))

        result = mitigate_damage(tags, target, 20, "fire", apply_armor=False)

        self.assertEqual(16, result["resistance_absorbed"] + result["shield_absorbed"])
        self.assertEqual(4, result["amount"])
        self.assertEqual(0, result["armor_absorbed"])

    def test_hecate_bloqueia_conjuracao_sob_silencio(self) -> None:
        tags, caster = TagStore(), "PTEST_SILENCED"
        init_mana(tags, caster, max_mp=40)
        tags.set(caster, "component.States.silenced", True)
        hecate = Hecate({}, EventBus(), tags, data_root=ENGINE_ROOT / "data", live_root=Path(TEST_LIVE_ROOT.name))

        self.assertEqual((False, "silenced"), hecate.can_caster_cast(caster, "cast.ignis.target", 1))

    def test_angra_publica_telemetria_apenas_para_resultados_confirmados(self) -> None:
        tags, bus = TagStore(), EventBus()
        observed: list[dict] = []

        async def capture(event: dict) -> None:
            observed.append(event)

        async def simulate() -> None:
            bus.subscribe("craft_success", capture)
            angra = Angra({}, bus, tags)
            await angra.emit_result(
                "craft_success", "PTEST_ARTESAO",
                {"ok": True, "recipe_id": "iron_blade", "xp_gained": 3},
                tick=42, context={"room": "R010101020001"},
            )
            await angra.emit_result("craft_success", "PTEST_ARTESAO", {"ok": False})

        asyncio.run(simulate())
        self.assertEqual(1, len(observed))
        self.assertEqual("PTEST_ARTESAO", observed[0]["payload"]["actor"])
        self.assertEqual("iron_blade", observed[0]["payload"]["recipe_id"])
        self.assertEqual("R010101020001", observed[0]["payload"]["room"])

    def test_angra_corrupcao_persiste_expira_e_reduz_resistencia_sem_criar_vulnerabilidade(self) -> None:
        tags, player = TagStore(), "PTEST_CORRUPTED"
        bus = EventBus()
        angra = Angra({}, bus, tags)
        attach(tags, player, Component(name="Resistance", tags={"fire": 50}))

        applied = angra.apply_corruption(
            player, amount=40, duration_seconds=30, source="shadow_vein", now=1_000.0,
        )
        self.assertTrue(applied["applied"])
        self.assertEqual(40, int(tags.get(player, "component.AngraCorruption.amount")))
        self.assertTrue(tags.get(player, "component.States.corrupted"))

        mitigated = mitigate_damage(tags, player, 100, "fire", apply_armor=False)
        self.assertEqual(20, mitigated["corruption_penalty_pct"])
        self.assertEqual(30, mitigated["resistance_absorbed"])
        self.assertEqual(70, mitigated["amount"])

        # O estado é composto apenas de tags escalares e sobrevive ao snapshot do player.
        restored = TagStore()
        restored._tags[player] = tags.get_all(player)
        self.assertEqual(40, int(restored.get(player, "component.AngraCorruption.amount")))

        expired = angra.apply_corruption(player, amount=10, duration_seconds=1, now=1.0)
        self.assertTrue(expired["applied"])
        asyncio.run(angra.on_tick(9))
        self.assertIsNone(tags.get(player, "component.AngraCorruption.amount"))
        self.assertIsNone(tags.get(player, "component.States.corrupted"))

    def test_angra_consume_evento_de_corrupcao_e_publica_estado_normalizado(self) -> None:
        tags, bus = TagStore(), EventBus()
        angra = Angra({}, bus, tags)
        observed: list[dict] = []

        async def capture(event: dict) -> None:
            observed.append(event)

        async def simulate() -> None:
            bus.subscribe("angra_corruption_applied", capture)
            await angra.on_event({
                "type": "angra_corruption_apply",
                "source": "world_hazard",
                "actor": "PTEST_EVENT_CORRUPTION",
                "tick": 77,
                "payload": {
                    "amount": 12,
                    "duration_seconds": 90,
                    "source": "veio_de_khar",
                },
            })

        asyncio.run(simulate())
        self.assertEqual(12, int(tags.get("PTEST_EVENT_CORRUPTION", "component.AngraCorruption.amount")))
        self.assertEqual("veio_de_khar", tags.get("PTEST_EVENT_CORRUPTION", "component.AngraCorruption.source"))
        self.assertEqual(1, len(observed))
        self.assertEqual(12, observed[0]["payload"]["amount"])

    def test_corrupcao_angra_sobrevive_ao_salvamento_e_handshake_de_reconexao_web(self) -> None:
        character_key = "PTEST_ANGRA_RECONNECT"
        original_tags = TagStore()
        Angra({}, EventBus(), original_tags).apply_corruption(
            character_key, amount=18, duration_seconds=300, source="veio_de_khar",
        )
        original = PlayerSession.__new__(PlayerSession)
        original.web_session = {"characterKey": character_key}
        original.entity_id = character_key
        original.current_room = "R010101210002"
        original._tag_store = original_tags

        async def persist() -> None:
            original._save_web_state()

        asyncio.run(persist())
        saved = load_json(player_path(character_key), {})
        self.assertEqual(18, int(saved["tags"]["component.AngraCorruption.amount"]))

        reconnected = PlayerSession.__new__(PlayerSession)
        reconnected._tag_store = TagStore()
        reconnected._tag_store._tags["PTEST_PRE_HANDSHAKE"] = {}
        reconnected.entity_id = "PTEST_PRE_HANDSHAKE"
        reconnected.current_room = "R010101020001"
        reconnected._spawn_room = "R010101020001"
        reconnected._room_loader = RoomLoader(ENGINE_ROOT / "data")
        reconnected._session_registry = None
        reconnected.web_session = None
        reconnected._enable_web_session(json.dumps({"characterKey": character_key}))

        self.assertEqual("R010101210002", reconnected.current_room)
        self.assertEqual(18, int(reconnected._tag_store.get(character_key, "component.AngraCorruption.amount")))
        self.assertTrue(reconnected._tag_store.get(character_key, "component.States.corrupted"))

    def test_handshake_web_retorna_ao_spawn_quando_a_sala_persistida_nao_existe(self) -> None:
        character_key = "PTEST_INVALID_ROOM_RECONNECT"
        save_json(player_path(character_key), {
            "current_room": "R010201010003",
            "tags": {"component.Position.room": "R010201010003"},
        })
        reconnected = PlayerSession.__new__(PlayerSession)
        reconnected._tag_store = TagStore()
        reconnected._tag_store._tags["PTEST_PRE_HANDSHAKE"] = {}
        reconnected.entity_id = "PTEST_PRE_HANDSHAKE"
        reconnected.current_room = "R010101020001"
        reconnected._spawn_room = "R010101020001"
        reconnected._room_loader = RoomLoader(ENGINE_ROOT / "data")
        reconnected._session_registry = None
        reconnected.web_session = None

        reconnected._enable_web_session(json.dumps({"characterKey": character_key}))

        self.assertEqual("R010101020001", reconnected.current_room)
        self.assertEqual(
            "R010101020001",
            reconnected._tag_store.get(character_key, "component.Position.room"),
        )

    def test_heranca_e_vocacao_persistem_bonus_e_tecnicas_da_personagem(self) -> None:
        tags, player = TagStore(), "PTEST_HERITAGE"
        attach(tags, player, Component(name="Health", tags={"hp": 100, "max_hp": 100}))
        attach(tags, player, Component(name="Mana", tags={"mp": 100, "max_mp": 100}))
        attach(tags, player, Component(name="Stamina", tags={"stamina": 100, "max_stamina": 100}))
        heritage.init_identity(tags, player)

        self.assertEqual((True, "Elfo"), heritage.choose_heritage(tags, player, "elfo"))
        self.assertEqual((True, "Mago"), heritage.choose_vocation(tags, player, "mago"))
        profile = heritage.describe(tags, player)

        self.assertEqual("elfo", profile["heritage"])
        self.assertEqual("mago", profile["vocation"])
        self.assertIn("arcana", profile["abilities"])
        self.assertEqual(124, int(tags.get(player, "component.Mana.max_mp")))
        self.assertEqual((False, "Sua classe já foi assumida e não pode ser trocada."), heritage.choose_vocation(tags, player, "ranger"))

    def test_arvore_de_vocacao_desbloqueia_tecnicas_por_treino_progressivo(self) -> None:
        tags, player = TagStore(), "PTEST_VOCATION_TREE"
        attach(tags, player, Component(name="Health", tags={"hp": 100, "max_hp": 100}))
        attach(tags, player, Component(name="Mana", tags={"mp": 100, "max_mp": 100}))
        attach(tags, player, Component(name="Stamina", tags={"stamina": 100, "max_stamina": 100}))
        skills.init_skills(tags, player)
        heritage.init_identity(tags, player)
        heritage.choose_vocation(tags, player, "guerreiro")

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
        heritage.choose_vocation(tags, player, "guerreiro")
        skills.add_xp(tags, player, "weapon_mastery", 15)
        heritage.refresh_vocation_progress(tags, player)
        save_json(player_path(player), {"tags": tags.get_all(player)})

        reconnected = TagStore()
        persisted = load_json(player_path(player), {})
        reconnected._tags[player] = persisted["tags"]
        self.assertEqual((True, "Guerreiro"), heritage.choose_vocation(reconnected, player, "guerreiro"))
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
        self.assertEqual(("train", ["weapon_mastery"]), registry.resolve("treinar weapon_mastery"))
        asyncio.run(registry.dispatch(session, "treinar weapon_mastery"))
        self.assertEqual(1, skills.get_level(tags, player, "weapon_mastery"))
        self.assertIn("0 → 1", session.lines[-1])
        asyncio.run(registry.dispatch(session, "treinar weapon_mastery"))
        self.assertIn("ainda está assimilando", session.lines[-1])

    def test_cidadela_processa_logistica_obras_lideranca_alpha_e_horda_agregada(self) -> None:
        citadel = CitadelEngine({}, EventBus(), TagStore())
        citadel._state["stocks"]["metal"]["amount"] = 0
        citadel._state["trade_routes"] = {
            "rota_de_teste": {"active": True, "resource": "metal", "cargo": 4, "origin": "Colinas de Teste", "mode": "guild_purchase", "travel_cycles": 2, "unit_price": 3, "reorder_at": 3},
        }
        citadel._state["treasury"] = {"coppers": 30, "reserved_for_orders": 0}
        citadel._advance_logistics()
        self.assertEqual(0, citadel._state["stocks"]["metal"]["amount"])
        self.assertEqual(1, citadel.caravan_summary()["count"])
        caravan = citadel.caravan_summary()["in_transit"][0]
        self.assertEqual("guild_purchase", caravan["mode"])
        self.assertEqual(18, citadel._state["treasury"]["coppers"])
        citadel._state["cycle"] = caravan["arrival_cycle"]
        citadel._advance_logistics()
        self.assertEqual(4, citadel._state["stocks"]["metal"]["amount"])
        self.assertEqual(0, citadel.caravan_summary()["count"])
        self.assertIn(citadel._state["policy"]["priority"], {"second_forge", "granary_annex", "north_watch"})

        citadel._state["alpha_candidates"]["market"][1]["civic_weight"] = 120
        citadel._hold_election()
        self.assertEqual("N010101020009", citadel.leaders()["market"]["npc_vnum"])
        self.assertTrue(any(event["kind"] == "alpha_succession" for event in citadel._state["recent_events"]))

        citadel._state["relations"]["cratera_de_khar"]["tension"] = 82
        citadel._advance_defense()
        self.assertGreaterEqual(citadel.summary()["defense"]["horde_units"], 3)
        self.assertTrue(any(event["kind"] == "horde_mustered" for event in citadel._state["recent_events"]))
        citadel._state["relations"]["cratera_de_khar"]["tension"] = 90
        citadel._advance_defense()
        self.assertEqual("mobilized", citadel.summary()["campaign"]["status"])

        citadel._state["last_processed_at"] = citadel._now() - citadel.offline_cycle_seconds * 2
        citadel._persist()
        restored = CitadelEngine({}, EventBus(), TagStore())
        asyncio.run(restored.on_start())
        self.assertGreaterEqual(restored.summary()["cycle"], citadel.summary()["cycle"] + 2)

    def test_oficina_temporal_reserva_encomenda_e_nao_expoe_peca_pronta_ao_balcon(self) -> None:
        from yggdrasil.mob_spawn import spawn_mob

        tags = TagStore()
        artisan_vnum, artisan_id = "MTEST_WORKSHOP", "MTEST_WORKSHOP"
        spawn_mob(tags, {"vnum": artisan_vnum, "health": 30, "is_hostile": False, "artisan": {"level": 4, "skills": {"forge": 6}}}, room="RTEST", entity_id=artisan_id)
        citadel = CitadelEngine({}, EventBus(), tags)

        class Host:
            def get(self, _name: str):
                return None

        citadel.set_artisan_context(Host(), [{
            "key": f"{artisan_vnum}:forge_counter:OTEST", "artisan_vnum": artisan_vnum,
            "service": "forge_counter", "output": "OTEST", "label": "Forja de teste",
            "cadence_cycles": 1, "stock_target": 0, "order_cycles": 1,
            "production": {"recipe": "ETEST", "room": "RTEST", "supplies": []},
        }])
        ok, value = citadel.place_artisan_order("PTEST_ORDER", f"{artisan_vnum}:forge_counter:OTEST", "OTEST", 17)
        self.assertTrue(ok)
        self.assertEqual("scheduled", value["status"])
        citadel._state["cycle"] = int(value["earliest_cycle"])
        with mock.patch("yggdrasil.artisan_workshop.craft_from_citadel", return_value={"ok": True, "crafted_id": "CORDER001"}):
            citadel._advance_artisan_workshops()
        ready = citadel.order_summary("PTEST_ORDER")["records"][0]
        self.assertEqual("ready", ready["status"])
        self.assertEqual("CORDER001", ready["crafted_id"])
        self.assertEqual({"CORDER001"}, citadel.reserved_crafted_ids(artisan_id))
        claimed_ok, claimed = citadel.claim_artisan_order("PTEST_ORDER", ready["id"])
        self.assertTrue(claimed_ok)
        self.assertEqual("CORDER001", claimed["crafted_id"])

    def test_cidadela_reage_a_eventos_e_publica_rotinas_civicas(self) -> None:
        citadel = CitadelEngine({}, EventBus(), TagStore())
        wood_before = citadel.stocks()["wood"]["amount"]
        asyncio.run(citadel.on_event({"type": "resource_delivered", "source": "player", "payload": {"category": "wood", "quantity": 7, "origin": "Bosque de Tior"}}))
        self.assertEqual(wood_before + 7, citadel.stocks()["wood"]["amount"])
        readiness_before = citadel.summary()["defense"]["readiness"]
        asyncio.run(citadel.on_event({"type": "attack", "source": "ares", "payload": {"room": "R010101020011"}}))
        self.assertEqual(readiness_before + 4, citadel.summary()["defense"]["readiness"])
        citadel._advance_cycle(offline=False)
        self.assertIn("Capitão Varo", citadel._state["civic_routines"]["patrol"])
        self.assertIn("civic_response", {event["kind"] for event in citadel._state["recent_events"]})

    def test_athena_move_npcs_civicos_e_responde_a_ataque_em_omphalia(self) -> None:
        # Slice 3 (2026-09-05): Athena só processa MOB. NPCs (Livia, Varo)
        # são Omoikane. Aqui usamos mobs sintéticos com civic_role pra
        # testar a lógica de Athena: civic agenda move MOB, attack em
        # Valedouro despacha guarda.
        tags, bus = TagStore(), EventBus()
        mob_alpha, mob_guard = "MTEST_ALPHA", "MTEST_GUARD"
        for entity, room, roles, agenda in (
            (mob_alpha, "R010101020003", ["alpha", "mayor", "civic"], {"allow_roam": True, "day": ["R010101020003", "R010101020002"]}),
            (mob_guard, "R010101020011", ["alpha", "guard", "commander"], {}),
        ):
            attach(tags, entity, Component(name="Health", tags={"hp": 74, "max_hp": 74}))
            attach(tags, entity, Component(name="Mob", tags={"civic_role": ",".join(roles), "agenda": json.dumps(agenda)}))
            attach(tags, entity, Component(name="Position", tags={"room": room, "entered_at": 0}))
        athena = AthenaEngine({}, bus, tags, RoomLoader(ENGINE_ROOT / "data"))
        asyncio.run(athena.on_tick(16))
        self.assertEqual("R010101020002", component.get(tags, mob_alpha, "Position").get("room"))
        self.assertEqual("civic_agenda", tags.get(mob_alpha, "athena.intent"))
        asyncio.run(athena.on_event({"type": "attack", "source": "player", "payload": {"room": "R010101020005"}}))
        self.assertEqual("R010101020011", component.get(tags, mob_guard, "Position").get("room"))
        self.assertEqual("respond_pending", tags.get(mob_guard, "athena.intent"))
        self.assertEqual("R010101020005", tags.get(mob_guard, "athena.response_destination"))
        asyncio.run(athena.on_tick(32))
        self.assertNotEqual("R010101020011", component.get(tags, mob_guard, "Position").get("room"))
        self.assertEqual("respond", tags.get(mob_guard, "athena.intent"))

    def test_obras_de_omphalia_bloqueiam_e_liberam_movimento_real(self) -> None:
        loader = RoomLoader(ENGINE_ROOT / "data")
        save_json("citadel/sarn.json", {"projects": {"second_forge": {"status": "planned"}}})
        self.assertFalse(loader.is_available("R010101020021"))
        self.assertNotIn("east", loader.available_exits(loader.get("R010101020009") or {}))

        class Session:
            def __init__(self) -> None:
                self._room_loader, self._tag_store = loader, TagStore()
                self.entity_id, self.current_room, self._mob_loader, self._node_loader = "PTEST_CITY", "R010101020009", None, None
                self.lines: list[str] = []

            async def write_line(self, line: str) -> None:
                self.lines.append(line)

            def t(self, key: str, **kwargs: str) -> str:
                return key

            def pick(self, value: dict[str, str], _lang: str) -> str:
                return value.get("pt", "")

            lang = "pt"

        session, registry = Session(), CommandRegistry()
        register_movement(registry)
        asyncio.run(registry.dispatch(session, "ir east"))
        self.assertEqual("R010101020009", session.current_room)
        self.assertIn("obra urbana", session.lines[-1])

        save_json("citadel/sarn.json", {"projects": {"second_forge": {"status": "complete"}}})
        self.assertTrue(loader.is_available("R010101020021"))
        asyncio.run(registry.dispatch(session, "ir east"))
        self.assertEqual("R010101020021", session.current_room)

    def test_valedouro_exige_senha_e_horario_para_seus_segredos(self) -> None:
        loader = RoomLoader(ENGINE_ROOT / "data")
        secret, night_chamber = "R010101020045", "R010101020046"
        overlook, moon_garden = "R010101020047", "R010101020048"

        allowed, reason = loader.access_status(secret, phase="day", unlocked=set())
        self.assertFalse(allowed)
        self.assertIn("frase", reason)
        self.assertTrue(loader.access_status(secret, phase="day", unlocked={secret})[0])
        self.assertFalse(loader.access_status(night_chamber, phase="night", unlocked={secret})[0])
        self.assertIn("facção", loader.access_status(night_chamber, phase="night", unlocked={secret})[1])
        wardens = {"dawnwardens": 10}
        self.assertFalse(loader.access_status(night_chamber, phase="day", unlocked={secret}, reputation=wardens)[0])
        self.assertTrue(loader.access_status(night_chamber, phase="night", unlocked={secret}, reputation=wardens)[0])
        self.assertFalse(loader.access_status(overlook, phase="day", unlocked=set())[0])
        self.assertTrue(loader.access_status(overlook, phase="dusk", unlocked=set())[0])
        civic_state = {"policy": {"priority": "granary_annex"}}
        self.assertFalse(loader.access_status(moon_garden, phase="dawn", unlocked=set())[0])
        self.assertIn("Câmara", loader.access_status(moon_garden, phase="dawn", unlocked=set())[1])
        self.assertTrue(loader.access_status(moon_garden, phase="dawn", unlocked=set(), civic_state=civic_state)[0])

    def test_stamina_e_travessia_declarativa_controlam_deslocamento(self) -> None:
        tags, player = TagStore(), "PTEST_STAMINA"
        attach(tags, player, Component(name="Stamina", tags={"stamina": 12, "max_stamina": 12, "regen": 3}))

        self.assertEqual((True, 2, 12), movement_mod.spend_stamina(tags, player, 10))
        self.assertEqual((False, 2, 12), movement_mod.spend_stamina(tags, player, 3))
        self.assertEqual((5, 12), movement_mod.recover_stamina(tags, player))

        passage = {"travel_requirements": {"all_of": ["fly"], "message": "O abismo exige voo."}}
        self.assertEqual((False, "O abismo exige voo."), movement_mod.passage_status(tags, player, passage))
        movement_mod.set_traversal_mode(tags, player, "fly", True)
        self.assertEqual((True, ""), movement_mod.passage_status(tags, player, passage))
        self.assertEqual((2, "rato"), parse_ordinal("2.rato"))
        self.assertEqual((1, "rato"), parse_ordinal("rato"))
        self.assertEqual((1, "0.rato"), parse_ordinal("0.rato"))

    def test_rota_do_limbo_troca_frutas_por_pao_e_anuncia_caravana_materializada(self) -> None:
        from yggdrasil.mob_spawn import spawn_mob

        tags, bus = TagStore(), EventBus()
        object_loader, mob_loader = ObjectLoader(ENGINE_ROOT / "data"), MobLoader(ENGINE_ROOT / "data")
        collector = spawn_mob(tags, mob_loader.get("M010101010003") or {}, room="R010101010002")
        baker = spawn_mob(tags, mob_loader.get("M010101010004") or {}, room="R010101010004")
        self.assertIsNotNone(collector)
        self.assertIsNotNone(baker)
        inv_mod.Inventory.init(tags, str(collector))
        inv_mod.Inventory.init(tags, str(baker))

        class Wallet:
            def __init__(self) -> None:
                self.balance = {str(collector): 0, str(baker): 20}

            def debit(self, entity_id: str, amount: int) -> bool:
                if self.balance.get(entity_id, 0) < amount:
                    return False
                self.balance[entity_id] -= amount
                return True

            def credit(self, entity_id: str, amount: int) -> None:
                self.balance[entity_id] = self.balance.get(entity_id, 0) + amount

        wallet, broadcasts = Wallet(), []

        class Host:
            @staticmethod
            def get(name: str):
                return wallet if name == "midas" else None

        async def capture(event: dict) -> None:
            broadcasts.append(event)

        async def simulate() -> None:
            bus.subscribe("system_zone_broadcast", capture)
            engine = LimboTradeEngine({
                "interval_ticks": 1,
                "caravan_interval_ticks": 4,
                "caravan_stay_ticks": 2,
                "state_path": str(Path(TEST_LIVE_ROOT.name) / "limbo_trade_contract.json"),
            }, bus, tags)
            engine.set_context(Host(), object_loader, mob_loader)
            engine._state.update({"phase": 3, "last_caravan_tick": 0})
            for tick in range(1, 5):
                await engine.on_tick(tick)

        asyncio.run(simulate())
        collector_items = json.loads(component.get(tags, str(collector), "Inventory").get("items", "[]"))
        self.assertTrue(any(item["vnum"] == "O010101010010" for item in collector_items))
        caravan = next(entity for entity in tags.entities() if component.get(tags, entity, "Mob") and component.get(tags, entity, "Mob").get("vnum") == "M010101010005")
        caravan_items = json.loads(component.get(tags, caravan, "Inventory").get("items", "[]"))
        self.assertTrue(any(item["vnum"] == "O010101010009" for item in caravan_items))
        self.assertEqual(1, len(broadcasts))
        self.assertEqual("R01010101", broadcasts[0]["payload"]["zone"])

    def test_limbo_deixa_apenas_poco_e_itens_de_teste_soltos_na_sala_inicial(self) -> None:
        from yggdrasil.server import _seed_ground_items

        data_root = ENGINE_ROOT / "data"
        limbo_zone = json.loads((data_root / "world/01/01/01/01/zone.json").read_text(encoding="utf-8"))
        initial_room = "R010101010001"
        nodes_here = {
            entry["vnum"] for entry in limbo_zone["spawn"]
            if entry["type"] == "node" and initial_room in entry["rooms"]
        }
        objects_here = {
            entry["vnum"] for entry in limbo_zone["spawn"]
            if entry["type"] == "object" and initial_room in entry["rooms"]
        }
        self.assertIn("N010101010001", nodes_here)
        self.assertNotIn("N010101010003", nodes_here)
        # 12 items no Limbo: 2 originais (faca cozinha + pergaminho) +
        # 1 faca de esfolar (skin tool) + 9 equippáveis cobrindo os 22 slots:
        #   main_hand (espada), body (gibão), finger_l (anel),
        #   off_hand (escudo, tocha), head (capuz), ear_l (brinco),
        #   wrist_l (pulseira), light (lanterna ígnea)
        expected_objects = {
            "O010101010001", "O010101010006",  # faca cozinha + pergaminho
            "O010101010011",                    # faca de esfolar (skin tool)
            "O010101020090",  # espada curta (main_hand)
            "O010101020091",  # gibão (body)
            "O010101020092",  # anel de cobre (finger_l)
            "O010101020093",  # escudo (off_hand)
            "O010101020094",  # capuz (head)
            "O010101020095",  # brinco (ear_l)
            "O010101020096",  # pulseira (wrist_l)
            "O010101020097",  # tocha (off_hand)
            "O010101020098",  # lanterna ígnea (light)
        }
        self.assertEqual(expected_objects, objects_here)

        tags = TagStore()
        manifest = ZoneManifest.load_all(data_root)
        seeded = _seed_ground_items(manifest, ObjectLoader(data_root), tags)
        inventory = inv_mod.Inventory._inv(tags, f"GROUND::{initial_room}") or {}
        self.assertEqual(12, seeded)
        self.assertEqual(expected_objects, {item["vnum"] for item in inventory["items"]})
        self.assertEqual(0, _seed_ground_items(manifest, ObjectLoader(data_root), tags))

    def test_perfil_dev_legado_perde_apenas_o_kit_automatico_uma_vez(self) -> None:
        tags, player = TagStore(), "PTEST_LEGACY_DEVKIT"
        inv_mod.Inventory.init(tags, player)
        for vnum in ("O010101010001", "O010101010006", "O010101010003", "A010101010010"):
            self.assertTrue(inv_mod.Inventory.add_item(tags, player, vnum, is_stackable=False))
        attach(tags, player, Component(name="Skills", tags={
            "cook": 100, "gather": 100, "xp_cook": 8650, "xp_gather": 8650,
            "recipes_known": '["E010101010001"]',
        }))

        self.assertTrue(_strip_legacy_devkit(tags, player))
        self.assertEqual([], inv_mod.Inventory.get_items(tags, player))
        skill_component = component.get(tags, player, "Skills")
        self.assertEqual(0, skill_component.get("cook"))
        self.assertEqual(0, skill_component.get("gather"))
        self.assertEqual("[]", skill_component.get("recipes_known"))
        self.assertFalse(_strip_legacy_devkit(tags, player))

    def test_mob_unico_morto_preserva_corpse_nao_respawna(self) -> None:
        """Mob morto NÃO é tocado por `spawn_mobs_in_room` — preserva o corpse
        do Izanami e deixa o respawn pra engine Izanami (`izanami.soul_respawn.*`).

        Comportamento anterior (v0.4-): o helper destruía a entidade morta
        e recriava. Isso COMIA o corpse/corpse_loot do Izanami e dava ao
        player a impressão de que o mob tinha "respawnado" — mas o loot do
        corpo evaporava.
        """
        tags = TagStore()
        data_root = ENGINE_ROOT / "data"
        mob_loader = MobLoader(data_root, ZoneManifest.load_all(data_root))
        room, vnum = "R010101010003", "M010101010001"
        first = spawn_mobs_in_room(mob_loader, tags, room)
        self.assertEqual([vnum], first)
        health = component.get(tags, vnum, "Health")
        mob = component.get(tags, vnum, "Mob")
        self.assertIsNotNone(health)
        self.assertIsNotNone(mob)
        health.tags["hp"] = 0
        mob.tags["is_alive"] = False
        attach(tags, vnum, health)
        attach(tags, vnum, mob)

        respawned = spawn_mobs_in_room(mob_loader, tags, room, tick=60)
        # Mob morto: helper NÃO toca na entidade (preserva corpse).
        # Respawn é controlado por Izanami, não por este helper.
        self.assertEqual([], respawned)
        self.assertFalse(component.get(tags, vnum, "Mob").get("is_alive"))
        self.assertEqual(0, int(component.get(tags, vnum, "Health").get("hp", -1)))


if __name__ == "__main__":
    unittest.main()

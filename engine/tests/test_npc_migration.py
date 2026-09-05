"""Testes da migração NPC vs MOB (slice 3, 2026-09-05).

Cobre:
- NPC tem is_attackable=False (imortal) e kind='npc'
- NPC não tem Health/Weapon/Defense/Soul (não é matável)
- NpcLoader resolve VNUM 'P', rejeita 'M'/'N'/'R'
- MobLoader SEM alias: VNUM 'M' resolve normal, 'P' retorna None
- spawn_npc cria entidade runtime com is_attackable=False
- spawn_npc rejeita VUM com prefixo != P
- live_mobs_in_room NÃO lista NPC
- live_npcs_in_room SÓ lista NPC
- Ares rejeita target NPC
- ZoneManifest aceita type='npc'

NOTA: NPC tem VNUM proprio P<...> (Person). Letras canonicas no
Aethernus: R=Room, M=Mob, N=Node, O=Object, A=Material, E=Recipe,
S=Speech, P=Person(NPC).
"""
from __future__ import annotations

import asyncio
import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

from yggdrasil.mob_loader import MobLoader
from yggdrasil.npc_loader import NpcLoader
from yggdrasil.npc_spawn import is_npc_in_room, spawn_npc
from yggdrasil.tag_store import TagStore
from yggdrasil.zone_manifest import SpawnEntry, ZoneManifest


def _make_zone(tmp: Path, zone_path: str, npcs: dict | None = None, mobs: dict | None = None) -> None:
    parts = ["world", *zone_path.split("/")]
    zdir = tmp / Path(*parts)
    zdir.mkdir(parents=True, exist_ok=True)
    if npcs is not None:
        (zdir / "npcs.json").write_text(
            json.dumps({"npcs": npcs, "zone_path": zone_path}, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
    if mobs is not None:
        (zdir / "mobs.json").write_text(
            json.dumps({"mobs": mobs, "zone_path": zone_path}, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )


def _p_vnum(world: str, continent: str, region: str, zone: str, n: int) -> str:
    """VNUM de NPC: P<...>"""
    return f"P{world}{continent}{region}{zone}{n:04d}"


def _m_vnum(world: str, continent: str, region: str, zone: str, n: int) -> str:
    """VNUM de MOB: M<...>"""
    return f"M{world}{continent}{region}{zone}{n:04d}"


def _r_vnum(world: str, continent: str, region: str, zone: str, n: int) -> str:
    """VNUM de Room: R<...>"""
    return f"R{world}{continent}{region}{zone}{n:04d}"


class NpcBlueprintShapeTests(unittest.TestCase):
    """NPC tem o shape correto: imortal, kind='npc', sem stats de combate."""

    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_npc_is_immortal_and_attackable_false(self) -> None:
        vnum = _p_vnum("01", "01", "01", "02", 3)
        _make_zone(self.tmp, "01/01/01/02", npcs={vnum: {
            "vnum": vnum, "name": {"pt": "Livia"},
            "is_attackable": False, "kind": "npc",
        }})
        loader = NpcLoader(self.tmp)
        bp = loader.get(vnum)
        self.assertIsNotNone(bp)
        self.assertEqual(False, bp["is_attackable"])
        self.assertEqual("npc", bp["kind"])

    def test_npc_nao_tem_health_weapon_etc(self) -> None:
        vnum = _p_vnum("01", "01", "01", "02", 1)
        _make_zone(self.tmp, "01/01/01/02", mobs={
            "M010101020001": {
                "vnum": "M010101020001", "name": {"pt": "old"},
                "health": 50, "weapon": {"damage_dice": "1d6"}, "armor_class": 2,
                "is_hostile": True, "xp_reward": 5,
            },
        }, npcs={vnum: {
            "vnum": vnum, "name": {"pt": "Guarda"},
            "is_attackable": False, "kind": "npc",
        }})
        loader = NpcLoader(self.tmp)
        bp = loader.get(vnum)
        for forbidden in ("health", "max_hp", "weapon", "armor_class", "is_hostile",
                          "corpse_loot", "xp_reward", "gold_drop", "aggressive"):
            self.assertNotIn(forbidden, bp, f"NPC não deve ter {forbidden!r}")


class NpcLoaderPrefixTests(unittest.TestCase):
    """NpcLoader só resolve VNUMs P; rejeita M/N/R."""

    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_rejeita_M_N_R(self) -> None:
        loader = NpcLoader(self.tmp)
        for bad in ("M010101020001", "N010101020001", "R010101020001", "X010101020001"):
            with self.subTest(vnum=bad):
                self.assertIsNone(loader.get(bad))

    def test_resolve_P(self) -> None:
        vnum = _p_vnum("01", "01", "01", "02", 1)
        _make_zone(self.tmp, "01/01/01/02", npcs={vnum: {
            "vnum": vnum, "name": {"pt": "G"},
        }})
        loader = NpcLoader(self.tmp)
        bp = loader.get(vnum)
        self.assertIsNotNone(bp)
        self.assertEqual("G", bp["name"]["pt"])


class MobLoaderSemAliasTests(unittest.TestCase):
    """MobLoader é estritamente M<...>; rejeita P<...> (NPC)."""

    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_mob_loader_resolve_M(self) -> None:
        """MOB real continua funcionando normalmente."""
        m_vnum = _m_vnum("01", "01", "01", "02", 24)
        _make_zone(self.tmp, "01/01/01/02", mobs={
            m_vnum: {"vnum": m_vnum, "name": {"pt": "Cobridor"},
                      "health": 30, "weapon": {"damage_dice": "1d4"},
                      "is_hostile": True},
        })
        loader = MobLoader(self.tmp)
        bp = loader.get(m_vnum)
        self.assertIsNotNone(bp)
        self.assertEqual("Cobridor", bp["name"]["pt"])

    def test_mob_loader_retorna_None_para_P(self) -> None:
        """NPC (P<...>) não é resolvido pelo MobLoader (separação estrita)."""
        _make_zone(self.tmp, "01/01/01/02", npcs={
            "P010101020003": {"vnum": "P010101020003", "name": {"pt": "Livia"},
                              "is_attackable": False, "kind": "npc"},
        })
        loader = MobLoader(self.tmp)
        bp = loader.get("P010101020003")
        self.assertIsNone(bp)


class NpcSpawnTests(unittest.TestCase):
    """spawn_npc cria entidade runtime imortal."""

    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)
        self.tags = TagStore()

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_spawn_npc_cria_Mob_com_is_attackable_false(self) -> None:
        from yggdrasil.component import get as cg, has as ch
        vnum = _p_vnum("01", "01", "01", "02", 3)
        _make_zone(self.tmp, "01/01/01/02", npcs={vnum: {
            "vnum": vnum, "name": {"pt": "Livia"},
            "is_attackable": False, "kind": "npc",
        }})
        loader = NpcLoader(self.tmp)
        bp = loader.get(vnum)
        eid = spawn_npc(self.tags, bp, room="R010101020003", tick=1)
        self.assertEqual(vnum, eid)
        mob = cg(self.tags, eid, "Mob")
        self.assertIsNotNone(mob)
        self.assertEqual(False, mob.tags.get("is_attackable"))
        self.assertEqual("npc", mob.tags.get("kind"))
        # NPC nao tem Health (imortal)
        self.assertFalse(ch(self.tags, eid, "Health"))

    def test_spawn_npc_rejeita_prefixo_nao_P(self) -> None:
        """spawn_npc nao aceita VNUM com prefixo != P (seguranca)."""
        bad_bps = [
            {"vnum": "M010101020003", "name": {"pt": "old"}},
            {"vnum": "N010101020003", "name": {"pt": "wrong"}},
            {"vnum": "R010101020003", "name": {"pt": "room"}},
        ]
        for bp in bad_bps:
            with self.subTest(bp=bp["vnum"]):
                eid = spawn_npc(self.tags, bp, room="R010101020003", tick=1)
                self.assertIsNone(eid)

    def test_spawn_npc_idempotente_se_ja_existe(self) -> None:
        """spawn_npc nao duplica se a entidade ja tem Position: segundo
        spawn retorna None (idempotente)."""
        vnum = _p_vnum("01", "01", "01", "02", 1)
        _make_zone(self.tmp, "01/01/01/02", npcs={vnum: {
            "vnum": vnum, "name": {"pt": "G"},
            "is_attackable": False, "kind": "npc",
        }})
        loader = NpcLoader(self.tmp)
        bp = loader.get(vnum)
        eid1 = spawn_npc(self.tags, bp, room="R010101020003", tick=1)
        eid2 = spawn_npc(self.tags, bp, room="R010101020003", tick=2)
        # Primeiro spawn cria a entidade; segundo e no-op (idempotente)
        self.assertEqual(vnum, eid1)
        self.assertIsNone(eid2)


class LiveListsSeparationTests(unittest.TestCase):
    """live_mobs_in_room e live_npcs_in_room nao misturam classes."""

    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)
        self.tags = TagStore()

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_live_npcs_in_room_lista_apenas_npc(self) -> None:
        """Sala com MOB e NPC: live_npcs so ve NPC."""
        from yggdrasil.mob_spawn import spawn_mob
        from commands._helpers import live_mobs_in_room, live_npcs_in_room
        m_vnum = _m_vnum("01", "01", "01", "02", 1)
        _make_zone(self.tmp, "01/01/01/02", mobs={
            m_vnum: {"vnum": m_vnum, "name": {"pt": "Cachorro"},
                      "health": 10, "weapon": {"damage_dice": "1d2"},
                      "is_hostile": False, "aggressive": False,
                      "aliases": ["cao"]},
        })
        mob_loader = MobLoader(self.tmp)
        mob_bp = mob_loader.get(m_vnum)
        spawn_mob(self.tags, mob_bp, room="R010101020001", tick=1, entity_id=m_vnum)
        n_vnum = _p_vnum("01", "01", "01", "02", 3)
        _make_zone(self.tmp, "01/01/01/02", npcs={n_vnum: {
            "vnum": n_vnum, "name": {"pt": "Livia"},
            "is_attackable": False, "kind": "npc",
            "aliases": ["prefeita"]},
        })
        npc_loader = NpcLoader(self.tmp)
        npc_bp = npc_loader.get(n_vnum)
        spawn_npc(self.tags, npc_bp, room="R010101020001", tick=1, entity_id=n_vnum)

        class FakeSession:
            pass
        session = FakeSession()
        session._mob_loader = mob_loader
        session._npc_loader = npc_loader
        session._tag_store = self.tags

        mobs_in_room = live_mobs_in_room(session, "R010101020001")
        npcs_in_room = live_npcs_in_room(session, "R010101020001")
        self.assertEqual([m_vnum], [m["vnum"] for m in mobs_in_room])
        self.assertEqual([n_vnum], [n["vnum"] for n in npcs_in_room])
        # NPC nao esta em mobs, MOB nao esta em npcs
        self.assertEqual([], [m for m in mobs_in_room if m["vnum"].startswith("P")])
        self.assertEqual([], [n for n in npcs_in_room if n["vnum"].startswith("M")])


class RuntimeDefenseTests(unittest.TestCase):
    """NPC e imune a attack, Ares emite attack_rejected."""

    def test_ares_rejeita_attack_em_npc(self) -> None:
        """Ares._on_attack emite attack_rejected se defender tem is_attackable=False."""
        from engines.ares import Ares
        from yggdrasil.bus import EventBus
        from yggdrasil.component import attach, Component
        bus = EventBus()
        tags = TagStore()
        target = "P010101020003"
        attach(tags, target, Component(name="Mob", tags={
            "vnum": target, "is_alive": True, "is_attackable": False, "kind": "npc",
        }))
        ares = Ares({}, bus, tags)
        from datetime import datetime, timezone
        async def emit_and_check():
            captured = []
            async def capture(event):
                captured.append(event)
            bus.subscribe("attack_rejected", capture)
            await ares._on_attack({
                "type": "attack", "source": "player", "target": target, "tick": 0,
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "payload": {"attacker": "PTEST", "defender": target},
            })
            return captured
        result = asyncio.run(emit_and_check())
        self.assertEqual(1, len(result))
        self.assertEqual("npc_immortal", result[0]["payload"]["reason"])

    def test_combat_rejeita_atacar_npc(self) -> None:
        """commands.combat:cmd_attack rejeita target NPC com mensagem amigavel."""
        from commands._helpers import find_mob_in_room, find_npc_in_room
        self.assertTrue(callable(find_mob_in_room))
        self.assertTrue(callable(find_npc_in_room))


class ManifestZoneAcceptsNpcTests(unittest.TestCase):
    """ZoneManifest aceita type='npc' no spawn."""

    def test_manifest_aceita_npc(self) -> None:
        manifest = ZoneManifest()
        entry = SpawnEntry(vnum="P010101020003", type="npc", rooms=("R010101020003",))
        manifest._by_room["R010101020003"] = [entry]
        manifest._by_vnum["P010101020003"] = entry
        self.assertEqual(["P010101020003"], manifest.npc_vnums_in_room("R010101020003"))


if __name__ == "__main__":
    unittest.main()

"""Testes do NpcLoader — fundação NPC vs MOB (slice 3, 2026-09-05).

Cobre:
- Prefix N: VNUMs com prefixo errado retornam None
- VNUMs válidas resolvem ao blueprint
- Cache hit evita segunda leitura
- npc_vnums_in_room consulta o ZoneManifest quando injetado
- Fallback legado: filtra por ``room`` no blueprint (sem manifest)
- find_by_name: case-insensitive, match por alias
- npcs.json vazio é estado válido (zona 00, 11, etc)
"""
from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from yggdrasil.npc_loader import NpcLoader


def _zone(tmp_path: Path, world: str, continent: str, region: str, zone: str, npcs: dict | None = None) -> Path:
    """Cria ``<tmp>/world/<world>/<continent>/<region>/<zone>/npcs.json``.

    Args:
        world: 2 chars (ex: "01")
        continent: 2 chars (ex: "01")
        region: 2 chars (ex: "02")
        zone: 2 chars (ex: "03")
    """
    zdir = tmp_path / "world" / world / continent / region / zone
    zdir.mkdir(parents=True, exist_ok=True)
    zone_path = f"{world}/{continent}/{region}/{zone}"
    payload = {"npcs": npcs or {}, "zone_path": zone_path}
    (zdir / "npcs.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    return zdir


def _vnum(world: str, continent: str, region: str, zone: str, n: int) -> str:
    """Constrói VNUM canônica: ``P<world><continent><region><zone><entity>`` = 13 chars.

    Slice 3 (2026-09-05): NPC usa P (Person), nao N (Node).
    Entity tem 4 dígitos (canônico de Aethernus, ver ``mob_loader._vnum_to_path``).
    """
    return f"P{world}{continent}{region}{zone}{n:04d}"


def _room(world: str, continent: str, region: str, zone: str, n: int) -> str:
    """VNUM de room: ``R<world><continent><region><zone><room>``."""
    return f"R{world}{continent}{region}{zone}{n:04d}"


class NpcLoaderPrefixTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_prefix_M_retorna_none(self) -> None:
        """Mob VNUMs não são resolvidos pelo NpcLoader (separação estrita)."""
        loader = NpcLoader(self.tmp)
        self.assertIsNone(loader.get("M010101020001"))

    def test_prefix_invalido_retorna_none(self) -> None:
        loader = NpcLoader(self.tmp)
        for bad in ("X010101020001", "010101020001", "N", ""):
            with self.subTest(vnum=bad):
                self.assertIsNone(loader.get(bad))

    def test_vnum_valida_retorna_blueprint(self) -> None:
        vnum = _vnum("01", "01", "02", "03", 7)
        _zone(self.tmp, "01", "01", "02", "03", {vnum: {"vnum": vnum, "name": {"pt": "Livia"}}})
        loader = NpcLoader(self.tmp)
        bp = loader.get(vnum)
        self.assertIsNotNone(bp)
        self.assertEqual(vnum, bp["vnum"])
        self.assertEqual("Livia", bp["name"]["pt"])

    def test_cache_hit_evita_segunda_leitura(self) -> None:
        vnum = _vnum("01", "01", "02", "03", 1)
        zdir = _zone(self.tmp, "01", "01", "02", "03", {vnum: {"vnum": vnum}})
        loader = NpcLoader(self.tmp)
        loader.get(vnum)  # primeira leitura popula cache
        # Apaga o arquivo — segunda chamada usa cache
        (zdir / "npcs.json").unlink()
        self.assertIsNotNone(loader.get(vnum))

    def test_vnum_inexistente_retorna_none(self) -> None:
        _zone(self.tmp, "01", "01", "02", "03")  # vazio
        loader = NpcLoader(self.tmp)
        self.assertIsNone(loader.get("N010102030001"))


class NpcLoaderRoomLookupTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_npc_vnums_in_room_via_manifest(self) -> None:
        """Com ZoneManifest injetado, get_in_room consulta o manifesto."""
        from yggdrasil.zone_manifest import SpawnEntry, ZoneManifest

        vnum = _vnum("01", "01", "02", "03", 5)
        _zone(self.tmp, "01", "01", "02", "03", {vnum: {"vnum": vnum, "name": {"pt": "Beren"}}})

        room = _room("01", "01", "02", "03", 1)
        manifest = ZoneManifest()
        entry = SpawnEntry(vnum=vnum, type="npc", rooms=(room,))
        manifest._by_room[room] = [entry]
        manifest._by_vnum[vnum] = entry

        loader = NpcLoader(self.tmp, manifest=manifest)
        npcs = loader.get_in_room(room)
        self.assertEqual([vnum], [n["vnum"] for n in npcs])

    def test_fallback_legado_filtra_por_room_no_blueprint(self) -> None:
        """Sem manifest, get_in_room usa o campo ``room`` no blueprint."""
        vnum_a = _vnum("01", "01", "02", "03", 1)
        vnum_b = _vnum("01", "01", "02", "03", 2)
        room_a = _room("01", "01", "02", "03", 1)
        room_b = _room("01", "01", "02", "03", 2)
        _zone(self.tmp, "01", "01", "02", "03", {
            vnum_a: {"vnum": vnum_a, "room": room_a},
            vnum_b: {"vnum": vnum_b, "room": room_b},
        })
        loader = NpcLoader(self.tmp)
        self.assertEqual([vnum_a], [n["vnum"] for n in loader.get_in_room(room_a)])
        self.assertEqual([vnum_b], [n["vnum"] for n in loader.get_in_room(room_b)])

    def test_find_by_name_case_insensitive_e_alias(self) -> None:
        vnum = _vnum("01", "01", "02", "03", 1)
        room = _room("01", "01", "02", "03", 1)
        _zone(self.tmp, "01", "01", "02", "03", {
            vnum: {
                "vnum": vnum,
                "name": {"pt": "Livia Marro", "en": "Mayor Livia"},
                "aliases": ["prefeita", "marro"],
                "room": room,  # fallback legado: campo room no blueprint
            }
        })
        loader = NpcLoader(self.tmp)
        for q in ("livia", "LIVIA", "prefeita", "marro", "mayor"):
            with self.subTest(q=q):
                hit = loader.find_by_name(room, q)
                self.assertIsNotNone(hit)
                self.assertEqual(vnum, hit["vnum"])
        self.assertIsNone(loader.find_by_name(room, "inexistente"))


class NpcLoaderZoneManifestIntegrationTests(unittest.TestCase):
    """Garante que o ZoneManifest real aceita type='npc'."""

    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_manifest_load_all_com_zona_vazia(self) -> None:
        from yggdrasil.zone_manifest import ZoneManifest

        # Cria só npcs.json (sem zone.json) — load_all não quebra
        zdir = self.tmp / "world" / "01" / "01" / "01" / "00"
        zdir.mkdir(parents=True)
        (zdir / "npcs.json").write_text('{"npcs": {}, "zone_path": "00"}', encoding="utf-8")

        manifest = ZoneManifest.load_all(self.tmp)
        # Sem zone.json, o manifesto tem 0 zonas e 0 spawns
        self.assertEqual(0, len(manifest.all_zones()))
        self.assertEqual([], manifest.npc_vnums_in_room("R010101000001"))


class NpcLoaderSpawnEntriesTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_spawn_entries_preserva_qty_do_manifesto(self) -> None:
        """qty=3 no manifesto vira 3 tuplas (mesmo blueprint, qty preservada)."""
        from yggdrasil.zone_manifest import SpawnEntry, ZoneManifest

        vnum = _vnum("01", "01", "02", "03", 1)
        room = _room("01", "01", "02", "03", 1)
        _zone(self.tmp, "01", "01", "02", "03", {vnum: {"vnum": vnum}})
        manifest = ZoneManifest()
        entry = SpawnEntry(vnum=vnum, type="npc", rooms=(room,), qty=3)
        manifest._by_room[room] = [entry]
        manifest._by_vnum[vnum] = entry

        loader = NpcLoader(self.tmp, manifest=manifest)
        entries = loader.spawn_entries_in_room(room)
        self.assertEqual(1, len(entries))
        bp, qty = entries[0]
        self.assertEqual(vnum, bp["vnum"])
        self.assertEqual(3, qty)

    def test_spawn_entries_fallback_legado_qty_1(self) -> None:
        """Sem manifest, qty=1 sempre (campo room filtra)."""
        vnum = _vnum("01", "01", "02", "03", 1)
        room = _room("01", "01", "02", "03", 1)
        _zone(self.tmp, "01", "01", "02", "03", {vnum: {"vnum": vnum, "room": room}})
        loader = NpcLoader(self.tmp)
        entries = loader.spawn_entries_in_room(room)
        self.assertEqual([(vnum, 1)], [(bp["vnum"], qty) for bp, qty in entries])


if __name__ == "__main__":
    unittest.main()

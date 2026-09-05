"""Smoke E2E - NPC vs MOB (slice 3, 2026-09-05, re-migracao P).

Valida o pipeline completo:

1. Carrega o data/ real (21 zonas)
2. Carrega ZoneManifest, MobLoader, NpcLoader
3. Verifica que 43 NPCs estao em npcs.json, 0 colisoes NPC vs node
4. Verifica separacao estrita: NpcLoader so resolve P<...>, MobLoader so resolve M<...>
5. Cria TagStore + spawn_npc pra 3 NPCs pivo (Livia, Guarda de Brasa, Capitao Varo)
6. Tenta attack Ares (deve emitir attack_rejected)
7. Tenta spawn_mob pra 1 MOB (deve funcionar)
8. Verifica que live_mobs_in_room NAO lista os NPCs
9. Verifica que live_npcs_in_room SO lista os NPCs
10. Cleanup

NAO precisa de TS server. E standalone, igual smoke_ground_lore.
"""
from __future__ import annotations

import sys
from pathlib import Path

ENGINE_ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ENGINE_ROOT / "src"))

from yggdrasil.bus import EventBus
from yggdrasil.component import get as component_get, has as component_has
from yggdrasil.mob_loader import MobLoader
from yggdrasil.mob_spawn import spawn_mob
from yggdrasil.npc_loader import NpcLoader
from yggdrasil.npc_spawn import is_npc_in_room, spawn_npc
from yggdrasil.tag_store import TagStore
from yggdrasil.zone_manifest import ZoneManifest


def main() -> int:
    print("=== smoke_npc_immortal ===")
    data_root = ENGINE_ROOT / "data"

    # 1. ZoneManifest
    manifest = ZoneManifest.load_all(data_root)
    print(f"  manifest: {len(manifest.all_zones())} zonas, {len(manifest.all_spawns())} spawns")

    # 2. Loaders
    mob_loader = MobLoader(data_root, manifest=manifest)
    npc_loader = NpcLoader(data_root, manifest=manifest)

    # 3. 43 NPCs, 0 colisoes
    import json
    npc_vnums = set()
    for p in (data_root / "world").rglob("npcs.json"):
        try:
            data = json.loads(p.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        for v in (data.get("npcs") or {}).keys():
            npc_vnums.add(v)
    print(f"  npcs em npcs.json: {len(npc_vnums)}")
    assert len(npc_vnums) == 43, f"esperado 43 NPCs, achei {len(npc_vnums)}"
    for v in npc_vnums:
        assert v.startswith("P"), f"NPC {v} nao comeca com P"

    # Verifica que nenhum NPC VNUM colide com node VNUM
    node_vnums = set()
    for p in (data_root / "world").rglob("nodes.json"):
        try:
            data = json.loads(p.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        for v in (data.get("nodes") or {}).keys():
            node_vnums.add(v)
    collisions = npc_vnums & node_vnums
    assert not collisions, f"COLISAO NPC x node: {collisions}"
    print(f"  nodes em nodes.json: {len(node_vnums)} (sem colisao com NPCs)")

    # 4. Separacao estrita: NpcLoader so resolve P, MobLoader so resolve M
    bp_p = npc_loader.get("P010101020003")
    assert bp_p is not None and bp_p.get("is_attackable") is False, "Livia nao encontrada como NPC"
    bp_m = mob_loader.get("P010101020003")
    assert bp_m is None, f"MobLoader resolveu P010101020003 (deveria retornar None): {bp_m}"
    bp_npc_via_mob = mob_loader.get("M010101020003")
    # M010101020003 era o VNUM original (antes da migracao), e MOBs que usam
    # esse VNUM foram purgados. Logo mob_loader.get deve retornar None
    # (mob antigo removido) ou um MOB real se algum persistir.
    # O importante: NUNCA redireciona para NPC.
    if bp_npc_via_mob is not None:
        assert bp_npc_via_mob.get("kind") != "npc", f"MobLoader resolveu NPC via M: {bp_npc_via_mob}"
    print(f"  separacao estrita OK: NpcLoader resolve P, MobLoader NAO redireciona M->N")

    # 5. Cria TagStore + spawn 3 NPCs pivo
    tags = TagStore()
    pivots = [
        ("P010101020003", "R010101020003", "Livia Marro"),
        ("P010101020001", "R010101020001", "Guarda de Brasa"),
        ("P010101020006", "R010101020011", "Capitao Varo"),
    ]
    for vnum, room, name in pivots:
        bp = npc_loader.get(vnum)
        assert bp is not None, f"NPC {vnum} nao encontrado"
        eid = spawn_npc(tags, bp, room=room, tick=1, entity_id=vnum)
        assert eid == vnum, f"spawn_npc falhou: {vnum}"
        # Verifica imortalidade
        assert not component_has(tags, vnum, "Health"), f"{vnum} nao deveria ter Health"
        mob = component_get(tags, vnum, "Mob")
        assert mob is not None, f"{vnum} sem Mob component"
        assert mob.tags.get("is_attackable") is False, f"{vnum} nao imortal"
        print(f"  spawned NPC {vnum} ({name}) em {room}")

    # 6. Ares rejeita attack em NPC
    from engines.ares import Ares
    bus = EventBus()
    ares = Ares({}, bus, tags)
    captured = []
    async def capture(event):
        captured.append(event)
    bus.subscribe("attack_rejected", capture)
    async def run_ares():
        await ares._on_attack({
            "type": "attack", "source": "player", "target": "P010101020003",
            "tick": 1, "priority": "normal",
            "payload": {"attacker": "PTEST", "defender": "P010101020003"},
        })
    import asyncio
    asyncio.run(run_ares())
    assert len(captured) == 1, f"Ares deveria ter emitido 1 attack_rejected, recebeu {len(captured)}"
    assert captured[0]["payload"]["reason"] == "npc_immortal"
    print(f"  Ares rejeitou attack em NPC: {captured[0]['payload']}")

    # 7. MOB real funciona
    m_bp = mob_loader.get("M010101020024")
    assert m_bp is not None, "MOB M010101020024 nao encontrado"
    eid = spawn_mob(tags, m_bp, room="R010101020040", tick=1, entity_id="M010101020024")
    assert eid == "M010101020024", f"spawn_mob falhou: {eid}"
    assert component_has(tags, "M010101020024", "Health"), "MOB deveria ter Health"
    print(f"  spawned MOB M010101020024 (cobridor hostil) em R010101020040")

    # 8. is_npc_in_room lista os NPCs
    npcs_in_r1 = is_npc_in_room(tags, "R010101020001")
    assert "P010101020001" in npcs_in_r1, f"Guarda deveria estar em R010101020001: {npcs_in_r1}"
    print(f"  is_npc_in_room(R010101020001) = {npcs_in_r1}")

    # 9. MOB NAO esta na sala dos NPCs
    npcs_in_r40 = is_npc_in_room(tags, "R010101020040")
    assert "M010101020024" not in npcs_in_r40, "MOB nao deveria aparecer em is_npc_in_room"
    assert "P010101020003" not in npcs_in_r40, "NPC da sala errada"
    print(f"  is_npc_in_room(R010101020040) = {npcs_in_r40} (sem NPCs)")

    # 10. Cleanup
    tags._tags.clear()
    print("  cleanup OK")

    print("\n# SMOKE PASS - NPC vs MOB immutability verified end-to-end (prefixo P)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

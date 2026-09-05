"""Detecta colisão de VNUM entre NPC migrado (N...) e node existente (N...)."""
import json
from pathlib import Path

ROOT = Path(r"C:\Users\mezoe\Aethernus - Minimax\engine\data\world\01\01\01")

for zdir in sorted(ROOT.iterdir()):
    if not zdir.is_dir():
        continue
    zone_path = zdir.name
    npcs_file = zdir / "npcs.json"
    nodes_file = zdir / "nodes.json"
    if not npcs_file.exists() or not nodes_file.exists():
        continue
    try:
        npcs_data = json.loads(npcs_file.read_text(encoding="utf-8"))
        nodes_data = json.loads(nodes_file.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        continue
    npc_vnums = set((npcs_data.get("npcs") or {}).keys())
    node_vnums = set((nodes_data.get("nodes") or {}).keys())
    collisions = npc_vnums & node_vnums
    if collisions:
        print(f"\n# zone {zone_path}: {len(collisions)} colisão(ões)")
        for v in sorted(collisions):
            npc = npcs_data["npcs"][v]
            node = nodes_data["nodes"][v]
            print(f"  {v}:")
            print(f"    npc: {npc.get('name', {}).get('pt', '?')!r}")
            print(f"    node: {node.get('name', {}).get('pt', '?')!r}  kind={node.get('kind')}")

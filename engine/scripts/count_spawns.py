import json
from pathlib import Path

total_npc = 0
total = 0
for zp in sorted(Path(r"C:\Users\mezoe\Aethernus - Minimax\engine\data\world").rglob("zone.json")):
    data = json.loads(zp.read_text(encoding="utf-8"))
    spawns = data.get("spawn", [])
    npcs = [s for s in spawns if s.get("type") == "npc"]
    total_npc += len(npcs)
    total += len(spawns)
    if npcs:
        rel = zp.parent.relative_to(Path(r"C:\Users\mezoe\Aethernus - Minimax\engine\data\world")).as_posix()
        print(f"  {rel}: {len(npcs)} npc spawn(s)")
print(f"\nspawns npc: {total_npc}, total: {total}")

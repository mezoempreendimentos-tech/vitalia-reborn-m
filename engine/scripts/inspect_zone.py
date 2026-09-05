import json
data = json.load(open(r"C:\Users\mezoe\Aethernus - Minimax\engine\data\world\01\01\01\02\zone.json", encoding="utf-8"))
spawns = data.get("spawn", [])
print("Total spawns:", len(spawns))
by_type = {}
for s in spawns:
    t = s.get("type", "?")
    by_type.setdefault(t, []).append(s)
for t, lst in by_type.items():
    print(f"type={t}: {len(lst)}")
    for s in lst[:3]:
        v = s.get("vnum", "?")
        print(f"  {v}")

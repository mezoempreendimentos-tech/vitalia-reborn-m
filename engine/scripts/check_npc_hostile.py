import json
npcs = json.load(open(r"C:\Users\mezoe\Aethernus - Minimax\engine\data\world\01\01\01\02\npcs.json", encoding="utf-8"))
for v in ["N010101020019", "N010101020020", "N010101020021", "N010101020022", "N010101020023", "N010101020029"]:
    n = npcs.get("npcs", {}).get(v)
    if n:
        print(v, "is_hostile=", n.get("is_hostile"), "is_attackable=", n.get("is_attackable"))

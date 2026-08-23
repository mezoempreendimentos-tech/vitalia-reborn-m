"""Smoke E2E: confirma que TODOS os mobs/items/nodes de TODAS as zonas
têm campo `short` em PT (e nome não-vazio).

Rodar após `apply_short_lore.py --apply` para garantir que não
sobrou nenhuma entidade sem `short` no repositório.
"""
import json
import sys
from pathlib import Path

DATA = Path("C:/Users/mezoe/Aethernus - Minimax/engine/data/world")

missing = []
totals = {"mobs": 0, "items": 0, "nodes": 0}

for zone_dir in sorted(DATA.glob("*/*/*/*")):
    if not zone_dir.is_dir():
        continue
    for kind, fname, container in [
        ("mobs", "mobs.json", "mobs"),
        ("items", "objects.json", "objects"),
        ("nodes", "nodes.json", "nodes"),
    ]:
        f = zone_dir / fname
        if not f.exists():
            continue
        try:
            data = json.loads(f.read_text(encoding="utf-8"))
        except Exception as e:
            print(f"! erro {f}: {e}")
            continue
        for vnum, ent in data.get(container, {}).items():
            if not isinstance(ent, dict):
                continue
            totals[kind] += 1
            short = ent.get("short", {})
            if not isinstance(short, dict):
                missing.append(f"{kind}::{f.relative_to(DATA)}::{vnum} short not dict")
                continue
            pt = short.get("pt", "")
            if not pt or not pt.strip():
                missing.append(f"{kind}::{f.relative_to(DATA)}::{vnum} short.pt vazio")

print(f"=== TOTAIS ===")
for k, n in totals.items():
    print(f"  {k}: {n}")
print(f"\n=== MISSING/EMPTY ===")
if missing:
    for m in missing[:20]:
        print(f"  X {m}")
    if len(missing) > 20:
        print(f"  ... +{len(missing) - 20} mais")
    sys.exit(1)
else:
    print("  (nenhum — todas as entidades tem short.PT)")
    sys.exit(0)

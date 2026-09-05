"""Reescreve npcs.json com formato canônico, sem prefixo estranho."""
import json
from pathlib import Path

root = Path("C:/Users/mezoe/Aethernus - Minimax/engine/data/world/01/01/01")
count = 0
for p in root.rglob("npcs.json"):
    raw = p.read_bytes()
    # Remove BOM se tiver
    if raw.startswith(b"\xef\xbb\xbf"):
        raw = raw[3:]
    text = raw.decode("utf-8").lstrip()  # strip whitespace no início
    data = json.loads(text)
    zone_path = data.get("zone_path", p.parent.relative_to(root).as_posix())
    # Reescreve com zone_path consistente
    data["zone_path"] = zone_path
    data.setdefault("npcs", {})
    data.setdefault("_meta", {})
    if not data["_meta"].get("zone"):
        data["_meta"]["zone"] = zone_path.split("/")[-1]
    data["_meta"].setdefault("schema", "npcs-v1")
    data["_meta"].setdefault("created_by", "Mavis (NPC vs MOB foundation, slice 3)")
    data["_meta"].setdefault("created_on", "2026-09-05")
    # Escreve sem BOM, com LF
    p.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    count += 1
    print(f"rewrote {p.name} (zone={zone_path})")
print(f"\n# total: {count} files")

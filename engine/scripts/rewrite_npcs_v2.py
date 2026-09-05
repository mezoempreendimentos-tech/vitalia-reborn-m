"""Reescreve TODOS os npcs.json com formato canônico. Idempotente."""
import json
from pathlib import Path

ROOT = Path(r"C:\Users\mezoe\Aethernus - Minimax\engine\data\world\01\01\01")
SCHEMA = "npcs-v1"
CREATED_BY = "Mavis (NPC vs MOB foundation, slice 3)"
CREATED_ON = "2026-09-05"

count = 0
for zdir in sorted(ROOT.iterdir()):
    if not zdir.is_dir():
        continue
    zone_path = zdir.name
    npcs_file = zdir / "npcs.json"
    # Tenta preservar NPCs já escritos (idempotente)
    npcs: dict = {}
    if npcs_file.exists():
        raw = npcs_file.read_bytes()
        if raw.startswith(b"\xef\xbb\xbf"):
            raw = raw[3:]
        text = raw.decode("utf-8").lstrip()
        try:
            data = json.loads(text)
            if isinstance(data, dict):
                npcs = data.get("npcs", {}) or {}
        except json.JSONDecodeError:
            pass  # arquivo corrompido, vai ser reescrito limpo
    payload = {
        "npcs": npcs,
        "_meta": {
            "zone": zone_path,
            "schema": SCHEMA,
            "created_by": CREATED_BY,
            "created_on": CREATED_ON,
        },
        "zone_path": zone_path,
    }
    npcs_file.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    count += 1
    print(f"wrote {npcs_file}")

print(f"\n# total: {count} files rewritten")

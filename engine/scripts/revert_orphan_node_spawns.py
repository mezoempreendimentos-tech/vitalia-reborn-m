"""Reverte spawns de node orfaos (VNUM 0801+ -> canonico 0001+)."""
import json
import os
import tempfile
from pathlib import Path

data_root = Path(r"C:\Users\mezoe\Aethernus - Minimax\engine\data\world")
NODE_OFFSET = 800


def _atomic_write(path: Path, payload: dict) -> None:
    fd, tmp = tempfile.mkstemp(dir=str(path.parent), prefix=".rev_", suffix=".json.tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(payload, f, ensure_ascii=False, indent=2)
            f.write("\n")
        os.replace(tmp, path)
    except Exception:
        if os.path.exists(tmp):
            os.unlink(tmp)
        raise


total_reverted = 0
total_files = 0
for zp in sorted(data_root.rglob("zone.json")):
    try:
        data = json.loads(zp.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        continue
    changed = False
    for entry in (data.get("spawn") or []):
        if not isinstance(entry, dict):
            continue
        v = str(entry.get("vnum", ""))
        t = str(entry.get("type", ""))
        if t != "node":
            continue
        if not v.startswith("N"):
            continue
        if int(v[-4:]) < NODE_OFFSET:
            continue
        # orfao: reverter
        head = v[:-4]
        entity = int(v[-4:]) - NODE_OFFSET
        new = f"{head}{entity:04d}"
        entry["vnum"] = new
        changed = True
        total_reverted += 1
    if changed:
        _atomic_write(zp, data)
        total_files += 1
        print(f"  wrote {zp.relative_to(data_root)}")

print(f"\n# {total_reverted} spawn(s) revertido(s) em {total_files} arquivo(s)")

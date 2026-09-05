"""Strip BOM de npcs.json — utility one-shot."""
import json
from pathlib import Path

root = Path("C:/Users/mezoe/Aethernus - Minimax/engine/data/world/01/01/01")
for p in root.rglob("npcs.json"):
    raw = p.read_bytes()
    if raw.startswith(b"\xef\xbb\xbf"):
        raw = raw[3:]
    text = raw.decode("utf-8").lstrip()
    try:
        data = json.loads(text)
    except json.JSONDecodeError as e:
        print(f"SKIP (still broken): {p}: {e}")
        continue
    p.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"cleaned {p}")

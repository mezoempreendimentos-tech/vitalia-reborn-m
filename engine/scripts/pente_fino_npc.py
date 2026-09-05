"""Pente fino: procura referencias a VNUM NPC em codigo.

Apos re-migracao NPC para P<...>, este script detecta referencias
esquecidas a M<...> (legado) ou N<...> (colisao com node).
"""
import re
from pathlib import Path

# VNUMs NPC (zona 02, base 0001-0030) que existem em P<...> (canonico)
NPC_BASES = [
    "010101020003", "010101020004", "010101020005", "010101020006",
    "010101020007", "010101020008", "010101020009", "010101020010",
    "010101020011", "010101020012", "010101020013", "010101020014",
    "010101020015", "010101020016", "010101020017", "010101020018",
    "010101020019", "010101020020", "010101020021", "010101020022",
    "010101020023", "010101020029", "010101020030",
]

ROOT = Path(r"C:\Users\mezoe\Aethernus - Minimax\engine")

print("=" * 60)
print("PENTE FINO: referencias a VNUMs NPC em codigo (apos re-migracao P)")
print("=" * 60)
print()
for prefix, label in [("P", "canonico (P, esperado)"), ("M", "legado (M, deve ser P)"), ("N", "node (N, NAO NPC)")]:
    total = 0
    by_file = {}
    for p in ROOT.rglob("*.py"):
        s = str(p)
        if "pycache" in s or "smoke_out" in s or ".bak" in s or ".removed" in s:
            continue
        try:
            text = p.read_text(encoding="utf-8")
        except Exception:
            continue
        for base in NPC_BASES:
            pattern = rf"\b{prefix}{base}\b"
            matches = re.findall(pattern, text)
            if matches:
                total += len(matches)
                rel = p.relative_to(ROOT).as_posix()
                by_file.setdefault(rel, []).extend(matches)
    print(f"[{prefix}] {label}: {total} refs")
    for f, lst in sorted(by_file.items()):
        unique = sorted(set(lst))
        print(f"  {f}: {len(lst)} ({unique[:3]}{'...' if len(unique) > 3 else ''})")
    print()

"""Substitui VNUMs de NPC N<...> -> P<...> em citadel + sarn.json.

Tambem converte chaves M<...>: (legado) em P<...>:, no artisan_workshop_state.
"""
from pathlib import Path

FILES = [
    Path(r"C:\Users\mezoe\Aethernus - Minimax\engine\src\engines\citadel\__init__.py"),
    Path(r"C:\Users\mezoe\Aethernus - Minimax\engine\live\citadel\sarn.json"),
]

# 43 VNUMs que eram NPC (M original -> N na migracao antiga -> P agora)
NPC_BASE = [
    "010101020003", "010101020004", "010101020005", "010101020006",
    "010101020007", "010101020008", "010101020009", "010101020010",
    "010101020011", "010101020012", "010101020013", "010101020014",
    "010101020015", "010101020016", "010101020017", "010101020018",
    "010101020019", "010101020020", "010101020021", "010101020022",
    "010101020023", "010101020029", "010101020030",
    "010101030001", "010101040001", "010101050001", "010101060001",
    "010101070001", "010101080001", "010101090001", "010101100001",
    "010101110001", "010101120001", "010101130001", "010101140001",
    "010101150001", "010101160001", "010101170001", "010101180001",
    "010101190001", "010101200001", "010101210001",
]

# Para cada base, gera N<base> e M<base> (legado)
REPLACEMENTS = []
for base in NPC_BASE:
    REPLACEMENTS.append((f"N{base}", f"P{base}"))
    REPLACEMENTS.append((f"M{base}", f"P{base}"))

for f in FILES:
    text = f.read_text(encoding="utf-8")
    original = text
    for old, new in REPLACEMENTS:
        # Substitui em qualquer contexto: aspas duplas, espaço, dois pontos
        text = text.replace(f'"{old}"', f'"{new}"')
        text = text.replace(f' {old}"', f' {new}"')
        text = text.replace(f'"{old}:', f'"{new}:')
    if text != original:
        f.write_text(text, encoding="utf-8")
        n_n = original.count('"N0101010') - text.count('"N0101010')
        n_m = original.count('"M0101010') - text.count('"M0101010')
        n_p = text.count('"P0101010')
        print(f"wrote {f.name}: {n_n} N->P, {n_m} M->P, total P refs agora: {n_p}")
    else:
        print(f"{f.name}: nada a mudar")

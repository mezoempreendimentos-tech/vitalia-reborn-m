"""Adiciona campos `short` e `long` em todos os items dos blueprints de objetos.

- `short`: descrição breve (1-3 palavras) usada em listas inline (room, inventário, equipamento)
- `long`: descrição longa usada pelo comando `examine` (espelha `description` para compat)

Idempotente: se já tiver `short`/`long`, mantém.
"""
import json
import pathlib

# Mapeamento manual de vnum → short pt/en
SHORT_DESCRIPTIONS = {
    "O010101020090": {
        "pt": "espada curta",
        "en": "short sword",
    },
    "O010101020091": {
        "pt": "gibão de couro",
        "en": "studded leather jacket",
    },
    "O010101020092": {
        "pt": "anel de cobre",
        "en": "copper ring",
    },
    "O010101020093": {
        "pt": "escudo de carvalho",
        "en": "oak shield",
    },
    "O010101020094": {
        "pt": "capuz de lã",
        "en": "wool hood",
    },
    "O010101020095": {
        "pt": "brinco de prata",
        "en": "silver earring",
    },
    "O010101020096": {
        "pt": "pulseira de couro",
        "en": "leather wristband",
    },
    "O010101020097": {
        "pt": "tocha de piche",
        "en": "pitch torch",
    },
    "O010101020098": {
        "pt": "lanterna ígnea",
        "en": "fiery lantern",
    },
    # Limbo native items (01/01/01/01)
    "O010101010001": {"pt": "faca de cozinha", "en": "kitchen knife"},
    "O010101010002": {"pt": "martelo de ferreiro", "en": "smithing hammer"},
    "O010101010003": {"pt": "frigideira", "en": "frying pan"},
    "O010101010004": {"pt": "torta de frutas", "en": "fruit tart"},
    "O010101010005": {"pt": "tangerina", "en": "tangerine"},
    "O010101010006": {"pt": "pergaminho de receita", "en": "recipe scroll"},
    "O010101010007": {"pt": "pergaminho élfico", "en": "elven recipe scroll"},
    "O010101010008": {"pt": "bilhete dobrado", "en": "folded note"},
    "O010101010009": {"pt": "grimório empoeirado", "en": "dusty grimoire"},
    "O010101010010": {"pt": "pão de frutas", "en": "fruit bread"},
}


def patch_objects_json(path: pathlib.Path) -> int:
    """Adiciona short/long aos items. Retorna número de items atualizados."""
    data = json.loads(path.read_text(encoding="utf-8"))
    objs = data.get("objects", {})
    updated = 0
    for vnum, item in objs.items():
        if vnum not in SHORT_DESCRIPTIONS:
            continue
        short_pt_en = SHORT_DESCRIPTIONS[vnum]
        if "short" not in item:
            item["short"] = short_pt_en
        # Espelha `description` em `long` (mantém compat com código que lê `description`)
        if "long" not in item and "description" in item:
            item["long"] = dict(item["description"])
        updated += 1
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    return updated


def main():
    base = pathlib.Path("C:/Users/mezoe/Aethernus - Minimax/engine/data/world")
    paths = [
        base / "01/01/01/01/objects.json",  # Limbo native
        base / "01/01/01/02/objects.json",  # Valedouro
    ]
    for p in paths:
        if p.exists():
            n = patch_objects_json(p)
            print(f"  {p.relative_to(base.parent)}: {n} items atualizados")


if __name__ == "__main__":
    main()

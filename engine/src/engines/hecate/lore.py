"""Hécate lore — seleciona o i18n key + cor por (verb, elements, adverb, outcome).

Engine-side: engine conhece o mundo (mob vnum, elementos do spell, etc).
Aqui só resolve: dado os ingredientes do spell, qual é a lore key + params.

Quem renderiza (player.py) aplica o i18n pick + cores. Isso mantém a
fronteira "engine conhece mundo, presentation conhece forma".

Estrutura de dados (data/hecate/lore.json):
    outcomes:
      hit_1: { <element>: { target, self }, ... }
      hit_2: { <elem_a>_<elem_b>: { target, self }, ... }
      hit_3: { <combo_name>: { target, self }, ... }
      hit_3plus_generic: { target, self }
      save:  { <element>: <key>, ... }
    room:   { <element>: <key>, ... }
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

# Tabela categoria → cor (c_X token) — categorias vêm do Element.element field.
# Engine passa all_elements = [primary.element, ...] onde element é "fire"/"air"/etc.
CATEGORY_COLOR: dict[str, str] = {
    "fire": "c_damage",
    "air": "c_info",
    "earth": "c_earth",
    "water": "c_magic",
    "ice": "c_magic",
    "lightning": "c_lightning",
}

# Combos de 3 elementos com lore especial (vs generic). Usa categorias.
COMBO_3_LORE: dict[frozenset[str], str] = {
    frozenset({"fire", "air", "earth"}): "fireball",
    frozenset({"water", "air", "ice"}): "blizzard",
    frozenset({"air", "water", "lightning"}): "thunderstorm",
    frozenset({"fire", "water", "earth"}): "steam_burst",
    frozenset({"fire", "ice", "earth"}): "meteoric_strike",
    frozenset({"fire", "lightning", "air"}): "firestorm",
    frozenset({"water", "ice", "lightning"}): "frozen_wind",
}


def _load_lore_table(hecate_data_dir: Path) -> dict[str, Any]:
    """Carrega lore.json. `hecate_data_dir` é a pasta data/hecate/ (não a raiz).

    Se o arquivo não existe (ex: test fixture sem lore.json), retorna dict
    vazio. `pick_lore` então usa os fallbacks hardcoded.
    """
    path = hecate_data_dir / "lore.json"
    if not path.exists():
        return {}
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def _category(elements: list[str]) -> str:
    """Retorna a categoria do PRIMEIRO elemento (primary = primeiro).

    Aceita tanto categorias canônicas (fire/air/earth/water/ice/lightning)
    quanto element words (ignis/aer/terra/aqua/glacies/fulmen), com fallback
    pra lowercase do input se não reconhecido.
    """
    if not elements:
        return "true"
    raw = elements[0].lower()
    # Já é categoria canônica?
    if raw in CATEGORY_COLOR:
        return raw
    # É um element word?
    WORD_TO_CAT = {
        "ignis": "fire", "incendium": "fire", "pyra": "fire",
        "aer": "air", "ventus": "air", "caligo": "air",
        "terra": "earth", "humus": "earth", "petra": "earth",
        "aqua": "water", "marina": "water", "unda": "water",
        "glacies": "ice", "gelu": "ice", "nix": "ice",
        "fulmen": "lightning", "tempestas": "lightning", "fulgor": "lightning",
    }
    return WORD_TO_CAT.get(raw, raw)


def _resolve_hit(
    n: int,
    elements: list[str],
    table: dict[str, Any],
) -> tuple[str, dict[str, Any]]:
    """Resolve o outcome 'hit' → (lore_key, params)."""
    cat = _category(elements)
    outcomes = table.get("outcomes", {})
    if n == 1:
        node = outcomes.get("hit_1", {}).get(cat)
        if node:
            return node.get("target", ""), {"primary_category": cat}
        return _fallback_hit(cat)
    if n == 2:
        a, b = sorted(elements)
        ca, cb = _category([a]), _category([b])
        combo = f"{ca}_{cb}"
        node = outcomes.get("hit_2", {}).get(combo)
        if node:
            return node.get("target", ""), {"primary_category": cat, "combo": combo}
        return _fallback_hit(cat)
    if n == 3:
        combo = COMBO_3_LORE.get(frozenset(elements))
        if combo:
            node = outcomes.get("hit_3", {}).get(combo)
            if node:
                return node.get("target", ""), {"combo": combo, "primary_category": cat}
        return _generic_hit(3, cat)
    # n >= 4
    return _generic_hit(n, cat)


def _fallback_hit(cat: str) -> tuple[str, dict[str, Any]]:
    """Se a key específica não existe, usa o generic de hit_1."""
    return f"hecate.lore.hit.{cat}.target", {"primary_category": cat}


def _generic_hit(n: int, cat: str) -> tuple[str, dict[str, Any]]:
    return "hecate.lore.hit.composite.target", {"primary_category": cat, "n": n}


def _save_key(cat: str) -> str:
    return f"hecate.lore.save.{cat}"


def _room_key(cat: str) -> str:
    return f"hecate.lore.room.{cat}"


def pick_lore(
    elements: list[str],
    adverb: str,
    outcome: str,
    hecate_data_dir: Path,
) -> tuple[str, str, dict[str, Any]]:
    """Resolve (lore_key, color_token, params) para um spell.

    Args:
        elements: lista de elementos do spell (1 a 6).
        adverb: "target" | "self" | "room".
        outcome: "hit" | "save" | "fizzle".
        hecate_data_dir: pasta data/hecate/ (contém lore.json).

    Returns:
        Tupla (lore_key, color_token, params) onde:
            - lore_key: chave i18n a ser resolvida pelo handler.
            - color_token: token `{c_X}` pra colorir a mensagem.
            - params: dict com placeholders do template (além de {target_name}
              e {caster_name} que o handler adiciona).

    Nunca lança exceção — se faltar uma chave, usa o fallback do elemento
    primário ou um generic.
    """
    table = _load_lore_table(hecate_data_dir)
    cat = _category(elements)
    color = CATEGORY_COLOR.get(cat, "c_damage")
    base_params: dict[str, Any] = {"primary_category": cat, "n": len(elements)}

    if outcome == "fizzle":
        # Fizzle já tem flavor_1..5 (5 templates). O handler sorteia.
        return "hecate.fizzle.flavor_X", "c_muted", base_params

    if outcome == "save":
        # Save: por categoria
        return _save_key(cat), "c_info", base_params

    # outcome == "hit"
    if adverb == "room":
        # 3rd-person pra outros
        if len(elements) >= 3:
            return "hecate.lore.room.composite", color, base_params
        return _room_key(cat), color, base_params

    # adverb == "target" | "self"
    key, params = _resolve_hit(len(elements), elements, table)

    # Adapta pra self se adverb == "self"
    if adverb == "self":
        # self usa .self em vez de .target
        if key.endswith(".target"):
            key = key[:-len(".target")] + ".self"
        elif key == "hecate.lore.hit.composite.target":
            key = "hecate.lore.hit.composite.self"
    return key, color, params

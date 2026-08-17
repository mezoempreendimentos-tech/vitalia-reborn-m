"""Casting — resolve e parse do spell (parse_cast_input, resolve_spell).

Slice 2: aceita 2+ elementos (fusões). Cada (verb, element) é uma
"entry" no EffectTable — funciona como primary se for o primeiro
elemento, additional se for dos demais.

Fizzle logic:
    1 elem: 0% (sempre funciona se MP/codex ok)
    2+ elem, NÃO em known_fusions: 100% fizzle (unstudied)
    2 elem, studied: 0% fizzle
    3 elem, studied: fizzle_chance_3plus
    4 elem, studied: fizzle_chance_3plus × 2
    N elem, studied: fizzle_chance_3plus × (n-2)

API:
    parse_cast_input(args: list[str]) -> tuple[str, list[str], str | None, str | None]
        → (verb, elements, adverb, target_name)
    resolve_spell(verb, elements, adverb, ...) -> dict

O emit do `spell_cast` event é feito inline em Hecate._on_cast_attempt
(engine-side, padrão MUD: Discworld/MUME). Hécate anexa `lore_key`,
`lore_color`, `lore_params` no payload (v0.2.0+).
"""
from __future__ import annotations

import logging
from typing import Any

from .adverbs import AdverbRegistry
from .elements import Element, ElementRegistry
from .effects import EffectTable

log = logging.getLogger("yggdrasil.engines.hecate.casting")


# Verbos canônicos
CANONICAL_VERBS = {
    "cast", "evoke", "abjure", "enchant", "illude", "divine",
    "necromance", "transmute",
}


def parse_cast_input(
    args: list[str],
) -> tuple[str | None, list[str], str | None, str | None]:
    """Parse `cast ignis no alvo espectro` → ("cast", ["ignis"], "target", "espectro")

    Returns:
        (verb, elements, adverb, target_name)
        verb = None se args inválido.
        elements = [] se nenhum elemento identificado.
        adverb = None se não tem.
        target_name = None se não tem.
    """
    if not args:
        return None, [], None, None
    # args[0] = verb
    verb = args[0].lower()
    if verb not in CANONICAL_VERBS:
        return None, [], None, None
    rest = args[1:]
    elements: list[str] = []
    adverb: str | None = None
    target: str | None = None
    # Tokens que são preposição antes do adverb
    prepositions = {"em", "no", "na", "à", "a"}
    # Tokens que SÓ aparecem como parte de adverb
    adverb_keywords = {
        "self": "self", "si": "self", "eu": "self", "mim": "self",
        "target": "target", "alvo": "target", "inimigo": "target", "mob": "target",
        "room": "room", "sala": "room", "area": "room", "área": "room",
    }
    skip_next_prep = False
    for i, token in enumerate(rest):
        tl = token.lower()
        if skip_next_prep:
            skip_next_prep = False
            if tl in adverb_keywords:
                adverb = adverb_keywords[tl]
                continue
            # prep sem adverb depois: ignora
            continue
        if adverb is None and tl in prepositions and elements:
            skip_next_prep = True
            continue
        if adverb is None and tl in adverb_keywords and elements:
            adverb = adverb_keywords[tl]
            continue
        if adverb in ("target", "room") and target is None:
            # primeiro token depois do adverb de target/room é o alvo
            target = token
            continue
        # default: é element word
        elements.append(tl)
    return verb, elements, adverb, target


def resolve_spell(
    verb: str,
    elements_raw: list[str],
    adverb_raw: str | None,
    element_reg: ElementRegistry,
    adverb_reg: AdverbRegistry,
    effects: EffectTable,
    default_adverb_key: str = "self",
    known_fusions: set[str] | None = None,
    fizzle_chance_3plus: float = 0.05,
) -> dict[str, Any]:
    """Resolve (verb, elements, adverb) → effect entry.

    Fizzle logic:
        1 elem: 0% (sempre funciona se MP/codex ok)
        2+ elem, NÃO em known_fusions: 100% fizzle (unstudied)
        2 elem, studied: 0% fizzle
        3 elem, studied: fizzle_chance_3plus
        4 elem, studied: fizzle_chance_3plus × 2
        N elem, studied: fizzle_chance_3plus × (n-2)

    Returns:
        Sucesso: {
            "ok": True,
            "spell_key": "cast.ignis.aer.target",
            "primary": Element, "additional": [Element, ...],
            "primary_effect": dict, "additional_effects": [dict, ...],
            "adverb": Adverb,
            "fizzle_chance": float (0.0-1.0),
        }
        Falha: {"ok": False, "reason": str, **params}
    """
    if not elements_raw:
        return {"ok": False, "reason": "no_elements"}
    if verb not in CANONICAL_VERBS:
        return {"ok": False, "reason": "unknown_verb", "verb": verb}

    # Resolve elements
    resolved_elements: list[Element] = []
    for word in elements_raw:
        elem = element_reg.resolve(word)
        if elem is None:
            return {"ok": False, "reason": "unknown_element", "word": word}
        resolved_elements.append(elem)

    # Resolve adverb
    if adverb_raw:
        adv = adverb_reg.resolve(adverb_raw)
        if adv is None:
            return {"ok": False, "reason": "unknown_adverb", "word": adverb_raw}
    else:
        adv = adverb_reg.get(default_adverb_key)
        if adv is None:
            return {"ok": False, "reason": "no_default_adverb"}

    primary = resolved_elements[0]
    additional = resolved_elements[1:]

    # Look up effect entries
    # Slice 4: t2/t3 elements têm name_en diferente (incendium, pyra, etc),
    # mas o effect table só tem entries pelo name_en do t1 (ignis).
    # Fall back chain:
    #   1. name_en do tier atual (cast.incendium)
    #   2. element type (cast.fire)
    #   3. name_en do t1 derivado (cast.ignis) via mapeamento
    ELEMENT_TYPE_TO_T1 = {
        "fire": "ignis", "air": "aer", "earth": "terra",
        "water": "aqua", "ice": "glacies", "lightning": "fulmen",
    }
    primary_t1_word = ELEMENT_TYPE_TO_T1.get(primary.element, primary.name_en)
    primary_effect = effects.get(verb, primary.name_en)
    if primary_effect is None:
        primary_effect = effects.get(verb, primary.element)
    if primary_effect is None:
        primary_effect = effects.get(verb, primary_t1_word)
    if primary_effect is None:
        return {
            "ok": False,
            "reason": "no_such_spell",
            "spell": f"{verb}.{primary.name_en}",
        }
    additional_effects: list[dict] = []
    for e in additional:
        e_t1_word = ELEMENT_TYPE_TO_T1.get(e.element, e.name_en)
        ae = effects.get(verb, e.name_en)
        if ae is None:
            ae = effects.get(verb, e.element)
        if ae is None:
            ae = effects.get(verb, e_t1_word)
        if ae is None:
            continue
        additional_effects.append(ae)

    # Spell key (full)
    elements_str = ".".join(e.name_en for e in resolved_elements)
    spell_key = f"{verb}.{elements_str}.{adv.key}"

    # Fizzle logic
    n = len(resolved_elements)
    if n == 1:
        fizzle_chance = 0.0
        unstudied = False
    else:
        if known_fusions is not None and spell_key in known_fusions:
            unstudied = False
            fizzle_chance = 0.0 if n == 2 else fizzle_chance_3plus * (n - 2)
        else:
            unstudied = True
            fizzle_chance = 1.0  # 100% fizzle

    return {
        "ok": True,
        "spell_key": spell_key,
        "primary": primary,
        "additional": additional,
        "primary_effect": primary_effect,
        "additional_effects": additional_effects,
        "adverb": adv,
        "fizzle_chance": fizzle_chance,
        "unstudied": unstudied,
    }

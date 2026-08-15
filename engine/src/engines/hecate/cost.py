"""Cost calculator — fórmula de MP baseada em (verb, elements, adverb).

Fórmula (Fase 1 fechada):
    verb_base = verb_base_cost[verb]
    element_costs = sum(element.base_cost for each element)
    stacking = 1.0 + 0.5 × (n_elements - 1)   # 1 elem=1.0, 2=1.5, 3=2.0
    adverb_extra = adverb_cost[adverb]
    total = floor((verb_base + element_costs) × stacking) + adverb_extra

Slice 1 lê tudo de config.toml (não tem hardcode de números).
"""
from __future__ import annotations

import logging
import math
from typing import Any

from .adverbs import Adverb, AdverbRegistry
from .elements import Element, ElementRegistry

log = logging.getLogger("yggdrasil.engines.hecate.cost")


def compute_cost(
    verb: str,
    elements: list[Element],
    adverb: Adverb,
    config: dict[str, Any],
) -> int:
    """Calcula o custo total de MP pra um cast.

    Args:
        verb: "cast" | "evoke" | "abjure" | ...
        elements: lista de Element (1 a 6). Ordem: primary primeiro, depois additional.
        adverb: Adverb resolvido (self/target/room).
        config: dict do config.toml (precisa de verb_base_cost, adverb_cost).

    Returns:
        Custo total em MP (int, sempre >= 1).
    """
    if not elements:
        return 0
    verb_costs: dict[str, int] = config.get("verb_base_cost", {})
    adverb_costs: dict[str, int] = config.get("adverb_cost", {})

    verb_base = int(verb_costs.get(verb, 5))
    element_total = sum(e.base_cost for e in elements)
    n = len(elements)
    stacking = 1.0 + 0.5 * (n - 1)
    adverb_extra = int(adverb_costs.get(adverb.key, 0))

    total = math.floor((verb_base + element_total) * stacking) + adverb_extra
    return max(1, total)


def compute_cooldown(cost: int, config: dict[str, Any]) -> int:
    """Cooldown em ticks.

    `cooldown = max(global_min, cost // cooldown_divisor)`
    Onde `cooldown_divisor` default 15 e `global_min` default 1.
    """
    divisor = int(config.get("cooldown_divisor", 15))
    global_min = int(config.get("cooldown_global_min", 1))
    return max(global_min, cost // divisor)

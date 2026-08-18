"""Cálculo e mitigação de dano do Ares.

O módulo mantém uma única trilha para dano físico, mágico e contínuo. Isso
impede que magia, DoT e ataque de arma discordem sobre armadura, resistência e
escudos declarados por Hécate.
"""
from __future__ import annotations

import json
import random
import re
from typing import Any

from yggdrasil import component
from yggdrasil.tag_store import TagStore
from engines.izanami.spheres import get_sphere_bonuses


DAMAGE_TYPES = ("blunt", "slash", "pierce", "fire", "ice", "lightning", "holy", "shadow", "true")
PHYSICAL_DAMAGE_TYPES = ("blunt", "slash", "pierce")

STATE_STUNNED = "stunned"
STATE_PRONE = "prone"
STATE_SILENCED = "silenced"
STATE_BLEEDING = "bleeding"
ALL_STATES = (STATE_STUNNED, STATE_PRONE, STATE_SILENCED, STATE_BLEEDING)

_DICE_RE = re.compile(r"^\s*(\d+)d(\d+)\s*([+-]\s*\d+)?\s*$", re.IGNORECASE)
_MAX_TOTAL_RESISTANCE = 0.80


def roll_dice(notation: str) -> int:
    """Rola ``NdM±K`` de forma defensiva, sempre retornando ao menos um."""
    match = _DICE_RE.match(notation)
    if not match:
        return 1
    n = int(match.group(1))
    sides = int(match.group(2))
    mod_str = match.group(3)
    mod = int(mod_str.replace(" ", "")) if mod_str else 0
    if n < 1 or sides < 1:
        return 1
    return max(1, sum(random.randint(1, sides) for _ in range(n)) + mod)


def get_weapon(tag_store: TagStore, attacker_id: str) -> dict[str, Any]:
    """Retorna os dados da arma, com ataque desarmado como fallback."""
    weapon = component.get(tag_store, attacker_id, "Weapon")
    if weapon is None:
        return {"damage_dice": "1d4", "damage_type": "blunt", "speed": 5}
    return {
        "damage_dice": str(weapon.get("damage_dice", "1d4")),
        "damage_type": str(weapon.get("damage_type", "blunt")),
        "speed": int(weapon.get("speed", 5)),
    }


def get_defense(tag_store: TagStore, defender_id: str) -> int:
    """Retorna a armadura base, ou zero para entidades sem ``Defense``."""
    defense = component.get(tag_store, defender_id, "Defense")
    return int(defense.get("armor_class", 0)) if defense is not None else 0


def _spell_effects(tag_store: TagStore, entity_id: str) -> list[dict[str, Any]]:
    raw = tag_store.get(entity_id, "component.SpellEffect", None)
    if not raw:
        return []
    try:
        values = json.loads(raw) if isinstance(raw, str) else list(raw)
    except (json.JSONDecodeError, TypeError):
        return []
    return [value for value in values if isinstance(value, dict)]


def get_effect_modifier(tag_store: TagStore, entity_id: str, stat: str) -> int:
    """Soma modificadores de efeitos persistentes que afetam um atributo."""
    return sum(
        int(effect.get("modifier", 0))
        for effect in _spell_effects(tag_store, entity_id)
        if effect.get("stat") == stat
    )


def _as_fraction(value: Any) -> float:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return 0.0
    if number > 1:
        number /= 100.0
    return max(0.0, min(1.0, number))


def _matches_damage_type(effect: dict[str, Any], damage_type: str) -> bool:
    types = effect.get("resist_types") or effect.get("absorb_types") or []
    if isinstance(types, str):
        types = [types]
    return "all" in types or damage_type in types


def _component_resistance(tag_store: TagStore, entity_id: str, damage_type: str) -> float:
    resistance = component.get(tag_store, entity_id, "Resistance")
    if not resistance:
        return 0.0
    values = resistance.get("resistances", resistance.tags)
    if not isinstance(values, dict):
        return 0.0
    return _as_fraction(values.get("all", 0)) + _as_fraction(values.get(damage_type, 0))


def _corruption_penalty(tag_store: TagStore, entity_id: str) -> float:
    """Retorna a redução de resistência causada pela corrupção de Angra.

    Cada 10 pontos reduz a resistência em 5 pontos percentuais, até 50%.
    A penalidade nunca cria vulnerabilidade negativa: ela só remove proteção
    existente, o que mantém a mesma semântica da mitigação declarativa.
    """
    amount = max(0, int(tag_store.get(entity_id, "component.AngraCorruption.amount", 0) or 0))
    return min(0.50, amount / 200.0)


def mitigate_damage(
    tag_store: TagStore,
    defender_id: str,
    raw: int,
    damage_type: str,
    *,
    apply_armor: bool,
) -> dict[str, int]:
    """Resolve defesa, resistência e escudos em uma trilha auditável.

    Armadura é aplicada apenas a tipos físicos. Resistências podem vir de um
    componente permanente ou de ``SpellEffect`` temporário. A soma é limitada
    a 80%, preservando dano mínimo e evitando imunidades invisíveis.
    """
    incoming = max(0, int(raw))
    effects = _spell_effects(tag_store, defender_id)
    armor_bonus = sum(int(effect.get("ac_bonus", 0)) for effect in effects)
    armor = get_defense(tag_store, defender_id) + armor_bonus if apply_armor else 0
    armor_absorbed = min(max(0, armor), incoming)
    after_armor = incoming - armor_absorbed

    resistance = _component_resistance(tag_store, defender_id, damage_type)
    resistance += sum(
        _as_fraction(effect.get("resistance_pct", 0))
        for effect in effects
        if _matches_damage_type(effect, damage_type)
    )
    corruption_penalty = _corruption_penalty(tag_store, defender_id)
    resistance = max(0.0, min(_MAX_TOTAL_RESISTANCE, resistance) - corruption_penalty)
    resistance_absorbed = min(after_armor, int(after_armor * resistance))
    after_resistance = after_armor - resistance_absorbed

    shield_absorbed = 0
    for effect in effects:
        dice = effect.get("absorb_dice")
        if dice and _matches_damage_type(effect, damage_type):
            absorbed = min(after_resistance, roll_dice(str(dice)))
            shield_absorbed += absorbed
            after_resistance -= absorbed
            if after_resistance <= 0:
                break

    return {
        "amount": max(0, after_resistance),
        "armor_absorbed": armor_absorbed,
        "resistance_absorbed": resistance_absorbed,
        "shield_absorbed": shield_absorbed,
        "corruption_penalty_pct": int(round(corruption_penalty * 100)),
    }


def calculate_damage(tag_store: TagStore, attacker_id: str, defender_id: str) -> dict[str, Any]:
    """Calcula um round físico usando a mesma mitigação de magia e DoT."""
    weapon = get_weapon(tag_store, attacker_id)
    raw = roll_dice(weapon["damage_dice"])
    bonus = get_effect_modifier(tag_store, attacker_id, "hitroll")
    for state in (STATE_STUNNED, STATE_PRONE):
        if tag_store.has(defender_id, f"component.States.{state}"):
            bonus += 2 if state == STATE_STUNNED else 3
    if tag_store.has(attacker_id, f"component.States.{STATE_STUNNED}"):
        bonus -= 1
    if tag_store.has(attacker_id, f"component.States.{STATE_PRONE}"):
        bonus -= 2

    damage_type = weapon["damage_type"]
    physical_multiplier = 1.0
    if damage_type in PHYSICAL_DAMAGE_TYPES:
        physical_multiplier += float(get_sphere_bonuses(attacker_id).get("physical_damage", 0.0))
    pre_mitigation = max(0, int(round((raw + bonus) * physical_multiplier)))
    mitigated = mitigate_damage(
        tag_store,
        defender_id,
        pre_mitigation,
        damage_type,
        apply_armor=damage_type in PHYSICAL_DAMAGE_TYPES,
    )
    return {
        **mitigated,
        "damage_type": damage_type,
        "raw": raw,
        "combat_bonus": bonus,
        "sphere_physical_multiplier": round(physical_multiplier, 3),
    }

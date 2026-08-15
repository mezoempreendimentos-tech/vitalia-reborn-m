"""Cálculo de dano do Ares.

Pipeline (1 round por tick):
    1. Pega arma do atacante (Weapon component). Fallback: 1d4 blunt.
    2. Rola os dados da arma.
    3. Pega defesa do defensor (Defense component).
    4. Aplica modificadores de estado (stunned, prone dão bônus; attacker stunned dá penalidade).
    5. Subtrai armadura.
    6. Mínimo 0 (armadura pode absorver tudo).

Retorna um dict puro — sem side effects. Quem aplica é o pulse.py.
"""
from __future__ import annotations

import random
import re
from typing import Any

from yggdrasil import component
from yggdrasil.tag_store import TagStore

# Tipos de dano canônicos. Casa com o que Hécate e Midas vão consumir.
DAMAGE_TYPES = ("blunt", "slash", "pierce", "fire", "ice", "lightning", "holy", "shadow", "true")

# Estados de combate. Mantidos simples — v0.1 cobre os 4 clássicos.
STATE_STUNNED = "stunned"
STATE_PRONE = "prone"
STATE_SILENCED = "silenced"
STATE_BLEEDING = "bleeding"

ALL_STATES = (STATE_STUNNED, STATE_PRONE, STATE_SILENCED, STATE_BLEEDING)


# Pattern de dice: "2d6+3" ou "1d8" ou "1d4-1"
_DICE_RE = re.compile(r"^\s*(\d+)d(\d+)\s*([+-]\s*\d+)?\s*$", re.IGNORECASE)


def roll_dice(notation: str) -> int:
    """Rola N dados de M faces, com modificador opcional. Ex: "2d6+3" → 2*randint(1,6)+3.

    Aceita notação malformada graciosamente — retorna 1 (mínimo dano "unarmed").
    """
    match = _DICE_RE.match(notation)
    if not match:
        return 1
    n = int(match.group(1))
    sides = int(match.group(2))
    mod_str = match.group(3)
    mod = int(mod_str.replace(" ", "")) if mod_str else 0
    if n < 1 or sides < 1:
        return 1
    total = sum(random.randint(1, sides) for _ in range(n)) + mod
    return max(1, total)  # nunca 0 ou negativo num roll legítimo


def get_weapon(tag_store: TagStore, attacker_id: str) -> dict[str, Any]:
    """Retorna os dados da arma (ou fallback unarmed)."""
    weapon = component.get(tag_store, attacker_id, "Weapon")
    if weapon is None:
        return {"damage_dice": "1d4", "damage_type": "blunt", "speed": 5}
    return {
        "damage_dice": str(weapon.get("damage_dice", "1d4")),
        "damage_type": str(weapon.get("damage_type", "blunt")),
        "speed": int(weapon.get("speed", 5)),
    }


def get_defense(tag_store: TagStore, defender_id: str) -> int:
    """Retorna o armor_class (0 se sem defesa)."""
    defense = component.get(tag_store, defender_id, "Defense")
    if defense is None:
        return 0
    return int(defense.get("armor_class", 0))


def calculate_damage(
    tag_store: TagStore,
    attacker_id: str,
    defender_id: str,
) -> dict[str, Any]:
    """Calcula o dano de um round de combate.

    Returns:
        {
            "amount": int,         # dano final (>= 0)
            "damage_type": str,    # um de DAMAGE_TYPES
            "raw": int,            # valor do roll puro (antes de armadura)
            "armor_absorbed": int, # quanto da armadura cortou
        }
    """
    weapon = get_weapon(tag_store, attacker_id)
    armor = get_defense(tag_store, defender_id)

    raw = roll_dice(weapon["damage_dice"])

    # Bônus de estado do defensor (vítima mais vulnerável)
    bonus = 0
    for state in (STATE_STUNNED, STATE_PRONE):
        if tag_store.has(defender_id, f"component.States.{state}"):
            bonus += 2 if state == STATE_STUNNED else 3

    # Penalidade: atacante stunned/pre silencia
    if tag_store.has(attacker_id, f"component.States.{STATE_STUNNED}"):
        bonus -= 1
    if tag_store.has(attacker_id, f"component.States.{STATE_PRONE}"):
        bonus -= 2

    pre_armor = max(0, raw + bonus)
    absorbed = min(armor, pre_armor)
    final = pre_armor - absorbed

    return {
        "amount": final,
        "damage_type": weapon["damage_type"],
        "raw": raw,
        "armor_absorbed": absorbed,
    }

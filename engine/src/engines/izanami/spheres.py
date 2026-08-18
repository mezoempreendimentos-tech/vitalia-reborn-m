"""Esferas de Izanami: legados persistentes conquistados na Zona das Almas.

Cada alma pode portar três esferas. Repetir uma descoberta evolui aquela esfera
até o terceiro grau; assim o ciclo pós-vida cria progressão moderada e legível,
sem transformar morte em uma segunda árvore de atributos ilimitada.
"""
from __future__ import annotations

from typing import Any

from shared.live_state import load_json, save_json


MAX_SLOTS = 3
MAX_LEVEL = 3

SPHERE_TYPES: dict[str, dict[str, Any]] = {
    "strength": {"name": "Esfera de Força", "effect": "physical_damage", "values": (0.05, 0.08, 0.12)},
    "resistance": {"name": "Esfera de Resistência", "effect": "max_hp", "values": (0.05, 0.08, 0.12)},
    "aether": {"name": "Esfera de Éter", "effect": "max_mana", "values": (0.05, 0.08, 0.12)},
    "speed": {"name": "Esfera de Velocidade", "effect": "cooldown_reduction", "values": (0.05, 0.08, 0.12)},
    "gathering": {"name": "Esfera de Coleta", "effect": "gather_yield", "values": (0.05, 0.08, 0.12)},
    "forging": {"name": "Esfera de Forja", "effect": "quality_chance", "values": (0.05, 0.08, 0.12)},
    "luck": {"name": "Esfera de Sorte", "effect": "drop_rarity", "values": (0.01, 0.02, 0.03)},
    "healing": {"name": "Esfera de Cura", "effect": "healing_effectiveness", "values": (0.05, 0.08, 0.12)},
    "courage": {"name": "Esfera de Coragem", "effect": "corruption_resistance", "values": (0.05, 0.08, 0.12)},
    "wisdom": {"name": "Esfera de Sabedoria", "effect": "xp_gain", "values": (0.05, 0.08, 0.12)},
}


def _path(entity_id: str) -> str:
    safe_id = "".join(ch for ch in str(entity_id) if ch.isalnum() or ch in "_-")[:64]
    return f"izanami/souls/{safe_id or 'unknown'}.json"


def init_soul_spheres(entity_id: str) -> dict[str, Any]:
    """Retorna e normaliza o estado persistente de esferas de uma alma."""
    raw = load_json(_path(entity_id), {})
    slots = raw.get("slots", []) if isinstance(raw, dict) else []
    normalized: list[dict[str, Any] | None] = []
    for entry in slots[:MAX_SLOTS]:
        if not isinstance(entry, dict) or entry.get("key") not in SPHERE_TYPES:
            normalized.append(None)
            continue
        normalized.append({"key": entry["key"], "level": max(1, min(MAX_LEVEL, int(entry.get("level", 1))))})
    normalized.extend([None] * (MAX_SLOTS - len(normalized)))
    state = {"version": 1, "slots": normalized}
    save_json(_path(entity_id), state)
    return state


def _save(entity_id: str, state: dict[str, Any]) -> None:
    save_json(_path(entity_id), state)


def add_sphere(entity_id: str, key: str) -> dict[str, Any]:
    """Concede uma esfera; duplicatas evoluem, e slots cheios são recusados."""
    if key not in SPHERE_TYPES:
        return {"ok": False, "reason": "unknown_sphere"}
    state = init_soul_spheres(entity_id)
    for slot in state["slots"]:
        if slot and slot["key"] == key:
            if slot["level"] >= MAX_LEVEL:
                return {"ok": False, "reason": "max_level", "key": key, "level": MAX_LEVEL}
            slot["level"] += 1
            _save(entity_id, state)
            return {"ok": True, "action": "evolved", "key": key, "level": slot["level"]}
    for index, slot in enumerate(state["slots"]):
        if slot is None:
            state["slots"][index] = {"key": key, "level": 1}
            _save(entity_id, state)
            return {"ok": True, "action": "acquired", "key": key, "level": 1, "slot": index + 1}
    return {"ok": False, "reason": "no_slot", "key": key}


def evolve_sphere(entity_id: str, key: str) -> dict[str, Any]:
    """Evolui explicitamente uma esfera que a alma já possui."""
    state = init_soul_spheres(entity_id)
    for slot in state["slots"]:
        if slot and slot["key"] == key:
            if slot["level"] >= MAX_LEVEL:
                return {"ok": False, "reason": "max_level", "key": key, "level": MAX_LEVEL}
            slot["level"] += 1
            _save(entity_id, state)
            return {"ok": True, "action": "evolved", "key": key, "level": slot["level"]}
    return {"ok": False, "reason": "not_owned", "key": key}


def list_spheres(entity_id: str) -> list[dict[str, Any] | None]:
    state = init_soul_spheres(entity_id)
    result: list[dict[str, Any] | None] = []
    for slot in state["slots"]:
        if slot is None:
            result.append(None)
            continue
        definition = SPHERE_TYPES[slot["key"]]
        value = float(definition["values"][slot["level"] - 1])
        result.append({"key": slot["key"], "name": definition["name"], "level": slot["level"], "effect": definition["effect"], "value": value})
    return result


def get_sphere_bonuses(entity_id: str) -> dict[str, float]:
    """Agrega bônus sem escrever estado durante loops de combate ou coleta."""
    bonuses: dict[str, float] = {}
    raw = load_json(_path(entity_id), {})
    slots = raw.get("slots", []) if isinstance(raw, dict) else []
    for slot in slots[:MAX_SLOTS]:
        if not isinstance(slot, dict) or slot.get("key") not in SPHERE_TYPES:
            continue
        level = max(1, min(MAX_LEVEL, int(slot.get("level", 1))))
        definition = SPHERE_TYPES[str(slot["key"])]
        effect = str(definition["effect"])
        value = float(definition["values"][level - 1])
        bonuses[effect] = round(bonuses.get(effect, 0.0) + value, 3)
    return bonuses

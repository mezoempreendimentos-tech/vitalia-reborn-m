"""Heranças e vocações persistentes do Aethernus.

O módulo separa identidade narrativa de progressão mecânica: uma personagem
escolhe uma herança e uma vocação inicial, e os bônus são gravados em
componentes normais do TagStore para sobreviver à sessão web.
"""
from __future__ import annotations

from typing import Any

from yggdrasil import component
from yggdrasil.component import Component
from yggdrasil.tag_store import TagStore

HERITAGES: dict[str, dict[str, Any]] = {
    "auren": {"label": "Auren", "hp": 12, "mana": 0, "stamina": 8, "skill": "survival"},
    "silvano": {"label": "Silvano", "hp": 0, "mana": 18, "stamina": 4, "skill": "arcana"},
    "ferrum": {"label": "Ferrum", "hp": 18, "mana": -4, "stamina": 12, "skill": "weapon_mastery"},
    "nix": {"label": "Nix", "hp": -2, "mana": 12, "stamina": 10, "skill": "tactics"},
}

VOCATIONS: dict[str, dict[str, Any]] = {
    "wanderer": {"label": "Errante", "wisdom": 10, "damage": 0, "skills": ["survival"]},
    "vanguard": {"label": "Vanguarda", "wisdom": 8, "damage": 2, "skills": ["weapon_mastery", "tactics"]},
    "arcanist": {"label": "Arcanista", "wisdom": 15, "damage": 0, "skills": ["arcana"]},
    "pathfinder": {"label": "Rastreador", "wisdom": 11, "damage": 1, "skills": ["survival", "bountycraft"]},
    "sentinel": {"label": "Sentinela", "wisdom": 10, "damage": 1, "skills": ["tactics", "weapon_mastery"]},
}


def _tags(tag_store: TagStore, entity_id: str, name: str) -> dict[str, Any]:
    value = component.get(tag_store, entity_id, name)
    return dict(value.tags) if value is not None else {}


def init_identity(tag_store: TagStore, entity_id: str) -> None:
    if component.get(tag_store, entity_id, "Heritage") is None:
        component.attach(tag_store, entity_id, Component(name="Heritage", tags={"name": "auren"}))
    if component.get(tag_store, entity_id, "Archetype") is None:
        component.attach(tag_store, entity_id, Component(name="Archetype", tags={"name": "wanderer", "wisdom": 10, "damage_bonus": 0}))
    if component.get(tag_store, entity_id, "Abilities") is None:
        component.attach(tag_store, entity_id, Component(name="Abilities", tags={"unlocked": "survival"}))
    apply_modifiers(tag_store, entity_id)


def describe(tag_store: TagStore, entity_id: str) -> dict[str, Any]:
    heritage = _tags(tag_store, entity_id, "Heritage")
    vocation = _tags(tag_store, entity_id, "Archetype")
    abilities = _tags(tag_store, entity_id, "Abilities")
    unlocked = [value for value in str(abilities.get("unlocked", "")).split(",") if value]
    return {"heritage": heritage.get("name", "auren"), "vocation": vocation.get("name", "wanderer"), "abilities": unlocked}


def choose_heritage(tag_store: TagStore, entity_id: str, key: str) -> tuple[bool, str]:
    if key not in HERITAGES:
        return False, "Herança desconhecida. Opções: " + ", ".join(HERITAGES)
    current = _tags(tag_store, entity_id, "Heritage").get("name", "auren")
    if current != "auren" and current != key:
        return False, "Sua herança já foi selada e não pode ser trocada."
    component.attach(tag_store, entity_id, Component(name="Heritage", tags={"name": key}))
    apply_modifiers(tag_store, entity_id)
    return True, HERITAGES[key]["label"]


def choose_vocation(tag_store: TagStore, entity_id: str, key: str) -> tuple[bool, str]:
    if key not in VOCATIONS:
        return False, "Vocação desconhecida. Opções: " + ", ".join(VOCATIONS)
    current = _tags(tag_store, entity_id, "Archetype").get("name", "wanderer")
    if current != "wanderer" and current != key:
        return False, "Sua vocação já foi assumida e não pode ser trocada."
    vocation = VOCATIONS[key]
    component.attach(tag_store, entity_id, Component(name="Archetype", tags={"name": key, "wisdom": vocation["wisdom"], "damage_bonus": vocation["damage"]}))
    abilities = set(describe(tag_store, entity_id)["abilities"])
    abilities.update(vocation["skills"])
    component.attach(tag_store, entity_id, Component(name="Abilities", tags={"unlocked": ",".join(sorted(abilities))}))
    apply_modifiers(tag_store, entity_id)
    return True, vocation["label"]


def apply_modifiers(tag_store: TagStore, entity_id: str) -> None:
    heritage = HERITAGES.get(str(_tags(tag_store, entity_id, "Heritage").get("name", "auren")), HERITAGES["auren"])
    vocation = VOCATIONS.get(str(_tags(tag_store, entity_id, "Archetype").get("name", "wanderer")), VOCATIONS["wanderer"])
    health = component.get(tag_store, entity_id, "Health")
    if health is not None:
        base = int(health.tags.get("base_max_hp", health.tags.get("max_hp", 100)))
        health.tags["base_max_hp"] = base
        health.tags["max_hp"] = max(1, base + int(heritage["hp"]))
        health.tags["hp"] = min(int(health.tags.get("hp", base)), int(health.tags["max_hp"]))
        component.attach(tag_store, entity_id, health)
    mana = component.get(tag_store, entity_id, "Mana")
    if mana is not None:
        base = int(mana.tags.get("base_max_mp", mana.tags.get("max_mp", 100)))
        mana.tags["base_max_mp"] = base
        mana.tags["max_mp"] = max(1, base + int(heritage["mana"]) + max(0, int(vocation["wisdom"]) - 10) * 2)
        mana.tags["mp"] = min(int(mana.tags.get("mp", base)), int(mana.tags["max_mp"]))
        component.attach(tag_store, entity_id, mana)
    stamina = component.get(tag_store, entity_id, "Stamina")
    if stamina is not None:
        base = int(stamina.tags.get("base_max_stamina", stamina.tags.get("max_stamina", 100)))
        stamina.tags["base_max_stamina"] = base
        stamina.tags["max_stamina"] = max(1, base + int(heritage["stamina"]))
        stamina.tags["stamina"] = min(int(stamina.tags.get("stamina", base)), int(stamina.tags["max_stamina"]))
        component.attach(tag_store, entity_id, stamina)

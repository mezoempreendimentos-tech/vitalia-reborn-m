"""Heranças e vocações persistentes do Aethernus.

O módulo separa identidade narrativa de progressão mecânica: uma personagem
escolhe uma herança e uma vocação inicial, e os bônus são gravados em
componentes normais do TagStore para sobreviver à sessão web.
"""
from __future__ import annotations

from typing import Any

from yggdrasil import component, skills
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
    "vanguard": {"label": "Vanguarda", "wisdom": 8, "damage": 2, "skills": ["weapon_mastery"]},
    "arcanist": {"label": "Arcanista", "wisdom": 15, "damage": 0, "skills": ["arcana"]},
    "pathfinder": {"label": "Rastreador", "wisdom": 11, "damage": 1, "skills": ["survival"]},
    "sentinel": {"label": "Sentinela", "wisdom": 10, "damage": 1, "skills": ["tactics"]},
}

VOCATION_TREES: dict[str, tuple[dict[str, Any], ...]] = {
    "wanderer": (
        {"key": "passo_atento", "title": "Passo atento", "detail": "Lê mudanças do terreno e inicia a sobrevivência.", "tier": 1, "training_skill": "survival", "required_level": 0, "unlock_skill": "survival", "requires": None},
        {"key": "maos_livres", "title": "Mãos livres", "detail": "Desbloqueia coleta após dominar o terreno.", "tier": 2, "training_skill": "survival", "required_level": 3, "unlock_skill": "gather", "requires": "passo_atento"},
        {"key": "eco_versatil", "title": "Eco versátil", "detail": "Desbloqueia cozinha de campo pela prática de coleta.", "tier": 3, "training_skill": "gather", "required_level": 5, "unlock_skill": "cook", "requires": "maos_livres"},
    ),
    "vanguard": (
        {"key": "postura_firme", "title": "Postura firme", "detail": "Estabelece a maestria de armas como fundação.", "tier": 1, "training_skill": "weapon_mastery", "required_level": 0, "unlock_skill": "weapon_mastery", "requires": None},
        {"key": "impacto", "title": "Impacto", "detail": "Desbloqueia táticas após três níveis de maestria.", "tier": 2, "training_skill": "weapon_mastery", "required_level": 3, "unlock_skill": "tactics", "requires": "postura_firme"},
        {"key": "bastiao", "title": "Bastião", "detail": "Desbloqueia fundição defensiva após consolidar táticas.", "tier": 3, "training_skill": "tactics", "required_level": 5, "unlock_skill": "smelt", "requires": "impacto"},
    ),
    "arcanist": (
        {"key": "centelha", "title": "Centelha", "detail": "Canaliza arcana ofensiva com segurança.", "tier": 1, "training_skill": "arcana", "required_level": 0, "unlock_skill": "arcana", "requires": None},
        {"key": "trama", "title": "Trama", "detail": "Desbloqueia coleta etérea após três níveis de arcana.", "tier": 2, "training_skill": "arcana", "required_level": 3, "unlock_skill": "gather", "requires": "centelha"},
        {"key": "convergencia", "title": "Convergência", "detail": "Desbloqueia forja ritual após prática de coleta etérea.", "tier": 3, "training_skill": "gather", "required_level": 5, "unlock_skill": "forge", "requires": "trama"},
    ),
    "pathfinder": (
        {"key": "rastro", "title": "Rastro", "detail": "Reconhece movimentos recentes por sobrevivência.", "tier": 1, "training_skill": "survival", "required_level": 0, "unlock_skill": "survival", "requires": None},
        {"key": "emboscada", "title": "Emboscada", "detail": "Desbloqueia caça de recompensas após rastrear com precisão.", "tier": 2, "training_skill": "survival", "required_level": 3, "unlock_skill": "bountycraft", "requires": "rastro"},
        {"key": "perseguicao", "title": "Perseguição", "detail": "Desbloqueia esfolamento após domínio de caçadas.", "tier": 3, "training_skill": "bountycraft", "required_level": 5, "unlock_skill": "skin", "requires": "emboscada"},
    ),
    "sentinel": (
        {"key": "vigilia", "title": "Vigília", "detail": "Percebe ameaças antes do impacto por meio de táticas.", "tier": 1, "training_skill": "tactics", "required_level": 0, "unlock_skill": "tactics", "requires": None},
        {"key": "guarda", "title": "Guarda", "detail": "Desbloqueia maestria de armas após três níveis táticos.", "tier": 2, "training_skill": "tactics", "required_level": 3, "unlock_skill": "weapon_mastery", "requires": "vigilia"},
        {"key": "juramento", "title": "Juramento", "detail": "Desbloqueia fundição defensiva após consolidar a guarda.", "tier": 3, "training_skill": "weapon_mastery", "required_level": 5, "unlock_skill": "smelt", "requires": "guarda"},
    ),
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
    refresh_vocation_progress(tag_store, entity_id)


def describe(tag_store: TagStore, entity_id: str) -> dict[str, Any]:
    heritage = _tags(tag_store, entity_id, "Heritage")
    vocation = _tags(tag_store, entity_id, "Archetype")
    abilities = _tags(tag_store, entity_id, "Abilities")
    unlocked = [value for value in str(abilities.get("unlocked", "")).split(",") if value]
    return {
        "heritage": heritage.get("name", "auren"),
        "vocation": vocation.get("name", "wanderer"),
        "abilities": unlocked,
        "vocation_nodes": [node["key"] for node in vocation_tree(tag_store, entity_id) if node["unlocked"]],
    }


def _ability_set(tag_store: TagStore, entity_id: str) -> set[str]:
    return {value for value in str(_tags(tag_store, entity_id, "Abilities").get("unlocked", "")).split(",") if value}


def refresh_vocation_progress(tag_store: TagStore, entity_id: str) -> list[str]:
    """Atualiza os nós desbloqueados a partir de proficiências treinadas.

    O componente é persistido junto com a personagem web; a alteração de um
    nó também adiciona a perícia correspondente à lista treinável.
    """
    vocation_key = str(_tags(tag_store, entity_id, "Archetype").get("name", "wanderer"))
    tree = VOCATION_TREES.get(vocation_key, VOCATION_TREES["wanderer"])
    progress = _tags(tag_store, entity_id, "VocationProgress")
    unlocked = set(str(progress.get("unlocked", "")).split(",")) if progress.get("vocation") == vocation_key else set()
    unlocked.discard("")
    abilities = _ability_set(tag_store, entity_id)
    newly_unlocked: list[str] = []

    for node in tree:
        key = str(node["key"])
        if key in unlocked:
            continue
        prerequisite = node.get("requires")
        current_level = skills.get_level(tag_store, entity_id, str(node["training_skill"]))
        if (not prerequisite or prerequisite in unlocked) and current_level >= int(node["required_level"]):
            unlocked.add(key)
            abilities.add(str(node["unlock_skill"]))
            newly_unlocked.append(key)

    component.attach(tag_store, entity_id, Component(name="VocationProgress", tags={
        "vocation": vocation_key,
        "unlocked": ",".join(node["key"] for node in tree if node["key"] in unlocked),
    }))
    component.attach(tag_store, entity_id, Component(name="Abilities", tags={"unlocked": ",".join(sorted(abilities))}))
    return newly_unlocked


def vocation_tree(tag_store: TagStore, entity_id: str) -> list[dict[str, Any]]:
    """Expõe o grafo de vocação com pré-requisitos e proficiência para a UI."""
    refresh_vocation_progress(tag_store, entity_id)
    vocation_key = str(_tags(tag_store, entity_id, "Archetype").get("name", "wanderer"))
    tree = VOCATION_TREES.get(vocation_key, VOCATION_TREES["wanderer"])
    unlocked = set(str(_tags(tag_store, entity_id, "VocationProgress").get("unlocked", "")).split(","))
    return [{
        "key": node["key"],
        "title": node["title"],
        "detail": node["detail"],
        "tier": node["tier"],
        "trainingSkill": node["training_skill"],
        "requiredLevel": node["required_level"],
        "currentLevel": skills.get_level(tag_store, entity_id, str(node["training_skill"])),
        "prerequisite": node["requires"],
        "unlocked": node["key"] in unlocked,
    } for node in tree]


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
    if current == key and component.get(tag_store, entity_id, "VocationProgress") is not None:
        refresh_vocation_progress(tag_store, entity_id)
        return True, VOCATIONS[key]["label"]
    vocation = VOCATIONS[key]
    component.attach(tag_store, entity_id, Component(name="Archetype", tags={"name": key, "wisdom": vocation["wisdom"], "damage_bonus": vocation["damage"]}))
    abilities = set(describe(tag_store, entity_id)["abilities"])
    abilities.update(vocation["skills"])
    component.attach(tag_store, entity_id, Component(name="Abilities", tags={"unlocked": ",".join(sorted(abilities))}))
    component.attach(tag_store, entity_id, Component(name="VocationProgress", tags={"vocation": key, "unlocked": ""}))
    apply_modifiers(tag_store, entity_id)
    refresh_vocation_progress(tag_store, entity_id)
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

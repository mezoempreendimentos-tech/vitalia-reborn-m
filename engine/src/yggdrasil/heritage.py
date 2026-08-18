"""Identidade de personagem: espécie, classe e árvore de vocação.

As opções são canônicas para Aethernus e cada uma aponta somente para
proficiências que o núcleo já compreende. Os nomes de protótipos anteriores
são migrados no carregamento, sem reintroduzi-los no catálogo público.
"""
from __future__ import annotations

from typing import Any

from yggdrasil import component, skills
from yggdrasil.component import Component
from yggdrasil.tag_store import TagStore

HERITAGES: dict[str, dict[str, Any]] = {
    "humano": {"label": "Humano", "hp": 8, "mana": 4, "stamina": 8, "skill": "tactics"},
    "elfo": {"label": "Elfo", "hp": 0, "mana": 14, "stamina": 5, "skill": "arcana"},
    "anao": {"label": "Anão", "hp": 16, "mana": -2, "stamina": 12, "skill": "forge"},
    "orc": {"label": "Orc", "hp": 18, "mana": 0, "stamina": 8, "skill": "weapon_mastery"},
    "halfling": {"label": "Halfling", "hp": -2, "mana": 4, "stamina": 14, "skill": "survival"},
    "troll": {"label": "Troll", "hp": 24, "mana": -6, "stamina": 10, "skill": "weapon_mastery"},
    "draconiano": {"label": "Draconiano", "hp": 10, "mana": 12, "stamina": 6, "skill": "arcana"},
}

VOCATIONS: dict[str, dict[str, Any]] = {
    "mago": {"label": "Mago", "wisdom": 15, "damage": 0, "skills": ["arcana"]},
    "clerigo": {"label": "Clérigo", "wisdom": 14, "damage": 0, "skills": ["arcana", "survival"]},
    "ladrao": {"label": "Ladrão", "wisdom": 11, "damage": 1, "skills": ["tactics", "survival"]},
    "guerreiro": {"label": "Guerreiro", "wisdom": 8, "damage": 2, "skills": ["weapon_mastery"]},
    "druida": {"label": "Druida", "wisdom": 13, "damage": 0, "skills": ["survival", "arcana"]},
    "bardo": {"label": "Bardo", "wisdom": 13, "damage": 1, "skills": ["tactics", "arcana"]},
    "ranger": {"label": "Ranger", "wisdom": 11, "damage": 1, "skills": ["survival", "weapon_mastery"]},
}

VOCATION_TREES: dict[str, tuple[dict[str, Any], ...]] = {
    "mago": (
        {"key": "centelha", "title": "Centelha", "detail": "Firma a prática de arcana como sua primeira linguagem.", "tier": 1, "training_skill": "arcana", "required_level": 0, "unlock_skill": "arcana", "requires": None},
        {"key": "trama", "title": "Trama", "detail": "Recolhe reagentes com consciência das correntes de éter.", "tier": 2, "training_skill": "arcana", "required_level": 3, "unlock_skill": "gather", "requires": "centelha"},
        {"key": "convergencia", "title": "Convergência", "detail": "Une matéria e símbolo em uma forja ritual.", "tier": 3, "training_skill": "gather", "required_level": 5, "unlock_skill": "forge", "requires": "trama"},
    ),
    "clerigo": (
        {"key": "oracao", "title": "Oração de vigília", "detail": "Canaliza éter para preservar os que dividem seu caminho.", "tier": 1, "training_skill": "arcana", "required_level": 0, "unlock_skill": "arcana", "requires": None},
        {"key": "unguento", "title": "Unguento", "detail": "Transforma coleta paciente em cuidado de campo.", "tier": 2, "training_skill": "arcana", "required_level": 3, "unlock_skill": "gather", "requires": "oracao"},
        {"key": "abrigo", "title": "Juramento de abrigo", "detail": "Aprende a sustentar a defesa quando a rota se fecha.", "tier": 3, "training_skill": "gather", "required_level": 5, "unlock_skill": "tactics", "requires": "unguento"},
    ),
    "ladrao": (
        {"key": "maos_rapidas", "title": "Mãos rápidas", "detail": "Aprende a ler a abertura antes que ela desapareça.", "tier": 1, "training_skill": "tactics", "required_level": 0, "unlock_skill": "tactics", "requires": None},
        {"key": "sombra", "title": "Sombra de viela", "detail": "Converte percepção em rastro e oportunidade.", "tier": 2, "training_skill": "tactics", "required_level": 3, "unlock_skill": "survival", "requires": "maos_rapidas"},
        {"key": "fuga", "title": "Fuga estudada", "detail": "Transforma caçadas em contratos escolhidos com cuidado.", "tier": 3, "training_skill": "survival", "required_level": 5, "unlock_skill": "bountycraft", "requires": "sombra"},
    ),
    "guerreiro": (
        {"key": "postura_firme", "title": "Postura firme", "detail": "Estabelece a maestria de armas como fundação.", "tier": 1, "training_skill": "weapon_mastery", "required_level": 0, "unlock_skill": "weapon_mastery", "requires": None},
        {"key": "impacto", "title": "Impacto", "detail": "Transforma técnica repetida em controle do confronto.", "tier": 2, "training_skill": "weapon_mastery", "required_level": 3, "unlock_skill": "tactics", "requires": "postura_firme"},
        {"key": "bastiao", "title": "Bastião", "detail": "Molda metal e disciplina para defender aliados.", "tier": 3, "training_skill": "tactics", "required_level": 5, "unlock_skill": "smelt", "requires": "impacto"},
    ),
    "druida": (
        {"key": "raiz", "title": "Raiz viva", "detail": "Reconhece padrões do terreno e suas respostas sazonais.", "tier": 1, "training_skill": "survival", "required_level": 0, "unlock_skill": "survival", "requires": None},
        {"key": "herbario", "title": "Herbário", "detail": "Torna a coleta parte de um pacto com o lugar.", "tier": 2, "training_skill": "survival", "required_level": 3, "unlock_skill": "gather", "requires": "raiz"},
        {"key": "circulo", "title": "Círculo", "detail": "Dá forma arcana aos ciclos que observou.", "tier": 3, "training_skill": "gather", "required_level": 5, "unlock_skill": "arcana", "requires": "herbario"},
    ),
    "bardo": (
        {"key": "cancao", "title": "Canção da estrada", "detail": "Usa ritmo e atenção para interpretar um conflito.", "tier": 1, "training_skill": "tactics", "required_level": 0, "unlock_skill": "tactics", "requires": None},
        {"key": "memoria", "title": "Memória em verso", "detail": "Converte observação em percepção arcana compartilhável.", "tier": 2, "training_skill": "tactics", "required_level": 3, "unlock_skill": "arcana", "requires": "cancao"},
        {"key": "refrao", "title": "Refrão do salão", "detail": "Aprende a transformar encontros em vínculos e contratos.", "tier": 3, "training_skill": "arcana", "required_level": 5, "unlock_skill": "bountycraft", "requires": "memoria"},
    ),
    "ranger": (
        {"key": "rastro", "title": "Rastro", "detail": "Reconhece movimentos recentes por sobrevivência.", "tier": 1, "training_skill": "survival", "required_level": 0, "unlock_skill": "survival", "requires": None},
        {"key": "emboscada", "title": "Emboscada", "detail": "Une rastro e arma antes do encontro inevitável.", "tier": 2, "training_skill": "survival", "required_level": 3, "unlock_skill": "weapon_mastery", "requires": "rastro"},
        {"key": "perseguicao", "title": "Perseguição", "detail": "Transforma uma caçada em caça de recompensa responsável.", "tier": 3, "training_skill": "weapon_mastery", "required_level": 5, "unlock_skill": "bountycraft", "requires": "emboscada"},
    ),
}

_LEGACY_HERITAGES = {"auren": "humano", "silvano": "elfo", "ferrum": "anao", "nix": "halfling"}
_LEGACY_VOCATIONS = {"wanderer": "guerreiro", "vanguard": "guerreiro", "arcanist": "mago", "pathfinder": "ranger", "sentinel": "clerigo"}


def _tags(tag_store: TagStore, entity_id: str, name: str) -> dict[str, Any]:
    value = component.get(tag_store, entity_id, name)
    return dict(value.tags) if value is not None else {}


def init_identity(tag_store: TagStore, entity_id: str) -> None:
    heritage = _tags(tag_store, entity_id, "Heritage")
    if not heritage or heritage.get("name") not in HERITAGES:
        component.attach(tag_store, entity_id, Component(name="Heritage", tags={"name": _LEGACY_HERITAGES.get(str(heritage.get("name", "")), "humano")}))
    archetype = _tags(tag_store, entity_id, "Archetype")
    if not archetype or archetype.get("name") not in VOCATIONS:
        key = _LEGACY_VOCATIONS.get(str(archetype.get("name", "")), "guerreiro")
        vocation = VOCATIONS[key]
        component.attach(tag_store, entity_id, Component(name="Archetype", tags={"name": key, "wisdom": vocation["wisdom"], "damage_bonus": vocation["damage"]}))
    if component.get(tag_store, entity_id, "Abilities") is None:
        current_heritage = str(_tags(tag_store, entity_id, "Heritage").get("name", "humano"))
        current_vocation = str(_tags(tag_store, entity_id, "Archetype").get("name", "guerreiro"))
        unlocked = {HERITAGES[current_heritage]["skill"], *VOCATIONS[current_vocation]["skills"]}
        component.attach(tag_store, entity_id, Component(name="Abilities", tags={"unlocked": ",".join(sorted(unlocked))}))
    apply_modifiers(tag_store, entity_id)
    refresh_vocation_progress(tag_store, entity_id)


def describe(tag_store: TagStore, entity_id: str) -> dict[str, Any]:
    heritage = _tags(tag_store, entity_id, "Heritage")
    vocation = _tags(tag_store, entity_id, "Archetype")
    abilities = _tags(tag_store, entity_id, "Abilities")
    unlocked = [value for value in str(abilities.get("unlocked", "")).split(",") if value]
    return {"heritage": heritage.get("name", "humano"), "vocation": vocation.get("name", "guerreiro"), "abilities": unlocked, "vocation_nodes": [node["key"] for node in vocation_tree(tag_store, entity_id) if node["unlocked"]]}


def _ability_set(tag_store: TagStore, entity_id: str) -> set[str]:
    return {value for value in str(_tags(tag_store, entity_id, "Abilities").get("unlocked", "")).split(",") if value}


def refresh_vocation_progress(tag_store: TagStore, entity_id: str) -> list[str]:
    vocation_key = str(_tags(tag_store, entity_id, "Archetype").get("name", "guerreiro"))
    tree = VOCATION_TREES.get(vocation_key, VOCATION_TREES["guerreiro"])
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
    component.attach(tag_store, entity_id, Component(name="VocationProgress", tags={"vocation": vocation_key, "unlocked": ",".join(node["key"] for node in tree if node["key"] in unlocked)}))
    component.attach(tag_store, entity_id, Component(name="Abilities", tags={"unlocked": ",".join(sorted(abilities))}))
    return newly_unlocked


def vocation_tree(tag_store: TagStore, entity_id: str) -> list[dict[str, Any]]:
    refresh_vocation_progress(tag_store, entity_id)
    vocation_key = str(_tags(tag_store, entity_id, "Archetype").get("name", "guerreiro"))
    tree = VOCATION_TREES.get(vocation_key, VOCATION_TREES["guerreiro"])
    unlocked = set(str(_tags(tag_store, entity_id, "VocationProgress").get("unlocked", "")).split(","))
    return [{"key": node["key"], "title": node["title"], "detail": node["detail"], "tier": node["tier"], "trainingSkill": node["training_skill"], "requiredLevel": node["required_level"], "currentLevel": skills.get_level(tag_store, entity_id, str(node["training_skill"])), "prerequisite": node["requires"], "unlocked": node["key"] in unlocked} for node in tree]


def choose_heritage(tag_store: TagStore, entity_id: str, key: str) -> tuple[bool, str]:
    if key not in HERITAGES:
        return False, "Espécie desconhecida. Opções: " + ", ".join(HERITAGES)
    current = str(_tags(tag_store, entity_id, "Heritage").get("name", "humano"))
    if current != "humano" and current != key:
        return False, "Sua espécie já foi selada e não pode ser trocada."
    component.attach(tag_store, entity_id, Component(name="Heritage", tags={"name": key}))
    abilities = _ability_set(tag_store, entity_id)
    abilities.add(str(HERITAGES[key]["skill"]))
    component.attach(tag_store, entity_id, Component(name="Abilities", tags={"unlocked": ",".join(sorted(abilities))}))
    apply_modifiers(tag_store, entity_id)
    return True, HERITAGES[key]["label"]


def choose_vocation(tag_store: TagStore, entity_id: str, key: str) -> tuple[bool, str]:
    if key not in VOCATIONS:
        return False, "Classe desconhecida. Opções: " + ", ".join(VOCATIONS)
    current = str(_tags(tag_store, entity_id, "Archetype").get("name", "guerreiro"))
    if current != "guerreiro" and current != key:
        return False, "Sua classe já foi assumida e não pode ser trocada."
    if current == key and component.get(tag_store, entity_id, "VocationProgress") is not None:
        refresh_vocation_progress(tag_store, entity_id)
        return True, VOCATIONS[key]["label"]
    vocation = VOCATIONS[key]
    component.attach(tag_store, entity_id, Component(name="Archetype", tags={"name": key, "wisdom": vocation["wisdom"], "damage_bonus": vocation["damage"]}))
    abilities = _ability_set(tag_store, entity_id)
    abilities.update(vocation["skills"])
    component.attach(tag_store, entity_id, Component(name="Abilities", tags={"unlocked": ",".join(sorted(abilities))}))
    component.attach(tag_store, entity_id, Component(name="VocationProgress", tags={"vocation": key, "unlocked": ""}))
    apply_modifiers(tag_store, entity_id)
    refresh_vocation_progress(tag_store, entity_id)
    return True, vocation["label"]


def apply_modifiers(tag_store: TagStore, entity_id: str) -> None:
    heritage = HERITAGES.get(str(_tags(tag_store, entity_id, "Heritage").get("name", "humano")), HERITAGES["humano"])
    vocation = VOCATIONS.get(str(_tags(tag_store, entity_id, "Archetype").get("name", "guerreiro")), VOCATIONS["guerreiro"])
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

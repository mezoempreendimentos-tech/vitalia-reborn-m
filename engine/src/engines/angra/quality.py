"""Qualidade de itens de Angra: rolagem, bônus e proveniência única.

As probabilidades normais somam 100%. Obra-prima é uma tentativa adicional de
forja (nunca de spawn), limitada a uma emissão por receita. Divino jamais é
rolado: só pode ser concedido por fluxo administrativo de evento.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable

from shared.live_state import load_json, save_json


MASTERPIECES_PATH = "angra/masterpieces.json"


@dataclass(frozen=True)
class Quality:
    key: str
    label: str
    chance: float
    multiplier: float
    can_spawn: bool
    can_craft: bool


QUALITIES: tuple[Quality, ...] = (
    Quality("common", "Comum", 50.0, 1.00, True, True),
    Quality("uncommon", "Incomum", 35.0, 1.10, True, True),
    Quality("rare", "Raro", 10.0, 1.25, True, True),
    Quality("epic", "Épico", 4.6, 1.50, True, True),
    Quality("legendary", "Lendário", 0.4, 2.00, True, True),
    Quality("masterpiece", "Obra-prima", 0.0, 2.50, False, True),
    Quality("divine", "Divino", 0.0, 3.50, False, False),
)

BY_KEY = {quality.key: quality for quality in QUALITIES}
NORMAL_CRAFT_KEYS = ("common", "uncommon", "rare", "epic", "legendary")
MASTERPIECE_CHANCE = 0.05


def quality_catalog() -> list[dict[str, Any]]:
    return [
        {"key": quality.key, "label": quality.label, "chance": quality.chance, "multiplier": quality.multiplier,
         "canSpawn": quality.can_spawn, "canCraft": quality.can_craft}
        for quality in QUALITIES
    ]


def roll_normal(rng: Callable[[], float]) -> Quality:
    """Rola a tabela pública de 50/35/10/4,6/0,4 de forma determinística por RNG."""
    point = max(0.0, min(0.999999999, float(rng()))) * 100.0
    cumulative = 0.0
    for key in NORMAL_CRAFT_KEYS:
        quality = BY_KEY[key]
        cumulative += quality.chance
        if point < cumulative:
            return quality
    return BY_KEY["legendary"]


def bias_quality_roll(rng: Callable[[], float], bonus: float = 0.0) -> float:
    """Retorna uma rolagem deslocada para raridades maiores, com limite seguro.

    A tabela de Angra não é alterada: a Esfera de Forja apenas reduz o ponto
    sorteado em até 12%, mantendo os mesmos limiares públicos de qualidade.
    """
    reduction = max(0.0, min(0.12, float(bonus)))
    return max(0.0, min(0.999999999, float(rng()) * (1.0 - reduction)))


def masterpiece_record(recipe_vnum: str) -> dict[str, Any] | None:
    records = load_json(MASTERPIECES_PATH, {})
    record = records.get(str(recipe_vnum)) if isinstance(records, dict) else None
    return record if isinstance(record, dict) else None


def select_crafted_quality(recipe_vnum: str, rng: Callable[[], float], *, allow_masterpiece: bool = False) -> Quality:
    """Tenta Obra-prima em forja crítica, sem reivindicar a receita ainda."""
    if allow_masterpiece and masterpiece_record(recipe_vnum) is None and float(rng()) * 100.0 < MASTERPIECE_CHANCE:
        return BY_KEY["masterpiece"]
    return roll_normal(rng)


def claim_masterpiece(recipe_vnum: str, creator_id: str, creator_name: str, crafted_id: str) -> bool:
    """Registra a única Obra-prima de uma receita após o item entrar no inventário."""
    records = load_json(MASTERPIECES_PATH, {})
    records = records if isinstance(records, dict) else {}
    key = str(recipe_vnum)
    if key in records:
        return False
    records[key] = {
        "recipe_vnum": key,
        "creator_id": str(creator_id),
        "creator_name": str(creator_name),
        "crafted_id": str(crafted_id),
    }
    save_json(MASTERPIECES_PATH, records)
    return True


def quality_metadata(quality: Quality, *, source: str, creator_id: str | None = None, creator_name: str | None = None) -> dict[str, Any]:
    data: dict[str, Any] = {
        "key": quality.key, "label": quality.label, "multiplier": quality.multiplier, "source": source,
    }
    if creator_id:
        data["creator_id"] = creator_id
        data["creator_name"] = creator_name or creator_id
    return data


def decorate_name(name: str, quality: Quality) -> str:
    """Mantém o item comum limpo e dá identidade explícita às raridades."""
    return name if quality.key == "common" else f"{quality.label} {name}".strip()


def apply_quality_to_recipe_effects(effects: dict[str, Any], recipe_effects: dict[str, Any], multiplier: float) -> dict[str, int | float]:
    """Acrescenta bônus apenas sobre os atributos-base declarados pela receita."""
    adjusted: dict[str, float] = {key: float(value) for key, value in effects.items() if isinstance(value, (int, float))}
    for key, base in recipe_effects.items():
        if not isinstance(base, (int, float)):
            continue
        adjusted[key] = adjusted.get(key, 0.0) + float(base) * (float(multiplier) - 1.0)
    normalized: dict[str, int | float] = {}
    for key, value in adjusted.items():
        rounded = round(value, 4)
        normalized[key] = int(rounded) if rounded.is_integer() else rounded
    return normalized


def validate_divine_grant(quality_key: str, *, admin_event: bool) -> Quality:
    quality = BY_KEY.get(quality_key)
    if quality is None:
        raise ValueError("qualidade desconhecida")
    if quality.key == "divine" and not admin_event:
        raise PermissionError("itens divinos só podem ser concedidos por evento administrativo")
    return quality

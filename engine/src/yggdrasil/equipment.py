"""Equipment — gerencia o que o player tem vestido/empunhado/segurado (skin).

Modelo:
- 12 slots canônicos. Um item pode ser:
  * Stackable (qty > 1, is_stackable=True) → entra/sai do inventário inteiro
  * Único (crafted_id presente) → equipamento sempre individual

- Quando o item é "equipado", o vnum + (crafted_id opcional) é guardado num
  dict `slots` no componente Equipment. O item NÃO sai do inventário —
  ele ganha um vínculo reversível com o slot. Isso simplifica: unequip
  é só remover o vínculo, sem mexer no inventário.

- Blueprint opcional pode ter `equippable` (dict) com:
    {
      "slot": "main_hand" | "body" | ...,     # obrigatório
      "kind": "weapon" | "armor" | "shield" | "ring" | "trinket",  # opcional
      "ac": 1,                                # armor class (opcional)
      "damage": "1d6",                        # string de dado (opcional)
      "speed": 1,                             # initiative bonus (opcional)
      "effects": { ... }                       # buffs/debuffs aplicados ao player
    }

Persistência (v0.1): in-memory no PlayerSession via TagStore.
"""
from __future__ import annotations

import json
import logging
from typing import Any

from yggdrasil import component as component_mod
from yggdrasil.component import Component

log = logging.getLogger("yggdrasil.equipment")

# 12 slots canônicos do Aethernus
SLOTS: tuple[str, ...] = (
    "head",         # elmo, capuz
    "face",         # máscara, óculos
    "neck",         # amuletos, colares
    "shoulder",     # ombreiras, mantos curtos
    "back",         # capa, mochila-armadura
    "body",         # peitoral, armadura de couro
    "arms",         # braçadeiras, luvas longas
    "hands",        # luvas, manoplas
    "waist",        # cinturão, faixas
    "legs",         # perneiras, calças reforçadas
    "feet",         # botas, sapatos
    "ring_l",       # anel esquerdo
    "ring_r",       # anel direito
    "main_hand",    # arma principal / 2-handed (se two_handed=True)
    "off_hand",     # arma secundária / escudo / tocha
)

SLOT_LABELS_PT: dict[str, str] = {
    "head": "Cabeça",
    "face": "Rosto",
    "neck": "Pescoço",
    "shoulder": "Ombros",
    "back": "Costas",
    "body": "Tronco",
    "arms": "Braços",
    "hands": "Mãos",
    "waist": "Cintura",
    "legs": "Pernas",
    "feet": "Pés",
    "ring_l": "Anel (esq.)",
    "ring_r": "Anel (dir.)",
    "main_hand": "Mão principal",
    "off_hand": "Mão secundária",
}

# Defaults por tipo de item (sem `equippable` no blueprint)
KIND_DEFAULT_SLOT: dict[str, str] = {
    "weapon": "main_hand",
    "shield": "off_hand",
    "armor": "body",
    "helm": "head",
    "helmet": "head",
    "gloves": "hands",
    "boots": "feet",
    "ring": "ring_l",
    "amulet": "neck",
    "cloak": "back",
    "light": "off_hand",
    "tool": "main_hand",
}

# Aliases PT-BR → slot canônico
SLOT_ALIASES: dict[str, str] = {
    # head
    "cabeça": "head", "cabeca": "head", "elmo": "head", "capuz": "head",
    # face
    "rosto": "face", "máscara": "face", "mascara": "face",
    # neck
    "pescoço": "neck", "pescoco": "neck", "amuleto": "neck", "colar": "neck",
    # shoulder
    "ombros": "shoulder", "ombreiras": "shoulder",
    # back
    "costas": "back", "capa": "back", "manto": "back",
    # body
    "tronco": "body", "peito": "body", "peitoral": "body", "armadura": "body", "corpo": "body",
    # arms
    "braços": "arms", "bracos": "arms", "braçadeiras": "arms", "bracadeiras": "arms",
    # hands
    "mãos": "hands", "maos": "hands", "luvas": "hands", "manoplas": "hands",
    # waist
    "cintura": "waist", "cinturão": "waist", "cinturao": "waist", "faixa": "waist",
    # legs
    "pernas": "legs", "perneiras": "legs", "calças": "legs", "calcas": "legs",
    # feet
    "pés": "feet", "pes": "feet", "botas": "feet", "sapatos": "feet",
    # rings
    "anel": "ring_l", "anéis": "ring_l", "aneis": "ring_l",
    # main_hand
    "mão": "main_hand", "mao": "main_hand", "principal": "main_hand",
    "arma": "main_hand", "espada": "main_hand", "machado": "main_hand", "lança": "main_hand", "lanca": "main_hand",
    # off_hand
    "secundária": "off_hand", "secundaria": "off_hand", "escudo": "off_hand",
}


def _slots_to_dict(slots_json: str) -> dict[str, dict[str, Any]]:
    """Desserializa o dict de slots do componente Equipment."""
    try:
        data = json.loads(slots_json or "{}")
        if not isinstance(data, dict):
            return {}
        out: dict[str, dict[str, Any]] = {}
        for slot, payload in data.items():
            if slot not in SLOTS or not isinstance(payload, dict):
                continue
            out[slot] = {
                "vnum": str(payload.get("vnum", "")),
                "crafted_id": str(payload.get("crafted_id", "") or "") or None,
            }
        return out
    except (TypeError, json.JSONDecodeError):
        return {}


def _dict_to_slots(slots: dict[str, dict[str, Any]]) -> str:
    """Serializa o dict de slots pro formato JSON no tag_store."""
    payload: dict[str, dict[str, Any]] = {}
    for slot, entry in slots.items():
        if slot not in SLOTS or not isinstance(entry, dict):
            continue
        payload[slot] = {
            "vnum": str(entry.get("vnum", "")),
            "crafted_id": entry.get("crafted_id") or None,
        }
    return json.dumps(payload, ensure_ascii=False, sort_keys=True)


def _ensure_component(tag_store: Any, entity_id: str) -> None:
    """Cria o componente Equipment se ainda não existir (idempotente)."""
    existing = component_mod.get(tag_store, entity_id, "Equipment")
    if existing is not None:
        return
    component_mod.attach(
        tag_store, entity_id,
        Component(name="Equipment", tags={"slots": "{}"}),
    )


def _resolve_target_slot(blueprint: dict[str, Any] | None, target_slot: str | None) -> str | None:
    """Resolve o slot canônico a partir de um alvo textual (ex: 'mão', 'anel').

    Aceita tanto o slot canônico direto quanto um alias PT-BR.
    Retorna None se não conseguir resolver.
    """
    if not target_slot:
        return None
    target = target_slot.casefold().strip()
    if target in SLOTS:
        return target
    if target in SLOT_ALIASES:
        return SLOT_ALIASES[target]
    return None


def get_equipped(tag_store: Any, entity_id: str) -> dict[str, dict[str, Any]]:
    """Retorna {slot: {vnum, crafted_id}} para o player."""
    _ensure_component(tag_store, entity_id)
    comp = component_mod.get(tag_store, entity_id, "Equipment")
    if comp is None:
        return {}
    return _slots_to_dict(comp.tags.get("slots", "{}"))


def get_equipped_summary(
    tag_store: Any,
    entity_id: str,
    object_loader: Any | None = None,
    lang: str = "pt",
) -> list[dict[str, str]]:
    """Retorna lista formatada [{slot, slot_label, name}] para exibição."""
    equipped = get_equipped(tag_store, entity_id)
    out: list[dict[str, str]] = []
    for slot in SLOTS:
        entry = equipped.get(slot)
        name = ""
        if entry and object_loader is not None:
            vnum = str(entry.get("vnum", ""))
            blueprint = object_loader.get(vnum)
            if blueprint is not None:
                nm = blueprint.get("name", {})
                if isinstance(nm, dict):
                    name = str(nm.get(lang) or nm.get("pt") or nm.get("en") or vnum)
                else:
                    name = str(nm or vnum)
            else:
                name = vnum
        out.append({
            "slot": slot,
            "slot_label": SLOT_LABELS_PT.get(slot, slot),
            "name": name,
        })
    return out


def get_equippable_slot(blueprint: dict[str, Any]) -> str | None:
    """Decobre o slot canônico de um item pelo blueprint (slot explícito ou kind default)."""
    if not isinstance(blueprint, dict):
        return None
    eq = blueprint.get("equippable")
    if isinstance(eq, dict) and eq.get("slot") in SLOTS:
        return str(eq.get("slot"))
    if isinstance(eq, str) and eq in SLOTS:
        return eq
    kind = str(blueprint.get("kind") or blueprint.get("category") or "").casefold()
    return KIND_DEFAULT_SLOT.get(kind)


def get_equippable_alternatives(blueprint: dict[str, Any]) -> list[str]:
    """Slots alternativos nos quais o item pode entrar (ex: ring pode ser L ou R)."""
    if not isinstance(blueprint, dict):
        return []
    eq = blueprint.get("equippable", {})
    extras = []
    if isinstance(eq, dict):
        for s in eq.get("alt_slots", []):
            if s in SLOTS:
                extras.append(s)
    kind = str(blueprint.get("kind") or "").casefold()
    if kind == "ring" and "ring_r" not in extras:
        extras.append("ring_r")
    if kind == "weapon" and "off_hand" not in extras:
        # Armas leves podem ir na off-hand
        if blueprint.get("two_handed") is not True:
            extras.append("off_hand")
    return extras


def is_equippable(blueprint: dict[str, Any] | None) -> bool:
    """Verifica se um item pode ser equipado."""
    return get_equippable_slot(blueprint) is not None


def equip(
    tag_store: Any,
    entity_id: str,
    vnum: str,
    crafted_id: str | None = None,
    target_slot: str | None = None,
) -> tuple[bool, str]:
    """Coloca o item no slot apropriado.

    Se `target_slot` for fornecido, tenta esse slot (e aliases). Caso
    contrário, usa o slot padrão do blueprint. Se já houver algo no slot,
    desequipa o item anterior e devolve ao inventário (remove vínculo).

    Retorna (sucesso, mensagem_pra_jogador).
    """
    _ensure_component(tag_store, entity_id)
    comp = component_mod.get(tag_store, entity_id, "Equipment")
    if comp is None:
        return False, "Sistema de equipamento indisponível."
    equipped = _slots_to_dict(comp.tags.get("slots", "{}"))

    # Resolver slot: alvo explícito > equippavel do blueprint
    if target_slot:
        slot = _resolve_target_slot({"equippable": {"slot": "main_hand"}}, target_slot)
        if slot is None:
            return False, f"Slot '{target_slot}' desconhecido."
    else:
        # Resolve via blueprint (que deve estar disponível no caller); aqui
        # usamos um fallback razoável: aceitar qualquer slot que esteja vazio
        # ou que faça match com a heurística de kind. O caller (cmd_wield/
        # etc) deve passar target_slot quando quiser precisão.
        slot = None

    if slot is None or slot not in SLOTS:
        return False, "Não consegui determinar em qual slot colocar este item."

    # Desequipa o que estiver lá
    previous = equipped.get(slot)
    equipped[slot] = {"vnum": vnum, "crafted_id": crafted_id}

    comp.tags["slots"] = _dict_to_slots(equipped)
    component_mod.attach(tag_store, entity_id, comp)
    if previous:
        return True, f"Item anterior removido do slot '{SLOT_LABELS_PT.get(slot, slot)}' e substituído."
    return True, f"Equipado em {SLOT_LABELS_PT.get(slot, slot)}."


def equip_with_blueprint(
    tag_store: Any,
    entity_id: str,
    vnum: str,
    blueprint: dict[str, Any],
    crafted_id: str | None = None,
    target_slot: str | None = None,
) -> tuple[bool, str, str | None]:
    """Versão que conhece o blueprint. Resolve slot automaticamente e retorna (ok, msg, slot_usado)."""
    _ensure_component(tag_store, entity_id)
    comp = component_mod.get(tag_store, entity_id, "Equipment")
    if comp is None:
        return False, "Sistema de equipamento indisponível.", None
    equipped = _slots_to_dict(comp.tags.get("slots", "{}"))

    # 1) Tenta slot explícito
    slot = _resolve_target_slot(blueprint, target_slot)
    # 2) Slot padrão do blueprint
    if not slot:
        slot = get_equippable_slot(blueprint)
    if not slot:
        return False, "Este item não pode ser equipado.", None

    # Se o item é anel e o slot_l já está cheio, tenta ring_r automaticamente
    if slot == "ring_l" and slot in equipped and not target_slot:
        alt = "ring_r"
        if alt not in equipped:
            slot = alt

    # Desequipa o que estava lá
    previous = equipped.get(slot)
    equipped[slot] = {"vnum": vnum, "crafted_id": crafted_id}

    comp.tags["slots"] = _dict_to_slots(equipped)
    component_mod.attach(tag_store, entity_id, comp)
    label = SLOT_LABELS_PT.get(slot, slot)
    if previous:
        return True, f"Você desequipa o item anterior e equipa em {label}.", slot
    return True, f"Você equipa em {label}.", slot


def unequip(
    tag_store: Any,
    entity_id: str,
    target_slot: str | None = None,
) -> tuple[bool, str, str | None]:
    """Tira o item do slot. Retorna (ok, msg, vnum_que_foi_desequipado)."""
    _ensure_component(tag_store, entity_id)
    comp = component_mod.get(tag_store, entity_id, "Equipment")
    if comp is None:
        return False, "Sistema de equipamento indisponível.", None
    equipped = _slots_to_dict(comp.tags.get("slots", "{}"))

    if target_slot:
        slot = _resolve_target_slot({}, target_slot)
    else:
        # Sem alvo: desequipa o primeiro slot preenchido
        slot = next((s for s in SLOTS if s in equipped), None)

    if not slot or slot not in equipped:
        return False, "Você não tem nada equipado nesse slot.", None

    entry = equipped.pop(slot)
    comp.tags["slots"] = _dict_to_slots(equipped)
    component_mod.attach(tag_store, entity_id, comp)
    label = SLOT_LABELS_PT.get(slot, slot)
    return True, f"Você desequipa o item de {label}.", str(entry.get("vnum", ""))


def is_equipped(tag_store: Any, entity_id: str, vnum: str, crafted_id: str | None = None) -> bool:
    """Verifica se um item está equipado em qualquer slot."""
    equipped = get_equipped(tag_store, entity_id)
    for entry in equipped.values():
        if entry.get("vnum") == vnum and (entry.get("crafted_id") or None) == (crafted_id or None):
            return True
    return False


def format_equipped_line(
    tag_store: Any,
    entity_id: str,
    object_loader: Any | None = None,
    lang: str = "pt",
) -> str:
    """Retorna uma linha formatada com o equipamento atual (vazio se nada)."""
    rows = get_equipped_summary(tag_store, entity_id, object_loader, lang)
    parts: list[str] = []
    for row in rows:
        name = row["name"]
        if name:
            parts.append(f"{row['slot_label']}: {name}")
    if not parts:
        return ""
    return "Equipamento: " + " · ".join(parts)

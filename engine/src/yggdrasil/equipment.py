"""Equipment — gerencia o que o player tem vestido/empunhado/segurado (skin).

Modelo (v0.3 — equipment ↔ inventory):
- 22 slots canônicos, agrupados em 4 categorias:
  * 10 ARMOR: head, face, shoulder, back, body, arms, hands, waist, legs, feet
  *  9 ACCESSORY: nose, ear_l, ear_r, neck_1, neck_2, wrist_l, wrist_r,
                   finger_l, finger_r
  *  1 LIGHT: light (slot dedicado — não consome off_hand)
  *  2 HAND: main_hand, off_hand (armas, ferramentas, escudos, tochas...)

- Dual slots (auto-fall quando o lado default está cheio):
    finger_l ↔ finger_r   (aneis)
    ear_l    ↔ ear_r      (brincos)
    neck_1   ↔ neck_2     (colares / amuletos)
    wrist_l  ↔ wrist_r    (pulseiras)

- AO EQUIPAR: o item SAI do inventário (libera 1 slot). O vnum +
  (crafted_id opcional) é guardado num dict `slots` no componente
  Equipment. unequip devolve o item AO INVENTÁRIO (ou ao chão se
  inventário cheio).
  - Se o slot já está ocupado, o item anterior volta ao inventário
    antes do novo ser equipado.
  - Se o inventário está cheio e há substituição, o item antigo vai
    AO CHÃO da sala atual (não é perdido).
  - Se o inventário está cheio no unequip, o item vai AO CHÃO.

- Blueprint opcional pode ter `equippable` (dict) com:
    {
      "slot": "main_hand" | "body" | "light" | ...,  # obrigatório
      "kind": "weapon" | "armor" | "shield" | "ring" | "trinket" | "light",
      "ac": 1,                                # armor class (opcional)
      "damage": "1d6",                        # string de dado (opcional)
      "speed": 1,                             # initiative bonus (opcional)
      "weight": 4,                            # peso p/ cálculo de 1H/2H
                                                # (Ares decide no combate,
                                                #  baseado em STR vs peso —
                                                #  equipamento não hardcoda)
      "light_source": true,                   # emite luz (tocha, lanterna)
      "effects": { ... }                       # buffs/debuffs no player
    }

IMPORTANTE: 1H vs 2H NÃO é decidido aqui. O motor de combate (Ares) compara
a STR do jogador com o `weight` da arma para decidir quantas mãos são
necessárias. Equipamento aceita qualquer arma em main_hand e qualquer
item não-conflitante em off_hand (off_hand é só mais um slot).

Persistência (v0.1): in-memory no PlayerSession via TagStore.
"""
from __future__ import annotations

import json
import logging
from typing import Any

from yggdrasil import component as component_mod
from yggdrasil.component import Component

log = logging.getLogger("yggdrasil.equipment")

# 22 slots canônicos do Aethernus, agrupados por categoria.
# A ORDEM importa: get_equipped_summary() e o look exibem nessa ordem,
# então agrupei por região anatômica (cabeça → pés).
SLOTS: tuple[str, ...] = (
    # ARMOR (10) — cada peça cobre uma região do corpo
    "head",         # elmo, capuz, chapéu
    "face",         # máscara, óculos, viseira
    "shoulder",     # ombreiras, pauldrons
    "back",         # capa, manto, pavise
    "body",         # peitoral, gibão, túnica
    "arms",         # braçadeiras, vambraces
    "hands",        # luvas, manoplas
    "waist",        # cinturão, faixa, cinto
    "legs",         # perneiras, calças reforçadas
    "feet",         # botas, sapatos
    # ACCESSORY (9) — adornos com slots anatômicos específicos
    "nose",         # piercing nasal (raro)
    "ear_l",        # brinco esquerdo
    "ear_r",        # brinco direito
    "neck_1",       # colar / amuleto / pingente (1º pescoço)
    "neck_2",       # 2º colar (sobre o 1º)
    "wrist_l",      # pulseira / bracelete esquerdo
    "wrist_r",      # pulseira / bracelete direito
    "finger_l",     # anel mão esquerda
    "finger_r",     # anel mão direita
    # LIGHT (1) — slot dedicado para fontes de luz intrínsecas
    # (lanterna mágica, amuleto radiante). NÃO consome off_hand.
    "light",
    # HAND (2) — empunhar (main_hand) e segurar/escudo (off_hand)
    "main_hand",    # arma principal
    "off_hand",     # arma secundária, escudo, tocha, ferramenta
)

SLOT_LABELS_PT: dict[str, str] = {
    # ARMOR
    "head": "Cabeça",
    "face": "Rosto",
    "shoulder": "Ombros",
    "back": "Costas",
    "body": "Tronco",
    "arms": "Braços",
    "hands": "Mãos",
    "waist": "Cintura",
    "legs": "Pernas",
    "feet": "Pés",
    # ACCESSORY
    "nose": "Nariz",
    "ear_l": "Orelha (esq.)",
    "ear_r": "Orelha (dir.)",
    "neck_1": "Pescoço 1",
    "neck_2": "Pescoço 2",
    "wrist_l": "Pulso (esq.)",
    "wrist_r": "Pulso (dir.)",
    "finger_l": "Dedo (esq.)",
    "finger_r": "Dedo (dir.)",
    # LIGHT
    "light": "Luz",
    # HAND
    "main_hand": "Mão principal",
    "off_hand": "Mão secundária",
}

# Defaults por kind (sem `equippable` no blueprint).
# Para itens com `equippable.slot` explícito, isso é ignorado.
KIND_DEFAULT_SLOT: dict[str, str] = {
    # HANDS
    "weapon": "main_hand",
    "shield": "off_hand",
    "tool": "main_hand",
    "torch": "off_hand",       # tocha comum: ocupa off_hand
    "lantern": "off_hand",     # lanterna de bolso: ocupa off_hand
    # ARMOR
    "armor": "body",
    "helm": "head", "helmet": "head", "hat": "head", "hood": "head", "cap": "head",
    "gloves": "hands", "gauntlets": "hands", "mittens": "hands",
    "boots": "feet", "shoes": "feet", "sandals": "feet",
    "cloak": "back", "cape": "back", "pavise": "back", "quiver": "back",
    "mask": "face", "visor": "face", "goggles": "face",
    "belt": "waist", "sash": "waist", "girdle": "waist",
    "bracer": "arms", "bracers": "arms", "vambrace": "arms", "vambraces": "arms",
    "leg_armor": "legs", "greaves": "legs", "leggings": "legs",
    "pauldron": "shoulder", "pauldrons": "shoulder", "mantle": "shoulder",
    # ACCESSORY
    "ring": "finger_l",            # anel → dedo esquerdo, auto-fall p/ direito
    "earring": "ear_l",            # brinco → orelha esquerda, auto-fall p/ direita
    "nose_ring": "nose",           # piercing nasal
    "nosering": "nose",
    "necklace": "neck_1",          # colar → pescoço 1, auto-fall p/ pescoço 2
    "amulet": "neck_1",            # amuleto
    "collar": "neck_1",
    "pendant": "neck_1",
    "torc": "neck_1",
    "bracelet": "wrist_l",         # pulseira → pulso esq, auto-fall p/ dir
    "cuff": "wrist_l",
    "watch": "wrist_l",
    # LIGHT — fonte de luz intrínseca, usa slot dedicado (não consome off_hand)
    "light": "light",
    "light_source": "light",
    "holy_lantern": "light",
    "radiant_amulet": "neck_1",    # amuleto radiante: vai no pescoço
                                   # mas a luz vem do efeito, não do slot
}

# Aliases PT-BR → slot canônico
SLOT_ALIASES: dict[str, str] = {
    # ─── ARMOR ─────────────────────────────────────────────────────────
    # head
    "cabeça": "head", "cabeca": "head",
    "elmo": "head", "capacete": "head", "capuz": "head",
    "chapéu": "head", "chapeu": "head", "gorro": "head",
    # face
    "rosto": "face", "face": "face",
    "máscara": "face", "mascara": "face", "visira": "face", "óculos": "face", "oculos": "face",
    # shoulder
    "ombros": "shoulder", "ombro": "shoulder",
    "ombreiras": "shoulder", "pauldrons": "shoulder", "manto curto": "shoulder",
    # back
    "costas": "back", "capa": "back", "manto": "back",
    "clâmide": "back", "clamide": "back", "pavise": "back", "aljava": "back",
    # body
    "tronco": "body", "peito": "body", "peitoral": "body",
    "armadura": "body", "corpo": "body",
    "túnica": "body", "tunica": "body", "gibão": "body", "gibao": "body",
    "couraca": "body", "couraça": "body",
    # arms
    "braços": "arms", "bracos": "arms", "braço": "arms", "braco": "arms",
    "braçadeiras": "arms", "bracadeiras": "arms", "vambraces": "arms",
    # hands
    "mãos": "hands", "maos": "hands", "mao": "hands",
    "luvas": "hands", "luva": "hands", "manoplas": "hands", "manopla": "hands",
    # waist
    "cintura": "waist", "cinturão": "waist", "cinturao": "waist",
    "faixa": "waist", "cinto": "waist", "tali": "waist",
    # legs
    "pernas": "pernas", "perna": "perna",  # "pernas" cai fora, ver abaixo
    "perneiras": "legs", "calças": "legs", "calcas": "legs", "calça": "legs", "calca": "legs",
    "grevas": "legs", "leggings": "legs",
    # feet
    "pés": "feet", "pes": "feet", "pé": "feet", "pe": "feet",
    "botas": "feet", "bota": "feet", "sapatos": "feet", "sapato": "feet", "sandália": "feet", "sandalia": "feet",
    # ─── ACCESSORY ─────────────────────────────────────────────────────
    # nose
    "nariz": "nose", "piercing": "nose", "piercing nasal": "nose",
    # ear (l/r via segundo alias)
    "orelha": "ear_l", "orelha esquerda": "ear_l", "orelha esq": "ear_l",
    "orelha direita": "ear_r", "orelha dir": "ear_r",
    "brinco": "ear_l", "brincos": "ear_l", "brinco esquerdo": "ear_l", "brinco direito": "ear_r",
    # neck (1/2)
    "pescoço": "neck_1", "pescoco": "neck_1", "garganta": "neck_1",
    "pescoço 1": "neck_1", "pescoco 1": "neck_1", "primeiro pescoço": "neck_1",
    "pescoço 2": "neck_2", "pescoco 2": "neck_2", "segundo pescoço": "neck_2",
    "colar": "neck_1", "amuleto": "neck_1", "pingente": "neck_1",
    "torc": "neck_1", "gargantilha": "neck_1",
    # wrist (l/r)
    "pulso": "wrist_l", "pulso esquerdo": "wrist_l", "pulso esq": "wrist_l",
    "pulso direito": "wrist_r", "pulso dir": "wrist_r",
    "pulseira": "wrist_l", "bracelete": "wrist_l", "tornozeleira": "wrist_l",
    # finger (l/r)
    "dedo": "finger_l", "dedo esquerdo": "finger_l", "dedo esq": "finger_l",
    "dedo direito": "finger_r", "dedo dir": "finger_r",
    "anel": "finger_l", "anéis": "finger_l", "aneis": "finger_l", "anel esquerdo": "finger_l", "anel direito": "finger_r",
    # ─── LIGHT ─────────────────────────────────────────────────────────
    "luz": "light", "iluminação": "light", "iluminacao": "light",
    "lanterna": "light", "lamparina": "light", "candeeiro": "light",
    "fonte de luz": "light",
    # ─── HANDS ─────────────────────────────────────────────────────────
    "mão": "main_hand", "mao": "main_hand", "principal": "main_hand",
    "arma": "main_hand", "espada": "main_hand", "machado": "main_hand",
    "lança": "main_hand", "lanca": "main_hand", "adaga": "main_hand",
    "punhal": "main_hand", "clava": "main_hand", "maça": "main_hand", "maca": "main_hand",
    "arco": "main_hand", "besta": "main_hand", "cajado": "main_hand", "cajado arcano": "main_hand",
    "mão secundária": "off_hand", "mao secundaria": "off_hand",
    "secundária": "off_hand", "secundaria": "off_hand", "off": "off_hand",
    "escudo": "off_hand", "tocha": "off_hand",
    "segun": "off_hand", "hold": "off_hand", "segurar": "off_hand",
    "broquel": "off_hand", "adarga": "off_hand",
}

# Propriedades dos slots. Usado pelo auto-fall, pelas validações de
# dual-slot e para detectar qual categoria o slot pertence.
SLOT_PROPERTIES: dict[str, dict[str, Any]] = {
    # ARMOR
    "head": {"category": "armor"},
    "face": {"category": "armor"},
    "shoulder": {"category": "armor"},
    "back": {"category": "armor"},
    "body": {"category": "armor"},
    "arms": {"category": "armor"},
    "hands": {"category": "armor"},
    "waist": {"category": "armor"},
    "legs": {"category": "armor"},
    "feet": {"category": "armor"},
    # ACCESSORY — dual partners
    "nose": {"category": "accessory"},
    "ear_l": {"category": "accessory", "dual_partner": "ear_r"},
    "ear_r": {"category": "accessory", "dual_partner": "ear_l"},
    "neck_1": {"category": "accessory", "dual_partner": "neck_2"},
    "neck_2": {"category": "accessory", "dual_partner": "neck_1"},
    "wrist_l": {"category": "accessory", "dual_partner": "wrist_r"},
    "wrist_r": {"category": "accessory", "dual_partner": "wrist_l"},
    "finger_l": {"category": "accessory", "dual_partner": "finger_r"},
    "finger_r": {"category": "accessory", "dual_partner": "finger_l"},
    # LIGHT — dedicado, não consome off_hand
    "light": {"category": "light", "consumes_hand": False},
    # HANDS
    "main_hand": {"category": "hand"},
    "off_hand": {"category": "hand"},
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
    """Retorna lista formatada [{slot, slot_label, name}] para exibição.

    `name` é o `short` do blueprint (descrição breve, 1-3 palavras),
    com fallback pro `name` se não tiver `short` definido.
    """
    equipped = get_equipped(tag_store, entity_id)
    out: list[dict[str, str]] = []
    for slot in SLOTS:
        entry = equipped.get(slot)
        name = ""
        if entry and object_loader is not None:
            vnum = str(entry.get("vnum", ""))
            blueprint = object_loader.get(vnum)
            if blueprint is not None:
                # Prefer `short` (inline display) → fallback to `name`
                short = blueprint.get("short")
                nm = short if short is not None else blueprint.get("name", {})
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
    """Slots alternativos nos quais o item pode entrar.

    - Anéis/aneis: finger_l + finger_r
    - Brincos: ear_l + ear_r
    - Colares/amuletos: neck_1 + neck_2
    - Pulseiras: wrist_l + wrist_r
    - Armas: off_hand (dual-wield, ou shield na outra mão)
    - Escudos: back (pavise na costas)
    - Tochas: light (slot dedicado p/ tochas mágicas)

    NOTA: 1H vs 2H NÃO é decidido aqui. O motor de combate (Ares)
    compara STR do jogador com o `weight` da arma.
    """
    if not isinstance(blueprint, dict):
        return []
    eq = blueprint.get("equippable", {})
    extras: list[str] = []
    if isinstance(eq, dict):
        for s in eq.get("alt_slots", []):
            if s in SLOTS and s not in extras:
                extras.append(s)
    kind = str(blueprint.get("kind") or "").casefold()

    # Dual-slot pairs
    dual_groups: dict[tuple[str, ...], tuple[str, ...]] = {
        ("ring", "finger"): ("finger_l", "finger_r"),
        ("earring", "ear"): ("ear_l", "ear_r"),
        ("necklace", "amulet", "pendant", "collar", "torc"): ("neck_1", "neck_2"),
        ("bracelet", "cuff", "watch"): ("wrist_l", "wrist_r"),
    }
    for kinds, slots in dual_groups.items():
        if kind in kinds:
            for s in slots:
                if s not in extras:
                    extras.append(s)

    # Light sources — pode ir em off_hand (tocha) ou no slot light (mágica)
    if kind in {"torch", "lantern"} and "light" not in extras:
        extras.append("light")
    if kind in {"light", "light_source", "holy_lantern"} and "off_hand" not in extras:
        extras.append("off_hand")

    # Armas: dual-wield (off_hand como alternativa) — exceto se for escudo
    if kind == "weapon" and "off_hand" not in extras:
        extras.append("off_hand")

    # Escudos: podem ir nas costas (pavise / escudo grande)
    if kind == "shield" and "back" not in extras:
        extras.append("back")

    return extras


def get_dual_partner(slot: str) -> str | None:
    """Retorna o slot dual-partner (finger_l ↔ finger_r, etc). None se single."""
    props = SLOT_PROPERTIES.get(slot, {})
    return props.get("dual_partner")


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
    """
    _ensure_component(tag_store, entity_id)
    comp = component_mod.get(tag_store, entity_id, "Equipment")
    if comp is None:
        return False, "Sistema de equipamento indisponível."
    equipped = _slots_to_dict(comp.tags.get("slots", "{}"))

    if target_slot:
        slot = _resolve_target_slot({"equippable": {"slot": "main_hand"}}, target_slot)
        if slot is None:
            return False, f"Slot '{target_slot}' desconhecido."
    else:
        slot = None

    if slot is None or slot not in SLOTS:
        return False, "Não consegui determinar em qual slot colocar este item."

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
    """Versão que conhece o blueprint. Resolve slot automaticamente e retorna (ok, msg, slot_usado).

    Comportamentos:
    - target_slot explícito tem prioridade absoluta
    - sem target: usa o slot default do blueprint
    - para dual slots (finger/ear/neck/wrist), se o lado default está cheio
      E o player não pediu um lado específico, auto-fall pro parceiro
    """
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

    # Auto-fall para dual slots (somente se o player não pediu um lado)
    if not target_slot:
        partner = get_dual_partner(slot)
        if partner and slot in equipped and partner not in equipped:
            slot = partner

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


# ─── Inventory-aware wrappers (v0.3) ────────────────────────────────────
#
# Estas funções combinam slot-manipulation + inventário:
# - equip_from_inventory: remove do inventário, põe no slot
# - unequip_to_inventory: tira do slot, devolve ao inventário
#
# Se o inventário está cheio no unequip/substituição, o item vai pro chão
# da sala atual (se uma `ground_id` for passada). Sem `ground_id`, retorna
# erro.


def equip_from_inventory(
    tag_store: Any,
    entity_id: str,
    vnum: str,
    blueprint: dict[str, Any],
    entry: dict[str, Any],
    object_loader: Any | None = None,
    target_slot: str | None = None,
    ground_id: str | None = None,
) -> tuple[bool, str, str | None]:
    """Equipa um item vindo do inventário.

    1. Resolve o slot via blueprint/target
    2. Remove 1 unidade do inventário
    3. Se o slot já estava ocupado, devolve o item anterior ao
       inventário (ou ao chão se cheio)
    4. Seta o novo item no slot

    Retorna (ok, msg, slot_usado).
    """
    from yggdrasil.inventory import Inventory

    _ensure_component(tag_store, entity_id)
    comp = component_mod.get(tag_store, entity_id, "Equipment")
    if comp is None:
        return False, "Sistema de equipamento indisponível.", None
    equipped = _slots_to_dict(comp.tags.get("slots", "{}"))

    # 1) Resolver slot
    slot = _resolve_target_slot(blueprint, target_slot)
    if not slot:
        slot = get_equippable_slot(blueprint)
    if not slot:
        # Rollback: devolve a unidade ao inventário (na verdade não saiu ainda)
        return False, "Este item não pode ser equipado.", None

    # Auto-fall para dual slots
    if not target_slot:
        partner = get_dual_partner(slot)
        if partner and slot in equipped and partner not in equipped:
            slot = partner

    # 2) Remover do inventário
    is_stackable = bool(entry.get("is_stackable", True))
    removed = Inventory.remove_entry(tag_store, entity_id, entry, qty=1)
    if removed != 1:
        return False, "Você não possui esse item (ou ele mudou).", None

    # 3) Lidar com o item anterior no slot (se houver)
    previous = equipped.get(slot)
    previous_added_back: bool = True
    previous_msg: str = ""
    if previous:
        prev_vnum = str(previous.get("vnum", ""))
        prev_crafted = previous.get("crafted_id") or None
        # Tentar adicionar de volta ao inventário
        if prev_vnum:
            prev_blueprint = object_loader.get(prev_vnum) if object_loader else None
            prev_stackable = bool((prev_blueprint or {}).get("is_stackable", True))
            # Nome display do item anterior — NUNCA vaza o vnum pro jogador.
            # Se não tiver blueprint, usa o vnum como fallback (improvável).
            if prev_blueprint is not None:
                from yggdrasil.i18n import pick as _i18n_pick
                prev_name = _i18n_pick(
                    prev_blueprint.get("short") or prev_blueprint.get("name", {}),
                    lang,
                ) or prev_vnum
            else:
                prev_name = prev_vnum
            fits, _ = Inventory.can_fit(
                tag_store, entity_id, prev_vnum, 1,
                is_stackable=prev_stackable, object_loader=object_loader,
            )
            if fits:
                Inventory.add_item(
                    tag_store, entity_id, prev_vnum, 1,
                    is_stackable=prev_stackable, object_loader=object_loader,
                    crafted_id=prev_crafted,
                )
                previous_msg = f" (item anterior '{prev_name}' voltou ao inventário)"
            elif ground_id:
                # Inventário cheio → chão
                Inventory.add_item(
                    tag_store, ground_id, prev_vnum, 1,
                    is_stackable=prev_stackable, object_loader=object_loader,
                    crafted_id=prev_crafted,
                )
                previous_msg = f" (item anterior '{prev_name}' foi pro chão, inventário cheio)"
            else:
                # Sem chão também → rollback
                Inventory.add_item(
                    tag_store, entity_id, vnum, 1,
                    is_stackable=is_stackable, object_loader=object_loader,
                    crafted_id=entry.get("crafted_id") or None,
                )
                return False, f"Inventário cheio e sem chão disponível; item anterior não pôde ser guardado.", None
        else:
            previous_added_back = False

    # 4) Setar o novo item no slot
    crafted_id = entry.get("crafted_id") or None
    equipped[slot] = {"vnum": vnum, "crafted_id": crafted_id}
    comp.tags["slots"] = _dict_to_slots(equipped)
    component_mod.attach(tag_store, entity_id, comp)

    label = SLOT_LABELS_PT.get(slot, slot)
    msg = f"Você equipa em {label}{previous_msg}." if previous_msg else f"Você equipa em {label}."
    return True, msg, slot


def unequip_to_inventory(
    tag_store: Any,
    entity_id: str,
    target_slot: str | None = None,
    object_loader: Any | None = None,
    ground_id: str | None = None,
) -> tuple[bool, str, str | None, str | None]:
    """Tira o item do slot e devolve ao inventário (ou ao chão se cheio).

    Retorna (ok, msg, slot_usado, vnum_que_saiu).
    """
    from yggdrasil.inventory import Inventory

    _ensure_component(tag_store, entity_id)
    comp = component_mod.get(tag_store, entity_id, "Equipment")
    if comp is None:
        return False, "Sistema de equipamento indisponível.", None, None
    equipped = _slots_to_dict(comp.tags.get("slots", "{}"))

    if target_slot:
        slot = _resolve_target_slot({}, target_slot)
    else:
        slot = next((s for s in SLOTS if s in equipped), None)

    if not slot or slot not in equipped:
        return False, "Você não tem nada equipado nesse slot.", None, None

    entry = equipped.pop(slot)
    vnum = str(entry.get("vnum", ""))
    crafted_id = entry.get("crafted_id") or None

    # Tentar adicionar ao inventário
    if vnum:
        bp = object_loader.get(vnum) if object_loader else None
        stackable = bool((bp or {}).get("is_stackable", True))
        fits, _ = Inventory.can_fit(
            tag_store, entity_id, vnum, 1,
            is_stackable=stackable, object_loader=object_loader,
        )
        if fits:
            Inventory.add_item(
                tag_store, entity_id, vnum, 1,
                is_stackable=stackable, object_loader=object_loader,
                crafted_id=crafted_id,
            )
            where = "inventário"
        elif ground_id:
            Inventory.add_item(
                tag_store, ground_id, vnum, 1,
                is_stackable=stackable, object_loader=object_loader,
                crafted_id=crafted_id,
            )
            where = "chão (inventário cheio)"
        else:
            # Sem chão — rollback: volta pro slot
            equipped[slot] = entry
            comp.tags["slots"] = _dict_to_slots(equipped)
            component_mod.attach(tag_store, entity_id, comp)
            return False, f"Inventário cheio e sem chão disponível; item não pôde sair do slot.", slot, vnum
    else:
        where = "(item sem vnum)"

    comp.tags["slots"] = _dict_to_slots(equipped)
    component_mod.attach(tag_store, entity_id, comp)
    label = SLOT_LABELS_PT.get(slot, slot)
    return True, f"Você desequipa {label} (item foi pro {where}).", slot, vnum


def format_equipment_block(
    tag_store: Any,
    entity_id: str,
    object_loader: Any | None = None,
    lang: str = "pt",
) -> str:
    """Retorna um bloco multi-linha formatado com o equipamento atual.

    Usado pelo comando `equipment` / `eq` / `slots` / `skin`.
    """
    rows = get_equipped_summary(tag_store, entity_id, object_loader, lang)
    lines: list[str] = ["=== Equipamento ==="]
    filled = 0
    for row in rows:
        name = row["name"]
        if name:
            lines.append(f"  {row['slot_label']:20s} : {name}")
            filled += 1
    if filled == 0:
        lines.append("  (nada equipado)")
    lines.append(f"  ({filled} slot(s) ocupado(s))")
    return "\n".join(lines)

"""Equipment — skin system tests.

Cobre (v0.2 — 22 slots):
- Inicialização idempotente
- Equip/unequip em slots canônicos (todos os 22)
- Auto-detecção de slot pelo blueprint (kind)
- Substituição de item no mesmo slot
- Dual-slot auto-fall (finger/ear/neck/wrist)
- Light slot dedicado (não consome off_hand)
- Alvos PT-BR (novos aliases: nariz, orelha, pulso, pescoço 1/2, dedo, etc.)
- is_equippable + get_equippable_slot + get_dual_partner
- format_equipped_line / get_equipped_summary
- Round-trip com crafted_id
- Remoção preserva inventário (item não some, só perde o vínculo)
- 1H vs 2H NÃO é hardcoded (Ares decide via STR vs weight)
"""
from __future__ import annotations

import sys
from pathlib import Path

# Bootstrap path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from yggdrasil.equipment import (  # noqa: E402
    SLOTS, SLOT_LABELS_PT, SLOT_ALIASES, KIND_DEFAULT_SLOT,
    SLOT_PROPERTIES,
    equip, equip_with_blueprint, unequip, get_equipped,
    get_equipped_summary, format_equipped_line,
    get_equippable_slot, get_equippable_alternatives, get_dual_partner,
    is_equippable, is_equipped,
)
from yggdrasil.tag_store import TagStore  # noqa: E402


def make_store() -> TagStore:
    return TagStore()


# ─── Initialization ─────────────────────────────────────────────────────


def test_init_creates_component():
    store = make_store()
    eid = "P0000000001"
    equipped = get_equipped(store, eid)
    assert equipped == {}
    # idempotente
    equipped2 = get_equipped(store, eid)
    assert equipped2 == {}


# ─── Basic equip / unequip ──────────────────────────────────────────────


def test_equip_basic_weapon():
    store = make_store()
    eid = "P0000000001"
    ok, msg, slot = equip_with_blueprint(
        store, eid, "W0000000001",
        blueprint={"kind": "weapon", "name": {"pt": "Espada curta"}},
    )
    assert ok is True
    assert slot == "main_hand"
    assert "Mão principal" in msg
    equipped = get_equipped(store, eid)
    assert "main_hand" in equipped
    assert equipped["main_hand"]["vnum"] == "W0000000001"


def test_equip_armor_to_body():
    store = make_store()
    eid = "P0000000001"
    ok, _, slot = equip_with_blueprint(
        store, eid, "A0000000001",
        blueprint={"kind": "armor", "name": {"pt": "Gibão de couro"}},
    )
    assert ok and slot == "body"


def test_equip_with_explicit_slot():
    store = make_store()
    eid = "P0000000001"
    ok, _, slot = equip_with_blueprint(
        store, eid, "B0000000001",
        blueprint={"name": {"pt": "Anel sinete"}},
        target_slot="anel",
    )
    assert ok
    assert slot == "finger_l"


def test_equip_replaces_previous():
    store = make_store()
    eid = "P0000000001"
    equip_with_blueprint(store, eid, "W0000000001", {"kind": "weapon"})
    equip_with_blueprint(store, eid, "W0000000002", {"kind": "weapon"})
    equipped = get_equipped(store, eid)
    assert equipped["main_hand"]["vnum"] == "W0000000002"


def test_unequip_returns_vnum():
    store = make_store()
    eid = "P0000000001"
    equip_with_blueprint(store, eid, "W0000000001", {"kind": "weapon"})
    ok, msg, prev = unequip(store, eid, "main_hand")
    assert ok is True
    assert prev == "W0000000001"
    assert "Mão principal" in msg
    assert get_equipped(store, eid) == {}


def test_unequip_empty_slot():
    store = make_store()
    eid = "P0000000001"
    ok, _, _ = unequip(store, eid, "main_hand")
    assert ok is False


def test_unequip_no_target_finds_first():
    store = make_store()
    eid = "P0000000001"
    equip_with_blueprint(store, eid, "A0000000001", {"kind": "armor"})
    ok, _, prev = unequip(store, eid, None)
    assert ok is True
    assert prev == "A0000000001"
    assert get_equipped(store, eid) == {}


# ─── Dual-slot auto-fall (todos os pares) ───────────────────────────────


def test_finger_auto_falls_to_right():
    """Anel → finger_l. Segundo anel → finger_r."""
    store = make_store()
    eid = "P0000000001"
    equip_with_blueprint(store, eid, "R0000000001", {"kind": "ring"})
    equip_with_blueprint(store, eid, "R0000000002", {"kind": "ring"})
    equipped = get_equipped(store, eid)
    assert "finger_l" in equipped
    assert "finger_r" in equipped


def test_finger_target_slot_overrides():
    store = make_store()
    eid = "P0000000001"
    equip_with_blueprint(store, eid, "R0000000001", {"kind": "ring"}, target_slot="finger_r")
    equipped = get_equipped(store, eid)
    assert equipped["finger_r"]["vnum"] == "R0000000001"


def test_earring_auto_falls():
    store = make_store()
    eid = "P0000000001"
    equip_with_blueprint(store, eid, "E0000000001", {"kind": "earring"})
    equip_with_blueprint(store, eid, "E0000000002", {"kind": "earring"})
    equipped = get_equipped(store, eid)
    assert "ear_l" in equipped
    assert "ear_r" in equipped


def test_necklace_auto_falls_to_neck_2():
    store = make_store()
    eid = "P0000000001"
    equip_with_blueprint(store, eid, "N0000000001", {"kind": "amulet"})
    equip_with_blueprint(store, eid, "N0000000002", {"kind": "necklace"})
    equipped = get_equipped(store, eid)
    assert "neck_1" in equipped
    assert "neck_2" in equipped


def test_bracelet_auto_falls():
    store = make_store()
    eid = "P0000000001"
    equip_with_blueprint(store, eid, "W0000000001", {"kind": "bracelet"})
    equip_with_blueprint(store, eid, "W0000000002", {"kind": "cuff"})
    equipped = get_equipped(store, eid)
    assert "wrist_l" in equipped
    assert "wrist_r" in equipped


def test_nose_does_not_auto_fall():
    """Nariz é single (não tem dual_partner)."""
    store = make_store()
    eid = "P0000000001"
    ok1, _, s1 = equip_with_blueprint(store, eid, "N0000000001", {"kind": "nose_ring"})
    ok2, _, s2 = equip_with_blueprint(store, eid, "N0000000002", {"kind": "nose_ring"})
    assert ok1 and s1 == "nose"
    # Segundo piercing tenta ocupar o mesmo slot e substitui
    assert ok2 and s2 == "nose"
    equipped = get_equipped(store, eid)
    assert equipped["nose"]["vnum"] == "N0000000002"


# ─── Light slot (dedicado, não consome off_hand) ────────────────────────


def test_light_kind_uses_light_slot():
    store = make_store()
    eid = "P0000000001"
    ok, _, slot = equip_with_blueprint(
        store, eid, "L0000000001",
        blueprint={"kind": "holy_lantern"},
    )
    assert ok and slot == "light"


def test_light_does_not_consume_off_hand():
    """Se a luz está no slot light, off_hand continua livre."""
    store = make_store()
    eid = "P0000000001"
    # Coloca luz no slot dedicado
    equip_with_blueprint(store, eid, "L0000000001", {"kind": "light"})
    # Coloca escudo na off_hand
    ok, _, slot = equip_with_blueprint(store, eid, "S0000000001", {"kind": "shield"})
    assert ok and slot == "off_hand"
    equipped = get_equipped(store, eid)
    assert "light" in equipped
    assert "off_hand" in equipped
    assert equipped["light"]["vnum"] == "L0000000001"
    assert equipped["off_hand"]["vnum"] == "S0000000001"


def test_torch_uses_off_hand_by_default():
    """Tocha (kind=torch) vai pra off_hand por default (não é mágica)."""
    store = make_store()
    eid = "P0000000001"
    ok, _, slot = equip_with_blueprint(
        store, eid, "T0000000001",
        blueprint={"kind": "torch"},
    )
    assert ok and slot == "off_hand"


def test_torch_can_use_light_slot_via_alt():
    """Tocha mágica com `equippable.alt_slots` pode ir no slot light."""
    store = make_store()
    eid = "P0000000001"
    bp = {"kind": "torch", "equippable": {"slot": "off_hand", "alt_slots": ["light"]}}
    alts = get_equippable_alternatives(bp)
    assert "light" in alts


# ─── Heuristics ─────────────────────────────────────────────────────────


def test_equippable_heuristics():
    assert is_equippable({"kind": "weapon"}) is True
    assert is_equippable({"kind": "armor"}) is True
    assert is_equippable({"kind": "shield"}) is True
    assert is_equippable({"kind": "helm"}) is True
    assert is_equippable({"kind": "ring"}) is True
    assert is_equippable({"kind": "earring"}) is True
    assert is_equippable({"kind": "bracelet"}) is True
    assert is_equippable({"kind": "light"}) is True
    assert is_equippable({"kind": "consumable"}) is False
    assert is_equippable({"kind": "recipe"}) is False
    # via equippable.slot
    assert is_equippable({"equippable": {"slot": "back"}}) is True
    assert is_equippable({"equippable": {"slot": "invalid"}}) is False
    assert is_equippable({}) is False


def test_get_equippable_slot_kinds():
    """Mapeamento kind → slot default."""
    cases = {
        # HANDS
        "weapon": "main_hand",
        "shield": "off_hand",
        "tool": "main_hand",
        "torch": "off_hand",
        "lantern": "off_hand",
        # ARMOR
        "armor": "body",
        "helm": "head",
        "helmet": "head",
        "hood": "head",
        "gloves": "hands",
        "gauntlets": "hands",
        "boots": "feet",
        "cloak": "back",
        "cape": "back",
        "mask": "face",
        "belt": "waist",
        # ACCESSORY
        "ring": "finger_l",
        "earring": "ear_l",
        "necklace": "neck_1",
        "amulet": "neck_1",
        "pendant": "neck_1",
        "bracelet": "wrist_l",
        "cuff": "wrist_l",
        "nose_ring": "nose",
        # LIGHT
        "light": "light",
        "holy_lantern": "light",
    }
    for kind, expected in cases.items():
        blueprint = {"kind": kind}
        assert get_equippable_slot(blueprint) == expected, f"{kind} → esperado {expected}"


def test_slot_aliases_pt():
    """Aliases PT-BR resolvem para o slot canônico."""
    pairs = {
        # ARMOR
        "cabeça": "head", "elmo": "head", "capuz": "head",
        "rosto": "face", "máscara": "face",
        "ombros": "shoulder", "ombreiras": "shoulder",
        "costas": "back", "capa": "back", "manto": "back",
        "tronco": "body", "peitoral": "body", "gibão": "body",
        "braços": "arms", "braçadeiras": "arms",
        "mãos": "hands", "luvas": "hands", "manoplas": "hands",
        "cintura": "waist", "cinturão": "waist",
        "perneiras": "legs", "calças": "legs",
        "botas": "feet", "sapatos": "feet",
        # ACCESSORY
        "nariz": "nose", "piercing": "nose",
        "orelha": "ear_l", "orelha esquerda": "ear_l", "orelha direita": "ear_r",
        "brinco": "ear_l", "brinco direito": "ear_r",
        "pescoço": "neck_1", "pescoço 2": "neck_2",
        "colar": "neck_1", "amuleto": "neck_1", "pingente": "neck_1",
        "pulso": "wrist_l", "pulso direito": "wrist_r",
        "pulseira": "wrist_l", "bracelete": "wrist_l",
        "anel": "finger_l", "dedo": "finger_l", "dedo direito": "finger_r",
        # LIGHT
        "luz": "light", "lanterna": "light",
        # HANDS
        "mão": "main_hand", "arma": "main_hand", "espada": "main_hand",
        "mão secundária": "off_hand", "escudo": "off_hand", "tocha": "off_hand",
    }
    for alias, expected in pairs.items():
        bp = {}
        store = make_store()
        ok, _, slot = equip_with_blueprint(store, "PX", "VX", bp, target_slot=alias)
        assert slot == expected, f"alias {alias!r} → {slot!r}, esperado {expected!r}"


# ─── is_equipped / persistence ──────────────────────────────────────────


def test_is_equipped():
    store = make_store()
    eid = "P0000000001"
    equip_with_blueprint(store, eid, "W0000000001", {"kind": "weapon"})
    assert is_equipped(store, eid, "W0000000001") is True
    assert is_equipped(store, eid, "W0000000002") is False
    # com crafted_id
    equip_with_blueprint(store, eid, "W0000000002", {"kind": "weapon"}, crafted_id="CID-A")
    assert is_equipped(store, eid, "W0000000002", crafted_id="CID-A") is True
    assert is_equipped(store, eid, "W0000000002", crafted_id="CID-B") is False


def test_persistence_across_calls():
    store = make_store()
    eid = "P0000000001"
    equip_with_blueprint(store, eid, "W0000000001", {"kind": "weapon"})
    assert is_equipped(store, eid, "W0000000001")
    unequip(store, eid, "main_hand")
    assert not is_equipped(store, eid, "W0000000001")
    equip_with_blueprint(store, eid, "W0000000001", {"kind": "weapon"})
    assert is_equipped(store, eid, "W0000000001")


def test_equip_preserves_crafted_id():
    store = make_store()
    eid = "P0000000001"
    equip_with_blueprint(
        store, eid, "W0000000001",
        blueprint={"kind": "weapon"},
        crafted_id="CRAFT-123",
    )
    equipped = get_equipped(store, eid)
    assert equipped["main_hand"]["crafted_id"] == "CRAFT-123"


# ─── Formatting ─────────────────────────────────────────────────────────


def test_format_equipped_line_empty():
    store = make_store()
    eid = "P0000000001"
    assert format_equipped_line(store, eid) == ""


def test_format_equipped_line_with_items():
    store = make_store()
    eid = "P0000000001"

    class FakeLoader:
        def get(self, vnum):
            return {
                "W0000000001": {"name": {"pt": "Espada curta", "en": "Short sword"}},
                "A0000000001": {"name": {"pt": "Gibão", "en": "Jacket"}},
            }.get(vnum)

    equip_with_blueprint(store, eid, "W0000000001", {"kind": "weapon"})
    equip_with_blueprint(store, eid, "A0000000001", {"kind": "armor"})
    line = format_equipped_line(store, eid, object_loader=FakeLoader())
    assert "Mão principal" in line
    assert "Espada curta" in line
    assert "Tronco" in line
    assert "Gibão" in line


def test_get_equipped_summary_includes_empty_slots():
    store = make_store()
    eid = "P0000000001"
    equip_with_blueprint(store, eid, "W0000000001", {"kind": "weapon"})

    class FakeLoader:
        def get(self, vnum):
            return {"name": {"pt": "Espada"}} if vnum == "W0000000001" else None

    summary = get_equipped_summary(store, eid, object_loader=FakeLoader())
    # Summary deve ter todos os 22 slots
    assert len(summary) == 22
    filled = [r for r in summary if r["name"]]
    assert len(filled) == 1
    assert filled[0]["slot"] == "main_hand"
    assert filled[0]["name"] == "Espada"


# ─── Schema / canon ─────────────────────────────────────────────────────


def test_equip_with_explicit_eq_slot_string():
    """Aceita `equippable` como string simples ('main_hand')."""
    store = make_store()
    eid = "P0000000001"
    ok, _, slot = equip_with_blueprint(
        store, eid, "X0000000001",
        blueprint={"name": {"pt": "Anel"}, "equippable": "finger_l"},
    )
    assert ok
    assert slot == "finger_l"


def test_alt_slots_for_dual_kinds():
    """Cada tipo dual retorna os dois slots como alternativas."""
    cases = {
        "ring": ("finger_l", "finger_r"),
        "earring": ("ear_l", "ear_r"),
        "necklace": ("neck_1", "neck_2"),
        "amulet": ("neck_1", "neck_2"),
        "bracelet": ("wrist_l", "wrist_r"),
    }
    for kind, (s1, s2) in cases.items():
        bp = {"kind": kind}
        alts = get_equippable_alternatives(bp)
        assert s1 in alts, f"{kind} deveria ter {s1} em alts"
        assert s2 in alts, f"{kind} deveria ter {s2} em alts"


def test_weapon_can_off_hand_for_dual_wield():
    """Arma pode ir em off_hand (dual-wield). NÃO depende de two_handed hardcode."""
    store = make_store()
    eid = "P0000000001"
    bp = {"kind": "weapon"}  # sem flag two_handed
    alts = get_equippable_alternatives(bp)
    assert "off_hand" in alts


def test_shield_can_go_on_back():
    """Escudo grande (pavise) pode ir nas costas."""
    store = make_store()
    bp = {"kind": "shield"}
    alts = get_equippable_alternatives(bp)
    assert "back" in alts


# ─── 1H vs 2H: NÃO é hardcoded no equipamento ──────────────────────────


def test_one_vs_two_handed_is_not_in_equipment():
    """Equipment NÃO bloqueia off_hand baseado em flag two_handed.

    O motor de combate (Ares) é quem decide via STR vs weight.
    Aqui a única regra é: off_hand aceita qualquer item que o blueprint
    permita, independente de peso.
    """
    store = make_store()
    eid = "P0000000001"
    # Arma com two_handed=True ainda pode ser equipada (em main_hand).
    # Não há trava no equipment.py.
    bp = {"kind": "weapon", "two_handed": True}
    ok, _, slot = equip_with_blueprint(store, eid, "W0000000099", bp)
    assert ok and slot == "main_hand"
    # E a off_hand fica livre (outro item pode entrar).
    ok2, _, slot2 = equip_with_blueprint(store, eid, "S0000000001", {"kind": "shield"})
    assert ok2 and slot2 == "off_hand"


# ─── SLOT_PROPERTIES / dual_partner ─────────────────────────────────────


def test_dual_partner_lookup():
    """SLOT_PROPERTIES.get_dual_partner() cobre todos os pares."""
    pairs = {
        "finger_l": "finger_r", "finger_r": "finger_l",
        "ear_l": "ear_r", "ear_r": "ear_l",
        "neck_1": "neck_2", "neck_2": "neck_1",
        "wrist_l": "wrist_r", "wrist_r": "wrist_l",
    }
    for slot, expected_partner in pairs.items():
        assert get_dual_partner(slot) == expected_partner, f"{slot} → {expected_partner}"
    # Singletons retornam None
    for single in ("head", "body", "nose", "light", "main_hand", "off_hand"):
        assert get_dual_partner(single) is None, f"{single} deveria ser single"


def test_slot_categories():
    """SLOT_PROPERTIES agrupa os slots nas 4 categorias."""
    armor = {s for s, p in SLOT_PROPERTIES.items() if p.get("category") == "armor"}
    accessory = {s for s, p in SLOT_PROPERTIES.items() if p.get("category") == "accessory"}
    hand = {s for s, p in SLOT_PROPERTIES.items() if p.get("category") == "hand"}
    light = {s for s, p in SLOT_PROPERTIES.items() if p.get("category") == "light"}

    assert armor == {"head", "face", "shoulder", "back", "body", "arms", "hands", "waist", "legs", "feet"}
    assert accessory == {"nose", "ear_l", "ear_r", "neck_1", "neck_2", "wrist_l", "wrist_r", "finger_l", "finger_r"}
    assert hand == {"main_hand", "off_hand"}
    assert light == {"light"}


def test_all_22_slots_present():
    """Os 22 slots canônicos existem na ordem correta."""
    expected = {
        # ARMOR (10)
        "head", "face", "shoulder", "back", "body",
        "arms", "hands", "waist", "legs", "feet",
        # ACCESSORY (9)
        "nose", "ear_l", "ear_r",
        "neck_1", "neck_2",
        "wrist_l", "wrist_r",
        "finger_l", "finger_r",
        # LIGHT (1)
        "light",
        # HAND (2)
        "main_hand", "off_hand",
    }
    assert set(SLOTS) == expected
    assert len(SLOTS) == 22


def test_all_slot_labels_translated():
    for slot in SLOTS:
        assert slot in SLOT_LABELS_PT, f"sem label PT para {slot}"


def test_light_slot_does_not_consume_hand():
    """Propriedade `consumes_hand` do slot light é False."""
    assert SLOT_PROPERTIES["light"].get("consumes_hand") is False

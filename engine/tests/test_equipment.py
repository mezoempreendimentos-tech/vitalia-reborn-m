"""Equipment — skin system tests.

Cobre (v0.3 — 22 slots + inventory-aware):
- Inicialização idempotente
- Equip/unequip em slots canônicos (todos os 22)
- Auto-detecção de slot pelo blueprint (kind)
- Substituição de item no mesmo slot (vai pro inventário ou chão)
- Dual-slot auto-fall (finger/ear/neck/wrist)
- Light slot dedicado (não consome off_hand)
- Alvos PT-BR (novos aliases: nariz, orelha, pulso, pescoço 1/2, dedo, etc.)
- is_equippable + get_equippable_slot + get_dual_partner
- format_equipped_line / get_equipped_summary / format_equipment_block
- Round-trip com crafted_id
- INVENTORY-AWARE: equip REMOVE do inventário, unequip DEVOLVE
- Quando inventário cheio, item vai pro chão (ground_id)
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
    get_equipped_summary, format_equipped_line, format_equipment_block,
    equip_from_inventory, unequip_to_inventory,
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


# ─── Inventory-aware (v0.3) ─────────────────────────────────────────────


def _make_inventory(store, eid, items):
    """Helper: cria inventário do player e adiciona items.

    items: list[dict] com {vnum, is_stackable, qty}
    """
    from yggdrasil.inventory import Inventory
    Inventory.init(store, eid, body_slots=20, body_weight=200.0)
    for it in items:
        Inventory.add_item(
            store, eid,
            vnum=it["vnum"],
            qty=it.get("qty", 1),
            is_stackable=it.get("is_stackable", True),
            object_loader=it.get("loader"),
        )


def _inv_qty(store, eid, vnum):
    """Quantidade de um vnum específico no inventário."""
    from yggdrasil.inventory import Inventory
    inv = Inventory._inv(store, eid) or {}
    for entry in inv.get("items", []):
        if entry.get("vnum") == vnum:
            return int(entry.get("qty", 0))
    return 0


def test_equip_from_inventory_removes_item():
    """Equipar SAI o item do inventário (libera slot)."""
    store = make_store()
    eid = "P0000000001"
    _make_inventory(store, eid, [
        {"vnum": "W0000000001", "is_stackable": False, "qty": 1},
    ])
    assert _inv_qty(store, eid, "W0000000001") == 1
    ok, msg, slot = equip_from_inventory(
        store, eid, "W0000000001",
        blueprint={"kind": "weapon"},
        entry={"vnum": "W0000000001", "is_stackable": False, "qty": 1},
    )
    assert ok and slot == "main_hand"
    # Item saiu do inventário
    assert _inv_qty(store, eid, "W0000000001") == 0
    # Slot está preenchido
    equipped = get_equipped(store, eid)
    assert "main_hand" in equipped


def test_unequip_to_inventory_returns_item():
    """Desequipar DEVOLVE o item ao inventário."""
    store = make_store()
    eid = "P0000000001"
    _make_inventory(store, eid, [
        {"vnum": "W0000000001", "is_stackable": False, "qty": 1},
    ])
    # Equipa primeiro
    equip_from_inventory(
        store, eid, "W0000000001",
        blueprint={"kind": "weapon"},
        entry={"vnum": "W0000000001", "is_stackable": False, "qty": 1},
    )
    assert _inv_qty(store, eid, "W0000000001") == 0
    # Desequipa
    ok, msg, used_slot, prev_vnum = unequip_to_inventory(
        store, eid, target_slot="main_hand",
    )
    assert ok and used_slot == "main_hand" and prev_vnum == "W0000000001"
    # Item voltou ao inventário
    assert _inv_qty(store, eid, "W0000000001") == 1
    # Slot vazio
    assert "main_hand" not in get_equipped(store, eid)


def test_equip_replaces_previous_goes_back_to_inventory():
    """Equipar num slot ocupado → item anterior volta ao inventário."""
    store = make_store()
    eid = "P0000000001"
    _make_inventory(store, eid, [
        {"vnum": "W0000000001", "is_stackable": False, "qty": 1},
        {"vnum": "W0000000002", "is_stackable": False, "qty": 1},
    ])
    # Equipa primeira arma
    equip_from_inventory(
        store, eid, "W0000000001",
        blueprint={"kind": "weapon"},
        entry={"vnum": "W0000000001", "is_stackable": False, "qty": 1},
    )
    # Equipa segunda arma (mesmo slot, main_hand)
    ok, msg, slot = equip_from_inventory(
        store, eid, "W0000000002",
        blueprint={"kind": "weapon"},
        entry={"vnum": "W0000000002", "is_stackable": False, "qty": 1},
    )
    assert ok and slot == "main_hand"
    # W1 voltou ao inventário, W2 está equipado
    assert _inv_qty(store, eid, "W0000000001") == 1
    assert _inv_qty(store, eid, "W0000000002") == 0
    equipped = get_equipped(store, eid)
    assert equipped["main_hand"]["vnum"] == "W0000000002"


def test_unequip_to_ground_when_inventory_full():
    """Se inventário cheio no unequip, item vai pro chão (se ground_id dado)."""
    from yggdrasil.inventory import Inventory
    store = make_store()
    eid = "P0000000001"
    ground = "GROUND::R_TEST"
    # Inicializa o ground
    Inventory.init(store, ground, body_slots=100, body_weight=10000.0)
    # Player com 2 slots
    Inventory.init(store, eid, body_slots=2, body_weight=200.0)
    # Adiciona W1 (a arma) + X1, X2 (enche o inventário)
    Inventory.add_item(store, eid, "W0000000001", 1, is_stackable=False, object_loader=None)
    Inventory.add_item(store, eid, "X0000000001", 1, is_stackable=True, object_loader=None)
    Inventory.add_item(store, eid, "X0000000002", 1, is_stackable=True, object_loader=None)
    # Equipa W1 (sai do inventário, libera 1 slot)
    ok, _, _ = equip_from_inventory(
        store, eid, "W0000000001",
        blueprint={"kind": "weapon"},
        entry={"vnum": "W0000000001", "is_stackable": False, "qty": 1},
    )
    assert ok
    # Re-enche inventário com X3, X4
    Inventory.add_item(store, eid, "X0000000003", 1, is_stackable=True, object_loader=None)
    Inventory.add_item(store, eid, "X0000000004", 1, is_stackable=True, object_loader=None)
    # Inventário: X1, X2, X3, X4 (4 items, slots cheios de novo)
    # Desequipa W1 — não cabe → vai pro chão
    ok, msg, _, prev_vnum = unequip_to_inventory(
        store, eid, target_slot="main_hand", ground_id=ground,
    )
    assert ok
    assert "chão" in msg
    # Slot vazio
    assert "main_hand" not in get_equipped(store, eid)
    # Item está no chão
    inv_ground = Inventory._inv(store, ground) or {}
    vnums_ground = [e.get("vnum") for e in inv_ground.get("items", [])]
    assert "W0000000001" in vnums_ground


def test_equip_crafted_id_preserved():
    """Crafted_id é preservado quando item entra/sai do inventário."""
    store = make_store()
    eid = "P0000000001"
    # Cria item crafted manualmente (não usa Inventory.add_crafted_item completo)
    from yggdrasil.inventory import Inventory
    Inventory.init(store, eid, body_slots=20, body_weight=200.0)
    Inventory.add_crafted_item(
        store, eid, "CRAFT-001", "W0000000099", "Espada única", "",
        effects={}, qty=1, metadata={},
    )
    Inventory.add_item(store, eid, "W0000000099", 1, is_stackable=False, object_loader=None, crafted_id="CRAFT-001")

    ok, _, _ = equip_from_inventory(
        store, eid, "W0000000099",
        blueprint={"kind": "weapon"},
        entry={"vnum": "W0000000099", "is_stackable": False, "qty": 1, "crafted_id": "CRAFT-001"},
    )
    assert ok
    equipped = get_equipped(store, eid)
    assert equipped["main_hand"]["crafted_id"] == "CRAFT-001"

    ok2, _, _, prev = unequip_to_inventory(store, eid, target_slot="main_hand")
    assert ok2 and prev == "W0000000099"


def test_dual_slot_equip_frees_correctly():
    """Anel equipado em finger_l → finger_l preenchido, dedo sai do inventário."""
    store = make_store()
    eid = "P0000000001"
    _make_inventory(store, eid, [
        {"vnum": "R0000000001", "is_stackable": False, "qty": 1},
        {"vnum": "R0000000002", "is_stackable": False, "qty": 1},
    ])
    # 1º anel → finger_l
    equip_from_inventory(
        store, eid, "R0000000001",
        blueprint={"kind": "ring"},
        entry={"vnum": "R0000000001", "is_stackable": False, "qty": 1},
    )
    # 2º anel → finger_r (auto-fall)
    ok, _, slot = equip_from_inventory(
        store, eid, "R0000000002",
        blueprint={"kind": "ring"},
        entry={"vnum": "R0000000002", "is_stackable": False, "qty": 1},
    )
    assert ok and slot == "finger_r"
    equipped = get_equipped(store, eid)
    assert "finger_l" in equipped and "finger_r" in equipped
    # Ambos saíram do inventário
    assert _inv_qty(store, eid, "R0000000001") == 0
    assert _inv_qty(store, eid, "R0000000002") == 0


def test_format_equipment_block():
    """format_equipment_block produz output multi-linha."""
    store = make_store()
    eid = "P0000000001"

    class FakeLoader:
        def get(self, vnum):
            return {
                "W0000000001": {"name": {"pt": "Espada curta"}},
            }.get(vnum)

    equip_with_blueprint(store, eid, "W0000000001", {"kind": "weapon"})
    block = format_equipment_block(store, eid, object_loader=FakeLoader())
    assert "=== Equipamento ===" in block
    assert "Mão principal" in block
    assert "Espada curta" in block
    assert "1 slot(s) ocupado(s)" in block


def test_format_equipment_block_empty():
    """Com inventário vazio, mostra '(nada equipado)'."""
    store = make_store()
    eid = "P0000000001"
    block = format_equipment_block(store, eid)
    assert "(nada equipado)" in block
    assert "0 slot(s) ocupado(s)" in block

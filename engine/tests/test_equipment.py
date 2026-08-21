"""Equipment — skin system tests.

Cobre:
- Inicialização idempotente
- Equip/unequip em slots canônicos
- Auto-detecção de slot pelo blueprint (kind)
- Substituição de item no mesmo slot
- Alvos `all` e PT-BR (anel esquerdo → direito automático)
- is_equippable + get_equippable_slot
- format_equipped_line / get_equipped_summary
- Round-trip com crafted_id
- Remoção preserva inventário (item não some, só perde o vínculo)
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

# Bootstrap path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from yggdrasil.equipment import (  # noqa: E402
    SLOTS, SLOT_LABELS_PT, SLOT_ALIASES, KIND_DEFAULT_SLOT,
    equip, equip_with_blueprint, unequip, get_equipped,
    get_equipped_summary, format_equipped_line,
    get_equippable_slot, is_equippable, is_equipped,
)
from yggdrasil.tag_store import TagStore  # noqa: E402


def make_store() -> TagStore:
    return TagStore()


def make_entity(store: TagStore, eid: str = "P0000000001") -> None:
    pass  # só precisa existir no store


def test_init_creates_component():
    store = make_store()
    eid = "P0000000001"
    equipped = get_equipped(store, eid)
    assert equipped == {}
    # idempotente
    equipped2 = get_equipped(store, eid)
    assert equipped2 == {}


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
    assert slot == "ring_l"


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


def test_ring_auto_falls_to_right():
    store = make_store()
    eid = "P0000000001"
    equip_with_blueprint(store, eid, "R0000000001", {"kind": "ring"})
    # Já ocupa ring_l automaticamente; segundo ring vai pra ring_r
    equip_with_blueprint(store, eid, "R0000000002", {"kind": "ring"})
    equipped = get_equipped(store, eid)
    assert "ring_l" in equipped
    assert "ring_r" in equipped


def test_ring_target_slot_overrides():
    store = make_store()
    eid = "P0000000001"
    equip_with_blueprint(store, eid, "R0000000001", {"kind": "ring"}, target_slot="ring_r")
    equipped = get_equipped(store, eid)
    assert equipped["ring_r"]["vnum"] == "R0000000001"


def test_equippable_heuristics():
    assert is_equippable({"kind": "weapon"}) is True
    assert is_equippable({"kind": "armor"}) is True
    assert is_equippable({"kind": "shield"}) is True
    assert is_equippable({"kind": "helm"}) is True
    assert is_equippable({"kind": "ring"}) is True
    assert is_equippable({"kind": "consumable"}) is False
    assert is_equippable({"kind": "recipe"}) is False
    # via equippable.slot
    assert is_equippable({"equippable": {"slot": "back"}}) is True
    assert is_equippable({"equippable": {"slot": "invalid"}}) is False
    assert is_equippable({}) is False


def test_get_equippable_slot_kinds():
    cases = {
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
    }
    for kind, expected in cases.items():
        blueprint = {"kind": kind}
        assert get_equippable_slot(blueprint) == expected, f"{kind}"


def test_slot_aliases_pt():
    """Aliases PT-BR resolvem para o slot canônico."""
    pairs = {
        "cabeça": "head", "elmo": "head", "capuz": "head",
        "mão": "main_hand", "arma": "main_hand", "espada": "main_hand",
        "secundária": "off_hand", "escudo": "off_hand",
        "capa": "back", "tronco": "body", "peitoral": "body",
        "botas": "feet", "sapatos": "feet",
        "amuleto": "neck", "colar": "neck",
        "anel": "ring_l",
    }
    for alias, expected in pairs.items():
        # Reutiliza a lógica de resolução de alvo
        bp = {}
        target = alias
        ok, _, slot = equip_with_blueprint(store := make_store(), "PX", "VX", bp, target_slot=target)
        assert slot == expected, f"alias {alias!r} → {slot!r}, esperado {expected!r}"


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
    # Nova chamada deve ver o equipamento
    assert is_equipped(store, eid, "W0000000001")
    # Unequip e re-equip
    unequip(store, eid, "main_hand")
    assert not is_equipped(store, eid, "W0000000001")
    equip_with_blueprint(store, eid, "W0000000001", {"kind": "weapon"})
    assert is_equipped(store, eid, "W0000000001")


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
    # Summary deve ter todos os 15 slots (alguns com nome, outros vazios)
    assert len(summary) == len(SLOTS)
    filled = [r for r in summary if r["name"]]
    assert len(filled) == 1
    assert filled[0]["slot"] == "main_hand"
    assert filled[0]["name"] == "Espada"


def test_equip_with_explicit_eq_slot_string():
    """Aceita `equippable` como string simples ('main_hand')."""
    store = make_store()
    eid = "P0000000001"
    ok, _, slot = equip_with_blueprint(
        store, eid, "X0000000001",
        blueprint={"name": {"pt": "Anel"}, "equippable": "ring_l"},
    )
    assert ok
    assert slot == "ring_l"


def test_alt_slots_ring():
    store = make_store()
    eid = "P0000000001"
    # Anel com alt_slots explícito permite ir em ambos
    from yggdrasil.equipment import get_equippable_alternatives
    bp = {"kind": "ring", "equippable": {"slot": "ring_l", "alt_slots": ["ring_r"]}}
    alts = get_equippable_alternatives(bp)
    assert "ring_r" in alts


def test_two_handed_blocks_off_hand():
    store = make_store()
    eid = "P0000000001"
    # Arma de duas mãos NÃO pode ir na off_hand
    from yggdrasil.equipment import get_equippable_alternatives
    bp = {"kind": "weapon", "two_handed": True}
    alts = get_equippable_alternatives(bp)
    assert "off_hand" not in alts


def test_off_hand_for_light_weapon():
    store = make_store()
    eid = "P0000000001"
    from yggdrasil.equipment import get_equippable_alternatives
    bp = {"kind": "weapon", "two_handed": False}
    alts = get_equippable_alternatives(bp)
    # Arma leve (uma mão) pode ir na off_hand também
    assert "off_hand" in alts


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


def test_all_15_slots_present():
    """Os 15 slots canônicos existem."""
    expected = {"head", "face", "neck", "shoulder", "back", "body", "arms", "hands",
                "waist", "legs", "feet", "ring_l", "ring_r",
                "main_hand", "off_hand"}
    assert set(SLOTS) == expected


def test_all_slot_labels_translated():
    for slot in SLOTS:
        assert slot in SLOT_LABELS_PT, f"sem label PT para {slot}"

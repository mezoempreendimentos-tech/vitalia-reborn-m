"""Testes dedicados para Ares — combate, dano e mitigação.

Cobre:
- Constantes: DAMAGE_TYPES, PHYSICAL_DAMAGE_TYPES, ALL_STATES
- roll_dice: parser defensivo, modificadores, limites
- get_weapon / get_defense: com e sem componentes
- _as_fraction: aceita fração 0-1 ou percentagem 0-100
- get_effect_modifier: somatório de modificadores por stat
- mitigate_damage: armadura (só física), resistência (cap 80%),
  escudos (absorb_dice), penalidade de corrupção
- calculate_damage: round físico completo
- Cap de resistência imutável (não permite vulnerabilidade negativa)
"""
from __future__ import annotations

import unittest

from engines.ares.damage import (
    ALL_STATES,
    DAMAGE_TYPES,
    PHYSICAL_DAMAGE_TYPES,
    STATE_BLEEDING,
    STATE_PRONE,
    STATE_SILENCED,
    STATE_STUNNED,
    _as_fraction,
    calculate_damage,
    get_defense,
    get_effect_modifier,
    get_weapon,
    mitigate_damage,
    roll_dice,
)
from yggdrasil import component
from yggdrasil.component import Component


class _FakeTagStore:
    """TagStore mínimo para os testes de Ares."""

    def __init__(self) -> None:
        self._data: dict[tuple[str, str], str] = {}

    def set(self, entity_id: str, key: str, value) -> None:
        if value is None:
            return
        self._data[(entity_id, key)] = str(value)

    def get(self, entity_id: str, key: str, default: str = "") -> str:
        return self._data.get((entity_id, key), default)

    def has(self, entity_id: str, key: str) -> bool:
        return (entity_id, key) in self._data

    def get_keys(self, entity_id: str) -> list[str]:
        return [k for (e, k) in self._data.keys() if e == entity_id]


class AresConstantsTests(unittest.TestCase):
    def test_damage_types_contem_fisicos_e_elementais(self) -> None:
        for kind in ("blunt", "slash", "pierce"):
            self.assertIn(kind, DAMAGE_TYPES)
        for kind in ("fire", "ice", "lightning", "holy", "shadow", "true"):
            self.assertIn(kind, DAMAGE_TYPES)

    def test_physical_damage_types_subset(self) -> None:
        for kind in PHYSICAL_DAMAGE_TYPES:
            self.assertIn(kind, DAMAGE_TYPES)

    def test_states_canonicas(self) -> None:
        self.assertIn(STATE_STUNNED, ALL_STATES)
        self.assertIn(STATE_PRONE, ALL_STATES)
        self.assertIn(STATE_SILENCED, ALL_STATES)
        self.assertIn(STATE_BLEEDING, ALL_STATES)


class AresRollDiceTests(unittest.TestCase):
    def test_notation_basica(self) -> None:
        result = roll_dice("1d6")
        self.assertGreaterEqual(result, 1)
        self.assertLessEqual(result, 6)

    def test_notation_com_modificador(self) -> None:
        result = roll_dice("2d4+3")
        self.assertGreaterEqual(result, 5)  # 2 + 3
        self.assertLessEqual(result, 11)   # 8 + 3

    def test_notation_negativa(self) -> None:
        result = roll_dice("1d6-2")
        self.assertGreaterEqual(result, 1)  # max(1, ...) impede negativo

    def test_notation_invalida_retorna_1(self) -> None:
        self.assertEqual(roll_dice("abc"), 1)
        self.assertEqual(roll_dice(""), 1)
        self.assertEqual(roll_dice("0d6"), 1)

    def test_notation_com_espaco(self) -> None:
        result = roll_dice("1d6 + 2")
        self.assertGreaterEqual(result, 3)


class AresAsFractionTests(unittest.TestCase):
    def test_fracao_normal(self) -> None:
        self.assertEqual(_as_fraction(0.5), 0.5)
        self.assertEqual(_as_fraction(0.0), 0.0)
        self.assertEqual(_as_fraction(1.0), 1.0)

    def test_percentual_acima_de_1(self) -> None:
        # 50 → 0.5 (interpretado como 50%)
        self.assertEqual(_as_fraction(50), 0.5)
        self.assertEqual(_as_fraction(100), 1.0)
        self.assertEqual(_as_fraction(0), 0.0)

    def test_clamp_abaixo_zero(self) -> None:
        self.assertEqual(_as_fraction(-0.5), 0.0)
        self.assertEqual(_as_fraction(-50), 0.0)

    def test_clamp_acima_um(self) -> None:
        # Valores > 1 são interpretados como percentagem: 200 → 2.0 → clamp 1.0
        self.assertEqual(_as_fraction(200), 1.0)
        # 150 → 1.5 → clamp 1.0
        self.assertEqual(_as_fraction(150), 1.0)

    def test_invalido_retorna_zero(self) -> None:
        self.assertEqual(_as_fraction("abc"), 0.0)
        self.assertEqual(_as_fraction(None), 0.0)


class AresGetWeaponTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tags = _FakeTagStore()

    def test_sem_weapon_retorna_unarmed(self) -> None:
        w = get_weapon(self.tags, "X001")
        self.assertEqual(w["damage_dice"], "1d4")
        self.assertEqual(w["damage_type"], "blunt")

    def test_com_weapon_declarada(self) -> None:
        component.attach(
            self.tags, "X001",
            Component(name="Weapon", tags={"damage_dice": "2d6+1", "damage_type": "slash", "speed": 7}),
        )
        w = get_weapon(self.tags, "X001")
        self.assertEqual(w["damage_dice"], "2d6+1")
        self.assertEqual(w["damage_type"], "slash")
        self.assertEqual(w["speed"], 7)


class AresGetDefenseTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tags = _FakeTagStore()

    def test_sem_defense_retorna_zero(self) -> None:
        self.assertEqual(get_defense(self.tags, "X001"), 0)

    def test_com_armor_class(self) -> None:
        component.attach(
            self.tags, "X001",
            Component(name="Defense", tags={"armor_class": 12}),
        )
        self.assertEqual(get_defense(self.tags, "X001"), 12)


class AresMitigateTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tags = _FakeTagStore()

    def test_dano_zero(self) -> None:
        result = mitigate_damage(self.tags, "X001", 0, "blunt", apply_armor=True)
        self.assertEqual(result["amount"], 0)

    def test_armor_aplica_somente_em_fisico(self) -> None:
        component.attach(
            self.tags, "X001",
            Component(name="Defense", tags={"armor_class": 10}),
        )
        # Dano físico: armadura absorve
        phys = mitigate_damage(self.tags, "X001", 50, "blunt", apply_armor=True)
        self.assertEqual(phys["armor_absorbed"], 10)
        # Dano elemental: armadura ignorada via apply_armor=False
        # (a regra "só dano físico usa armadura" é responsabilidade do caller
        # via flag apply_armor=damage_type in PHYSICAL_DAMAGE_TYPES)
        elem = mitigate_damage(self.tags, "X001", 50, "fire", apply_armor=False)
        self.assertEqual(elem["armor_absorbed"], 0)

    def test_resistencia_cap_em_80_porcento(self) -> None:
        # Resistência absurda (>80%) deve capar. O componente Resistance
        # guarda cada damage_type como chave no nível raiz, em
        # percentagem inteira (0-100).
        component.attach(
            self.tags, "X001",
            Component(name="Resistance", tags={"all": 200}),
        )
        result = mitigate_damage(self.tags, "X001", 100, "fire", apply_armor=False)
        # Cap é 80% → 20 de dano passa
        self.assertEqual(result["amount"], 20)
        self.assertEqual(result["resistance_absorbed"], 80)

    def test_escudo_absorb_dice_consome_dano(self) -> None:
        # SpellEffect com shield
        self.tags.set("X001", "component.SpellEffect", json_dumps_list([
            {"stat": "shield", "absorb_dice": "5d4", "absorb_types": ["fire"]},
        ]))
        result = mitigate_damage(self.tags, "X001", 100, "fire", apply_armor=False)
        # Sem resistência, todo o dano (100) cai no shield. Shield rola 5d4
        # entre 5 e 20. amount = max(0, 100 - shield_absorbed)
        self.assertGreaterEqual(result["shield_absorbed"], 5)
        self.assertLessEqual(result["shield_absorbed"], 20)
        self.assertEqual(result["amount"], 100 - result["shield_absorbed"])

    def test_corruption_penalty_reduz_resistencia(self) -> None:
        # Resistencia 50% + corrupção 80 pontos → penalty 40% → 10% efetivo
        component.attach(
            self.tags, "X001",
            Component(name="Resistance", tags={"fire": 50}),
        )
        self.tags.set("X001", "component.AngraCorruption.amount", 80)
        result = mitigate_damage(self.tags, "X001", 100, "fire", apply_armor=False)
        # Resistência efetiva: 0.5 - 0.4 = 0.0999... (float precision) → 9 absorbido
        # → 91 de dano passa. O motor usa int() direto, sem round.
        self.assertEqual(result["amount"], 91)
        self.assertEqual(result["corruption_penalty_pct"], 40)

    def test_corruption_penalty_nao_cria_vulnerabilidade_negativa(self) -> None:
        # Resistencia 0% + corrupção alta → penalty clamped em 0
        component.attach(
            self.tags, "X001",
            Component(name="Resistance", tags={"fire": 0}),
        )
        self.tags.set("X001", "component.AngraCorruption.amount", 200)
        result = mitigate_damage(self.tags, "X001", 100, "fire", apply_armor=False)
        # Não aumenta dano além de 100
        self.assertEqual(result["amount"], 100)

    def test_apply_armor_false_ignora_defense(self) -> None:
        component.attach(
            self.tags, "X001",
            Component(name="Defense", tags={"armor_class": 100}),
        )
        result = mitigate_damage(self.tags, "X001", 50, "blunt", apply_armor=False)
        self.assertEqual(result["armor_absorbed"], 0)


def json_dumps_list(items: list) -> str:
    import json
    return json.dumps(items, ensure_ascii=False)


class AresCalculateDamageTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tags = _FakeTagStore()

    def test_round_sem_armor(self) -> None:
        # Atacante sem weapon → 1d4 desarmado
        # Defensor sem armor/resistance → 100% passa
        result = calculate_damage(self.tags, "X001", "X002")
        self.assertIn("raw", result)
        self.assertIn("amount", result)
        self.assertEqual(result["armor_absorbed"], 0)
        self.assertEqual(result["resistance_absorbed"], 0)
        # Dano raw: 1d4 (entre 1 e 4)
        self.assertGreaterEqual(result["raw"], 1)
        self.assertLessEqual(result["raw"], 4)

    def test_stunned_da_combat_bonus(self) -> None:
        self.tags.set("X002", f"component.States.{STATE_STUNNED}", "1")
        result = calculate_damage(self.tags, "X001", "X002")
        # Bônus de combat +2 (não afeta o dano final, apenas o hit)
        self.assertEqual(result["combat_bonus"], 2)

    def test_prone_da_combat_bonus_maior(self) -> None:
        self.tags.set("X002", f"component.States.{STATE_PRONE}", "1")
        result = calculate_damage(self.tags, "X001", "X002")
        self.assertEqual(result["combat_bonus"], 3)


class AresEffectModifierTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tags = _FakeTagStore()

    def test_sem_efeitos_retorna_zero(self) -> None:
        self.assertEqual(get_effect_modifier(self.tags, "X001", "hitroll"), 0)

    def test_soma_modificadores_por_stat(self) -> None:
        import json
        self.tags.set("X001", "component.SpellEffect", json.dumps([
            {"stat": "hitroll", "modifier": 3},
            {"stat": "hitroll", "modifier": 2},
            {"stat": "damage", "modifier": 100},  # outro stat, ignorado
        ]))
        self.assertEqual(get_effect_modifier(self.tags, "X001", "hitroll"), 5)

    def test_json_invalido_retorna_zero(self) -> None:
        self.tags.set("X001", "component.SpellEffect", "not json {")
        self.assertEqual(get_effect_modifier(self.tags, "X001", "hitroll"), 0)


if __name__ == "__main__":
    unittest.main()

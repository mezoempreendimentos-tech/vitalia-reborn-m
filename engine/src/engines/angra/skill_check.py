"""Skill check — d100 roll vs skill (com difficulty).

Resultado:
    "critical"  : d100 <= target*0.25   (super-crítico, +XP bônus)
    "success"   : d100 <= target        (normal)
    "narrow"    : d100 <= target+10     (apertado, +XP parcial)
    "fail"      : d100 > target+10      (falha)

DIFFICULTY (1-10):
    Define a "skill mínima" pra chance normal. Cada ponto de difficulty
    além de 1 custa 10 pontos de skill efetivo.
        difficulty=1, skill=0  → 95% de sucesso (quase sempre)
        difficulty=5, skill=0  → 60% de sucesso
        difficulty=5, skill=50 → 95% de sucesso
        difficulty=10, skill=0  → 11% de sucesso (precisa de skill)
        difficulty=10, skill=100 → 95% de sucesso

    O "target" efetivo (threshold pra success) é calculado como:
        target = clamp(skill + (10 - difficulty) * 10, 1, 85)

    Janela de 10% no narrow serve de "safety net" pra novatos progredirem.
"""
from __future__ import annotations

import random
from typing import Literal

SkillResult = Literal["critical", "success", "narrow", "fail"]


def skill_check(skill_level: int, difficulty: int = 1) -> tuple[SkillResult, int]:
    """Rola d100 e compara com skill (modulado por difficulty). Retorna (resultado, roll).

    Args:
        skill_level: 0-100.
        difficulty: 1 (trivial) a 10 (lendário). Default 1.

    Janela generosa pra narrow (target+10) — permite que novatos consigam progredir
    mesmo com skill baixa. Target capado em 85 pra que difficulty=1 ainda tenha
    ~5% de fail (não 100% de success).
    """
    difficulty = max(1, min(10, int(difficulty)))
    roll = random.randint(1, 100)
    # Cada ponto de difficulty além de 1 custa 10 de skill efetivo
    target = max(1, min(85, skill_level + (10 - difficulty) * 10))
    crit_threshold = max(1, target // 4)  # ~25% do target
    if roll <= crit_threshold:
        return "critical", roll
    if roll <= target:
        return "success", roll
    if roll <= min(100, target + 10):
        return "narrow", roll
    return "fail", roll

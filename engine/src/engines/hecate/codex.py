"""Codex — vocabulário mágico aprendido pelo player.

Modelo:
    known_verbs:    set[str]  — ex: {"cast", "evoke", "abjure", ...}
    known_elements: set[str]  — ex: {"ignis.t1", "aer.t1", ...} (tier-aware)
    known_adverbs:  set[str]  — ex: {"self", "target", "room"}
    known_fusions:  set[str]  — ex: {"cast.ignis.aer.target"} (full spell_key)

Persiste em `live/hecate/codex/<entity_id>.json`.

Slice 3 entrega:
    - CodexData (in-memory mutable)
    - load / save to disk
    - learn_verb / learn_element / learn_adverb / learn_fusion
    - need_catalyst(codex_type, target) → catalyst_vnum or None
    - consume_catalyst_from_inventory(caster_id, catalyst_vnum)
"""
from __future__ import annotations

import json
import logging
import os
import tempfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

log = logging.getLogger("yggdrasil.engines.hecate.codex")


@dataclass
class CodexData:
    """Estado do codex de um player (volátil; persiste via load/save)."""

    known_verbs: set[str] = field(default_factory=set)
    known_elements: set[str] = field(default_factory=set)
    known_adverbs: set[str] = field(default_factory=set)
    known_fusions: set[str] = field(default_factory=set)

    def to_dict(self) -> dict[str, list[str]]:
        return {
            "known_verbs": sorted(self.known_verbs),
            "known_elements": sorted(self.known_elements),
            "known_adverbs": sorted(self.known_adverbs),
            "known_fusions": sorted(self.known_fusions),
        }

    @classmethod
    def from_dict(cls, d: dict) -> "CodexData":
        return cls(
            known_verbs=set(d.get("known_verbs", [])),
            known_elements=set(d.get("known_elements", [])),
            known_adverbs=set(d.get("known_adverbs", [])),
            known_fusions=set(d.get("known_fusions", [])),
        )

    def is_known(self, codex_type: str, target: str) -> bool:
        """True se o codex já tem o item."""
        attr = f"known_{codex_type}s"
        if not hasattr(self, attr):
            return False
        return target in getattr(self, attr)


# Tipos de codex aceitos
CODEX_TYPES = ("verb", "element", "adverb", "fusion")


def codex_path(live_root: Path, entity_id: str) -> Path:
    """Path do codex persistido: <live_root>/hecate/codex/<eid>.json."""
    return live_root / "hecate" / "codex" / f"{entity_id}.json"


def load_codex(live_root: Path, entity_id: str) -> CodexData:
    """Carrega codex do disco. Se não existe, retorna CodexData vazio (v0.2 default)."""
    path = codex_path(live_root, entity_id)
    if not path.exists():
        return CodexData()
    try:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
        return CodexData.from_dict(data)
    except (OSError, json.JSONDecodeError) as e:
        log.warning("codex: falha ao carregar %s: %s", path, e)
        return CodexData()


def save_codex(live_root: Path, entity_id: str, codex: CodexData) -> None:
    """Salva codex no disco (atomic write). Cria dirs se necessário."""
    path = codex_path(live_root, entity_id)
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = codex.to_dict()
    # Atomic write: tmp + os.replace
    fd, tmp_path = tempfile.mkstemp(
        dir=str(path.parent), prefix=".codex_", suffix=".json.tmp",
    )
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(payload, f, ensure_ascii=False, indent=2)
        os.replace(tmp_path, path)
    except Exception:
        if os.path.exists(tmp_path):
            os.unlink(tmp_path)
        raise


# ---------- Learn API (pure functions, sem side effects) ----------

def need_catalyst(codex_type: str, target: str) -> str | None:
    """Retorna o vnum do catalisador necessário pra aprender `target`, ou None.

    Regras:
        verb: nenhum (free study)
        adverb: nenhum (free study)
        element t1: nenhum (free study)
        element t2/t3: catalisador t2/t3 (depende do tier)
        fusion: depende da fusão (slice 3 simplifica: sempre requer catalisador)
    """
    if codex_type == "verb" or codex_type == "adverb":
        return None
    if codex_type == "element":
        # target = "ignis.t2" → tier=2 → catalisador t2
        if ".t1" in target:
            return None
        if ".t2" in target:
            return _catalyst_vnum_for_element_t2(target)
        if ".t3" in target:
            return _catalyst_vnum_for_element_t3(target)
        return None
    if codex_type == "fusion":
        # Slice 3: fusion requer catalisador genérico (slice 4 vai por fusão específica)
        return "FUSION_CATALYST_GENERIC"
    return None


def _catalyst_vnum_for_element_t2(target: str) -> str:
    """Mapeia 'ignis.t2' → 'CATALYST_IGNIS_T2' (vnum simbólico).

    O vnum real (A...) é resolvido via o objeto `catalysts` registry.
    Aqui retornamos um symbolic ID; o engine converte pro vnum real.
    """
    elem = target.split(".")[0]  # "ignis.t2" → "ignis"
    return f"CATALYST_{elem.upper()}_T2"


def _catalyst_vnum_for_element_t3(target: str) -> str:
    elem = target.split(".")[0]
    return f"CATALYST_{elem.upper()}_T3"


def learn(
    codex: CodexData, codex_type: str, target: str,
) -> dict[str, Any]:
    """Aprende `target` no codex. Retorna {ok, reason, **params}.

    Idempotente: se já conhecido, retorna ok=True com reason="already_known".
    """
    if codex_type not in CODEX_TYPES:
        return {"ok": False, "reason": "invalid_codex_type", "type": codex_type}
    attr = f"known_{codex_type}s"
    if not hasattr(codex, attr):
        return {"ok": False, "reason": "invalid_codex_type", "type": codex_type}
    target_set = getattr(codex, attr)
    if target in target_set:
        return {"ok": True, "reason": "already_known", "codex_type": codex_type, "target": target}
    target_set.add(target)
    return {"ok": True, "reason": "learned", "codex_type": codex_type, "target": target}


def has_catalyst_in_inventory(
    inventory_items: list[dict],
    catalyst_vnum: str,
) -> bool:
    """True se `catalyst_vnum` está no inventário (items list).

    `inventory_items` é o resultado de `Inventory._inv(...)["items"]` parseado
    (lista de dicts com vnum, qty, container).
    """
    if catalyst_vnum == "FUSION_CATALYST_GENERIC":
        # Slice 3: fusões aceitam qualquer catalyst t2 (proxy)
        return any(
            (it.get("vnum", "").startswith("CATALYST_") and it.get("qty", 0) > 0)
            for it in inventory_items
        )
    for it in inventory_items:
        if it.get("vnum") == catalyst_vnum and int(it.get("qty", 0)) > 0:
            return True
    return False


def consume_catalyst(
    inventory_items: list[dict],
    catalyst_vnum: str,
) -> tuple[bool, list[dict]]:
    """Consome 1 unidade de `catalyst_vnum` do inventário. Retorna (ok, items_atualizado)."""
    new_items = []
    consumed = False
    for it in inventory_items:
        vnum = it.get("vnum", "")
        if (not consumed
            and (vnum == catalyst_vnum
                 or (catalyst_vnum == "FUSION_CATALYST_GENERIC" and vnum.startswith("CATALYST_")))):
            qty = int(it.get("qty", 0))
            if qty > 0:
                it = dict(it)
                it["qty"] = qty - 1
                consumed = True
        new_items.append(it)
    return consumed, new_items

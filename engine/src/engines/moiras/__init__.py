"""Moiras — quests declarativas e progresso dirigido por eventos.

Cada quest é um pequeno contrato: gatilho, alvo, recompensa, prazo,
pré-requisitos, política de reentrada. O motor reage a eventos
declarativos do mundo, acompanha o progresso por ator, expira
missões cujo prazo se esgota, marca como falhas as que perdem a
condição de vitória e emite telemetria para a UI.
"""
from __future__ import annotations

import json
import logging
from typing import Any

from shared.live_state import load_json, save_json

log = logging.getLogger("yggdrasil.engines.moiras")

# Catálogo canônico. A estrutura por quest é:
#   title:               rótulo legível
#   event:               evento cujo ``source`` é o ator e cuja ocorrência
#                        conta para o progresso
#   target:              contagem necessária para concluir
#   reward:              pontos creditados a Midas ao concluir
#   expires_after_ticks: limite opcional; após esse tick, a quest expira
#   fail_on:             evento que invalida a quest antes de concluir
#   prerequisites:       lista de quest_id que precisam estar concluídas
#   repeatable:          se True, o ator pode aceitar novamente após done
#   cooldown_ticks:      para quests repetíveis, ticks mínimos entre conclusões
QUESTS: dict[str, dict[str, Any]] = {
    "first_steps": {
        "title": "Primeiros passos",
        "event": "room_entered",
        "target": 3,
        "reward": 25,
        "repeatable": False,
    },
    "witness_of_steel": {
        "title": "Testemunha do aço",
        "event": "death",
        "target": 1,
        "reward": 40,
        "fail_on": "resurrection",
        "repeatable": False,
    },
    "hands_of_the_land": {
        "title": "Mãos da terra",
        "event": "gather_success",
        "target": 3,
        "reward": 30,
        "expires_after_ticks": 240,
        "repeatable": True,
        "cooldown_ticks": 60,
    },
}

# Limite duro de quests ativas por ator para evitar auto-carga.
MAX_ACTIVE_PER_ACTOR: int = 8


def _coerce_int(value: Any, default: int = 0) -> int:
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def _coerce_bool(value: Any, default: bool = False) -> bool:
    if isinstance(value, bool):
        return value
    if value in (1, "1", "true", "True"):
        return True
    if value in (0, "0", "false", "False"):
        return False
    return default


class Engine:
    """Motor de quests declarativas com ciclo completo."""

    name = "moiras"

    def __init__(self, config: dict[str, Any], bus: Any, tag_store: Any) -> None:
        self._bus, self._tag_store = bus, tag_store
        self._state: dict[str, dict[str, dict[str, Any]]] = load_json(
            "moiras/quests.json", {}
        )
        self.max_active: int = max(1, int(config.get("max_active", MAX_ACTIVE_PER_ACTOR)))
        custom_catalog = config.get("catalog")
        if isinstance(custom_catalog, dict):
            for qid, qdef in custom_catalog.items():
                if isinstance(qdef, dict):
                    QUESTS[str(qid)] = qdef

    # ------------------------------------------------------------------
    # API pública
    # ------------------------------------------------------------------

    def catalog(self) -> dict[str, dict[str, Any]]:
        """Devolve cópia rasa do catálogo para inspeção."""
        return {qid: dict(spec) for qid, spec in QUESTS.items()}

    def list_for(self, entity_id: str) -> dict[str, dict[str, Any]]:
        return self._state.get(entity_id, {})

    def accept(self, entity_id: str, quest_id: str) -> tuple[bool, str]:
        spec = QUESTS.get(quest_id)
        if spec is None:
            return False, "A trama não reconhece essa quest."
        quests = self._state.setdefault(entity_id, {})
        existing = quests.get(quest_id)
        if existing:
            if existing.get("done"):
                if not _coerce_bool(spec.get("repeatable", False)):
                    return False, "Essa linha do destino já foi concluída."
                cooldown = _coerce_int(spec.get("cooldown_ticks", 0))
                if cooldown > 0:
                    last_done = _coerce_int(existing.get("completed_at", 0))
                    now = _coerce_int(existing.get("current_tick", 0))
                    if last_done and (now - last_done) < cooldown:
                        return False, "A linha pede um intervalo antes de aceitar de novo."
            elif not existing.get("failed"):
                return False, "Essa linha do destino já foi aceita."
        # Pré-requisitos: todas precisam estar done no estado do ator
        for prereq in spec.get("prerequisites", []) or []:
            if not quests.get(prereq, {}).get("done"):
                return False, f"Falta primeiro cumprir '{prereq}'."
        # Cap de quests ativas (não-done e não-failed)
        active = sum(
            1
            for q in quests.values()
            if not q.get("done") and not q.get("failed")
        )
        if active >= self.max_active and not existing:
            return False, "Há destinos demais abertos para a sua conta."
        quests[quest_id] = {
            "progress": 0,
            "done": 0,
            "failed": 0,
            "accepted_at": _coerce_int((existing or {}).get("current_tick", 0)) or 0,
            "expires_at": self._compute_expiry(spec, existing),
            "completions": _coerce_int((existing or {}).get("completions", 0)),
        }
        self._save()
        return True, str(spec.get("title", quest_id))

    def abandon(self, entity_id: str, quest_id: str) -> tuple[bool, str]:
        quests = self._state.get(entity_id, {})
        if quest_id not in quests:
            return False, "Você não carrega esse destino."
        quest = quests[quest_id]
        if quest.get("done"):
            return False, "O destino já foi tecido — não pode ser abandonado."
        quests.pop(quest_id, None)
        self._save()
        return True, "Destino abandonado."

    def status(self, entity_id: str, quest_id: str) -> dict[str, Any]:
        return dict(self._state.get(entity_id, {}).get(quest_id, {}))

    # ------------------------------------------------------------------
    # Hooks do motor
    # ------------------------------------------------------------------

    async def on_start(self) -> None:
        return None

    async def on_tick(self, tick_number: int) -> None:
        expired_total = 0
        for entity_id, quests in self._state.items():
            for quest_id, quest in list(quests.items()):
                if quest.get("done") or quest.get("failed"):
                    continue
                expires_at = _coerce_int(quest.get("expires_at", 0))
                if not expires_at:
                    continue
                quest["current_tick"] = tick_number
                if tick_number >= expires_at:
                    quest["failed"] = 1
                    quest["fail_reason"] = "expired"
                    expired_total += 1
                    await self._bus.emit({
                        "type": "quest_expired",
                        "source": self.name,
                        "target": entity_id,
                        "tick": tick_number,
                        "timestamp": "",
                        "priority": "low",
                        "payload": {
                            "quest_id": quest_id,
                            "title": str(QUESTS.get(quest_id, {}).get("title", quest_id)),
                        },
                    })
        if expired_total:
            self._save()
            log.debug("moiras: %d quest(s) expiraram neste tick", expired_total)

    async def on_event(self, event: dict) -> None:
        if not isinstance(event, dict):
            return
        event_type = str(event.get("type", ""))
        if not event_type:
            return
        # Cada ator pode ter a quest afetada por este evento.
        for actor in self._actors_for_event(event):
            await self._advance_actor(actor, event, event_type)
        # Falha: ``fail_on`` declarado na spec casa com o evento corrente.
        for actor, quest_id in self._actors_with_failing_quest(event):
            await self._fail_quest(actor, quest_id, event, reason=str(event_type))

    async def on_stop(self) -> None:
        self._save()

    # ------------------------------------------------------------------
    # Internos
    # ------------------------------------------------------------------

    def _actors_for_event(self, event: dict) -> list[str]:
        actor = str(event.get("source", ""))
        return [actor] if actor.startswith("P") else []

    def _actors_with_failing_quest(
        self, event: dict
    ) -> list[tuple[str, str]]:
        event_type = str(event.get("type", ""))
        actor = str(event.get("source", ""))
        if not actor.startswith("P"):
            return []
        actor_quests = self._state.get(actor, {})
        hits: list[tuple[str, str]] = []
        for quest_id, quest in actor_quests.items():
            if quest.get("done") or quest.get("failed"):
                continue
            spec = QUESTS.get(quest_id, {})
            if spec.get("fail_on") == event_type:
                hits.append((actor, quest_id))
        return hits

    async def _advance_actor(
        self, actor: str, event: dict, event_type: str
    ) -> None:
        quests = self._state.get(actor, {})
        completed: list[dict[str, Any]] = []
        for quest_id, quest in list(quests.items()):
            spec = QUESTS.get(quest_id)
            if spec is None or quest.get("done") or quest.get("failed"):
                continue
            if spec.get("event") != event_type:
                continue
            quest["progress"] = min(
                _coerce_int(spec.get("target", 1)),
                _coerce_int(quest.get("progress", 0)) + 1,
            )
            if quest["progress"] >= _coerce_int(spec.get("target", 1)):
                quest["done"] = 1
                quest["completed_at"] = _coerce_int(event.get("tick", 0))
                quest["completions"] = _coerce_int(quest.get("completions", 0)) + 1
                completed.append({
                    "quest_id": quest_id,
                    "reward": _coerce_int(spec.get("reward", 0)),
                    "title": str(spec.get("title", quest_id)),
                    "completions": quest["completions"],
                })
        if completed:
            self._save()
            for c in completed:
                await self._bus.emit({
                    "type": "quest_completed",
                    "source": actor,
                    "target": c["quest_id"],
                    "tick": _coerce_int(event.get("tick", 0)),
                    "timestamp": str(event.get("timestamp", "")),
                    "priority": "normal",
                    "payload": {
                        "reward": c["reward"],
                        "title": c["title"],
                        "completions": c["completions"],
                    },
                })
        else:
            self._save()

    async def _fail_quest(
        self, actor: str, quest_id: str, event: dict, reason: str
    ) -> None:
        quest = self._state.get(actor, {}).get(quest_id)
        if quest is None or quest.get("done") or quest.get("failed"):
            return
        quest["failed"] = 1
        quest["fail_reason"] = reason
        self._save()
        await self._bus.emit({
            "type": "quest_failed",
            "source": self.name,
            "target": actor,
            "tick": _coerce_int(event.get("tick", 0)),
            "timestamp": str(event.get("timestamp", "")),
            "priority": "low",
            "payload": {
                "quest_id": quest_id,
                "reason": reason,
                "title": str(QUESTS.get(quest_id, {}).get("title", quest_id)),
            },
        })

    def _compute_expiry(
        self, spec: dict[str, Any], existing: dict[str, Any] | None
    ) -> int:
        window = _coerce_int(spec.get("expires_after_ticks", 0))
        if not window:
            return 0
        anchor = _coerce_int((existing or {}).get("current_tick", 0)) or 0
        if not anchor:
            anchor = _coerce_int((existing or {}).get("completed_at", 0))
        return anchor + window

    def _save(self) -> None:
        save_json("moiras/quests.json", self._state)

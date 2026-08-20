"""Kali — mutações, efeitos temporários e suas expirações.

O motor registra mutações como pequenas fichas declarativas persistidas
no componente ``Mutation``. Cada ficha carrega nome, fonte (evento que
a originou), intensidade, instante de aplicação e expiração. Múltiplas
mutações convivem em uma única entidade e expiram individualmente.

A tabela canônica ``MUTATION_SOURCES`` associa ``event_type`` a uma
função que produz a lista de mutações a aplicar. Engines consumidores
(Angra, Hécate, Moiras, Izanami, Citadel, Interactions) só precisam
emitir o evento com o payload declarativo; Kali decide o que fixa e
por quanto tempo.
"""
from __future__ import annotations

import json
import logging
from typing import Any, Callable

from yggdrasil import component
from yggdrasil.component import Component

log = logging.getLogger("yggdrasil.engines.kali")

# Nome canônico do componente de mutações. As fichas são serializadas
# em uma única tag para reduzir fan-out no TagStore e simplificar
# ``describe``.
COMPONENT_NAME: str = "Mutation"
SNAPSHOT_KEY: str = "snapshot"
LEGACY_NAME_KEY: str = "name"
LEGACY_EXPIRES_KEY: str = "expires_at"

# Política de empilhamento entre mutações de mesmo nome.
# - ``replace``: cancela a anterior e aplica a nova
# - ``stack``: permite múltiplas (soma intensidade)
# - ``refresh``: mantém a anterior com o maior ``expires_at``
STACKING_DEFAULT: str = "replace"

# Limite duro de mutações simultâneas por entidade para impedir abuso
# de fontes como biomas contaminados.
MAX_MUTATIONS_PER_ENTITY: int = 16


def _coerce_int(value: Any, default: int = 0) -> int:
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def _now_tick(event: dict) -> int:
    return _coerce_int(event.get("tick", 0), 0)


def _duration_from_event(event: dict, default: int = 60) -> int:
    payload = event.get("payload", {}) if isinstance(event.get("payload"), dict) else {}
    return max(1, _coerce_int(payload.get("mutation_duration", default), default))


def _intensity_from_event(event: dict, default: int = 1) -> int:
    payload = event.get("payload", {}) if isinstance(event.get("payload"), dict) else {}
    return max(1, min(5, _coerce_int(payload.get("mutation_intensity", default), default)))


def _mutation_name(payload: dict, fallback: str) -> str:
    return str(payload.get("mutation", payload.get("name", fallback)))


def _spell_cast_mutation(event: dict) -> list[dict[str, Any]]:
    payload = event.get("payload", {}) if isinstance(event.get("payload"), dict) else {}
    if not isinstance(payload, dict):
        return []
    if "mutation" not in payload and "mutation_apply" not in payload:
        return []
    target = str(payload.get("target") or event.get("target", ""))
    if not target:
        return []
    return [
        {
            "name": _mutation_name(payload, "magical_residue"),
            "source": "spell_cast",
            "source_id": str(event.get("source", "")),
            "intensity": _intensity_from_event(event, 2),
            "applied_at": _now_tick(event),
            "expires_at": _now_tick(event) + _duration_from_event(event, 120),
            "target": target,
        },
    ]


def _gather_mutation(event: dict) -> list[dict[str, Any]]:
    payload = event.get("payload", {}) if isinstance(event.get("payload"), dict) else {}
    if not isinstance(payload, dict):
        return []
    biome = str(payload.get("biome", ""))
    if not biome:
        return []
    effect = str(payload.get("mutates_on_gather", ""))
    if not effect:
        return []
    return [
        {
            "name": effect,
            "source": "gather_success",
            "source_id": str(event.get("source", "")),
            "intensity": _intensity_from_event(event, 1),
            "applied_at": _now_tick(event),
            "expires_at": _now_tick(event) + _duration_from_event(event, 30),
            "biome": biome,
        },
    ]


def _item_used_mutation(event: dict) -> list[dict[str, Any]]:
    payload = event.get("payload", {}) if isinstance(event.get("payload"), dict) else {}
    if not isinstance(payload, dict):
        return []
    flag = str(payload.get("item_flag", "")).lower()
    if flag not in {"cursed", "blessed"}:
        return []
    polarity = 1 if flag == "cursed" else 0
    return [
        {
            "name": f"item_{flag}",
            "source": "item_used",
            "source_id": str(event.get("source", "")),
            "intensity": _intensity_from_event(event, 2 if flag == "cursed" else 1),
            "applied_at": _now_tick(event),
            "expires_at": _now_tick(event) + _duration_from_event(event, 60),
            "polarity": polarity,
            "item_vnum": str(payload.get("item_vnum", "")),
        },
    ]


def _death_mutation(event: dict) -> list[dict[str, Any]]:
    """Aplica um resíduo espiritual curto a quem morreu (não ao assassino)."""
    actor = str(event.get("source", ""))
    if not actor:
        return []
    return [
        {
            "name": "spirit_residue",
            "source": "death",
            "source_id": actor,
            "intensity": _intensity_from_event(event, 1),
            "applied_at": _now_tick(event),
            "expires_at": _now_tick(event) + _duration_from_event(event, 20),
        },
    ]


def _citadel_mutation(event: dict) -> list[dict[str, Any]]:
    payload = event.get("payload", {}) if isinstance(event.get("payload"), dict) else {}
    if not isinstance(payload, dict):
        return []
    blessing = str(payload.get("blessing", ""))
    if not blessing:
        return []
    return [
        {
            "name": f"citadel_{blessing}",
            "source": "citadel_project_completed",
            "source_id": str(event.get("source", "")),
            "intensity": _intensity_from_event(event, 1),
            "applied_at": _now_tick(event),
            "expires_at": _now_tick(event) + _duration_from_event(event, 240),
        },
    ]


# Catálogo declarativo de fontes. Cada chave é um ``event_type``; o valor
# é a função que converte o evento em uma lista de mutações a aplicar.
MUTATION_SOURCES: dict[str, Callable[[dict], list[dict[str, Any]]]] = {
    "spell_cast": _spell_cast_mutation,
    "gather_success": _gather_mutation,
    "item_used": _item_used_mutation,
    "death": _death_mutation,
    "citadel_project_completed": _citadel_mutation,
}


class Engine:
    """Motor de mutações declarativas."""

    name = "kali"

    def __init__(self, config: dict[str, Any], bus: Any, tag_store: Any) -> None:
        self._bus, self._tag_store = bus, tag_store
        self.stacking: str = str(config.get("stacking", STACKING_DEFAULT))
        self.max_mutations: int = max(
            1, int(config.get("max_mutations", MAX_MUTATIONS_PER_ENTITY))
        )
        custom_sources = config.get("sources")
        if isinstance(custom_sources, dict):
            for event_type, callable_path in custom_sources.items():
                if callable(callable_path):
                    MUTATION_SOURCES[str(event_type)] = callable_path

    # ------------------------------------------------------------------
    # API pública
    # ------------------------------------------------------------------

    def apply(self, entity_id: str, mutation: str, expires_at_tick: int) -> None:
        """Compat: aplica uma mutação simples preservando a API legada."""
        new = {
            "name": str(mutation)[:48],
            "source": "direct",
            "source_id": "",
            "intensity": 1,
            "applied_at": 0,
            "expires_at": max(0, int(expires_at_tick)),
        }
        self._upsert_mutations(entity_id, [new])

    def describe(self, entity_id: str) -> dict[str, Any]:
        """Compat: devolve a primeira mutação (legado) ou vazio."""
        snapshot = self._load_snapshot(entity_id)
        if not snapshot:
            return {}
        first = snapshot[0]
        return {"name": first.get("name", ""), "expires_at": first.get("expires_at", 0)}

    def list_mutations(self, entity_id: str) -> list[dict[str, Any]]:
        """API nova: devolve a lista viva de mutações ativas."""
        return list(self._load_snapshot(entity_id))

    def clear(self, entity_id: str) -> int:
        """Remove todas as mutações da entidade. Devolve quantas removeu."""
        snapshot = self._load_snapshot(entity_id)
        component.detach(self._tag_store, entity_id, COMPONENT_NAME)
        return len(snapshot)

    # ------------------------------------------------------------------
    # Hooks do motor
    # ------------------------------------------------------------------

    async def on_start(self) -> None:
        return None

    async def on_tick(self, tick_number: int) -> None:
        expired_total = 0
        for entity_id in self._tag_store.entities():
            snapshot = self._load_snapshot(entity_id)
            if not snapshot:
                continue
            survivors: list[dict[str, Any]] = []
            expired: list[dict[str, Any]] = []
            for mut in snapshot:
                if int(mut.get("expires_at", 0)) and tick_number >= int(mut.get("expires_at", 0)):
                    expired.append(mut)
                else:
                    survivors.append(mut)
            if expired:
                expired_total += len(expired)
                if survivors:
                    self._write_snapshot(entity_id, survivors)
                else:
                    component.detach(self._tag_store, entity_id, COMPONENT_NAME)
                for mut in expired:
                    await self._bus.emit({
                        "type": "mutation_expired",
                        "source": self.name,
                        "target": entity_id,
                        "tick": tick_number,
                        "timestamp": "",
                        "priority": "low",
                        "payload": {
                            "name": str(mut.get("name", "")),
                            "source": str(mut.get("source", "")),
                        },
                    })
        if expired_total:
            log.debug("kali: %d mutação(ões) expiraram neste tick", expired_total)

    async def on_event(self, event: dict) -> None:
        if not isinstance(event, dict):
            return
        event_type = str(event.get("type", ""))
        source = MUTATION_SOURCES.get(event_type)
        if source is None:
            return
        candidates = source(event) or []
        if not candidates:
            return
        actor = str(event.get("source", ""))
        # Em ``death`` a vítima é o ``target`` do evento; nos demais a
        # entidade a afetar é a ``source`` (quem agiu).
        if event_type == "death":
            victim = str(event.get("target", ""))
            for mut in candidates:
                if not victim:
                    continue
                self._upsert_mutations(victim, [mut])
                await self._emit_applied(victim, mut, event)
            return
        if not actor:
            return
        for mut in candidates:
            self._upsert_mutations(actor, [mut])
            await self._emit_applied(actor, mut, event)

    async def on_stop(self) -> None:
        return None

    # ------------------------------------------------------------------
    # Internos
    # ------------------------------------------------------------------

    def _load_snapshot(self, entity_id: str) -> list[dict[str, Any]]:
        comp = component.get(self._tag_store, entity_id, COMPONENT_NAME)
        if comp is None:
            return []
        raw = comp.tags.get(SNAPSHOT_KEY, "")
        if not raw:
            # Compat: dados legados com ``name`` + ``expires_at`` na raiz.
            legacy_name = comp.tags.get(LEGACY_NAME_KEY)
            legacy_expires = comp.tags.get(LEGACY_EXPIRES_KEY)
            if legacy_name:
                return [
                    {
                        "name": str(legacy_name),
                        "source": "legacy",
                        "source_id": "",
                        "intensity": 1,
                        "applied_at": 0,
                        "expires_at": int(legacy_expires or 0),
                    },
                ]
            return []
        try:
            decoded = json.loads(raw) if isinstance(raw, str) else raw
        except (TypeError, ValueError):
            return []
        if not isinstance(decoded, list):
            return []
        return [m for m in decoded if isinstance(m, dict)]

    def _write_snapshot(self, entity_id: str, snapshot: list[dict[str, Any]]) -> None:
        if not snapshot:
            component.detach(self._tag_store, entity_id, COMPONENT_NAME)
            return
        component.attach(
            self._tag_store,
            entity_id,
            Component(
                name=COMPONENT_NAME,
                tags={SNAPSHOT_KEY: json.dumps(snapshot, ensure_ascii=False, sort_keys=True)},
            ),
        )

    def _upsert_mutations(
        self, entity_id: str, candidates: list[dict[str, Any]]
    ) -> list[dict[str, Any]]:
        current = self._load_snapshot(entity_id)
        applied: list[dict[str, Any]] = []
        for new in candidates:
            if len(current) >= self.max_mutations and not any(
                m.get("name") == new.get("name") for m in current
            ):
                # Cap atingido: ignora adições de novos nomes, mas ainda
                # permite REFRESH/STACK de mutações já presentes.
                continue
            merged = self._merge(current, new)
            if merged is not None and merged not in current:
                # Remove versões antigas com mesmo nome antes de reinserir
                current = [m for m in current if m.get("name") != new.get("name")]
                current.append(merged)
                applied.append(merged)
        self._write_snapshot(entity_id, current)
        return applied

    def _merge(
        self, current: list[dict[str, Any]], new: dict[str, Any]
    ) -> dict[str, Any] | None:
        """Aplica a política de empilhamento sobre o conjunto atual."""
        same_name = [m for m in current if m.get("name") == new.get("name")]
        if not same_name:
            return new
        if self.stacking == "stack":
            # Stack: acumula intensidade e mantém a maior expiração.
            base = dict(same_name[0])
            base["intensity"] = int(base.get("intensity", 1)) + int(new.get("intensity", 1))
            base["expires_at"] = max(
                int(base.get("expires_at", 0)),
                int(new.get("expires_at", 0)),
            )
            base["source"] = new.get("source", base.get("source", ""))
            return base
        if self.stacking == "refresh":
            base = dict(new)
            base["expires_at"] = max(
                int(same_name[0].get("expires_at", 0)),
                int(new.get("expires_at", 0)),
            )
            return base
        # replace (default)
        return new

    async def _emit_applied(
        self, entity_id: str, mut: dict[str, Any], event: dict
    ) -> None:
        await self._bus.emit({
            "type": "mutation_applied",
            "source": self.name,
            "target": entity_id,
            "tick": _now_tick(event),
            "timestamp": str(event.get("timestamp", "")),
            "priority": "low",
            "payload": {
                "name": str(mut.get("name", "")),
                "source": str(mut.get("source", "")),
                "intensity": int(mut.get("intensity", 1)),
                "expires_at": int(mut.get("expires_at", 0)),
            },
        })

"""Týr — reputação reativa e vínculo inicial com facções do mundo.

Týr é o árbitro da honra e da dívida. A reputação não é decorativa: cada
ação relevante do mundo é mapeada, de forma declarativa, em um delta de
pontos por facção. Limites anti-farm impedem que farming ou PK capturem
a curva inteira de reputação em uma única sessão.

A tabela canônica vive em ``REPUTATION_RULES`` e pode ser ampliada via
``config["rules"]`` sem reinvenção do motor.
"""
from __future__ import annotations

import logging
from typing import Any

from shared.live_state import load_json, save_json

log = logging.getLogger("yggdrasil.engines.tyr")

# Facções canônicas de Aethernus. O conjunto é estritamente declarativo:
# toda lógica downstream consulta esta tupla.
FACTIONS: tuple[str, ...] = ("dawnwardens", "saltbound", "whispered")

# Facções inimigas: ataca um alvo aliado a X custa reputação em X.
# Por simetria, derramar sangue de inimigo de X rende reputação em X.
# A lista é estanque por design: cada par se traduz em uma aresta do
# grafo político, sem aliases implícitos.
ENEMY_FACTIONS: dict[str, tuple[str, ...]] = {
    "dawnwardens": ("whispered",),
    "saltbound": ("whispered",),
    "whispered": ("dawnwardens", "saltbound"),
}

# Cada regra associa um ``event_type`` a uma função que recebe o evento
# resolvido e devolve um dicionário ``{facção: delta}`` (ou vazio).
# As funções são puras e nunca emitem; quem emite é o motor.
REPUTATION_RULES: dict[str, list[dict[str, Any]]] = {
    "attack": [
        {
            "name": "friendly_fire",
            "delta": -15,
            "applies": "ally_of_faction",
        },
    ],
    "death": [
        {
            "name": "died_in_protected_zone",
            "delta": -5,
            "applies": "zone_owner",
        },
    ],
    "room_entered": [
        {
            "name": "entered_territory",
            "delta": 1,
            "applies": "zone_owner",
        },
    ],
    "gather_success": [
        {
            "name": "harvest_in_territory",
            "delta": 2,
            "applies": "zone_owner",
        },
    ],
    "citadel_project_completed": [
        {
            "name": "contributed_to_citadel",
            "delta": 8,
            "applies": "citadel_faction",
        },
    ],
}

# Limites diários por (entidade, facção) impedem que um jogador esgote a
# curva em poucas horas. O cap global existe como segunda barreira para
# impedir que o farming de várias facções simultaneamente infle o placar.
DAILY_CAP_PER_FACTION: int = 50
DAILY_CAP_GLOBAL: int = 200


def _zone_owner_for_room(room: str | None) -> str | None:
    """Resolve a facção ``dona`` da sala a partir do VNUM.

    A convenção adotada é: os quatro primeiros dígitos depois do ``R``
    (``continent/region/zone/district``) identificam o distrito. A
    correspondência com facção é determinística e declarada.
    """
    if not room or not room.startswith("R") or len(room) < 5:
        return None
    district = room[3:5]
    mapping = {
        "01": "dawnwardens",  # Cidadela do Dique / muralha
        "02": "saltbound",    # Mercado / docas / ofícios
        "03": "whispered",    # Calabouços / becos
    }
    return mapping.get(district)


def _ally_of_faction_from_event(event: dict, faction: str) -> bool:
    """Verifica se o alvo atacado é aliado de uma facção específica."""
    payload = event.get("payload", {}) if isinstance(event.get("payload"), dict) else {}
    target_tags = payload.get("target_tags", {}) if isinstance(payload, dict) else {}
    if not isinstance(target_tags, dict):
        return False
    return bool(target_tags.get(f"{faction}_ally"))


class Engine:
    name = "tyr"

    def __init__(self, config: dict[str, Any], bus: Any, tag_store: Any) -> None:
        self._bus, self._tag_store = bus, tag_store
        self._ledger: dict[str, dict[str, int]] = load_json("tyr/reputation.json", {})
        # Ledger paralelo registra o total de pontos concedidos por dia
        # corrente; a chave é (entidade, dia-do-ano). Permite cap anti-farm
        # sem precisar persistir histórico.
        self._deltas: dict[str, dict[str, dict[str, int]]] = load_json(
            "tyr/daily_deltas.json", {}
        )
        # As regras podem ser ampliadas via config["rules"], mesclando com
        # o catálogo canônico de forma não destrutiva.
        custom_rules = config.get("rules")
        if isinstance(custom_rules, dict):
            for event_type, extra in custom_rules.items():
                if not isinstance(extra, list):
                    continue
                bucket = REPUTATION_RULES.setdefault(str(event_type), [])
                bucket.extend(extra)
        # Caps também podem ser ajustados pelo host sem fork.
        self.daily_cap_per_faction: int = max(
            0, int(config.get("daily_cap_per_faction", DAILY_CAP_PER_FACTION))
        )
        self.daily_cap_global: int = max(
            0, int(config.get("daily_cap_global", DAILY_CAP_GLOBAL))
        )

    # ------------------------------------------------------------------
    # API pública — consulta e mutação explícita
    # ------------------------------------------------------------------

    def standings(self, entity_id: str) -> dict[str, int]:
        if entity_id not in self._ledger:
            self._ledger[entity_id] = {faction: 0 for faction in FACTIONS}
            self._save()
        return dict(self._ledger[entity_id])

    def pledge(self, entity_id: str, faction: str) -> tuple[bool, str]:
        faction = faction.lower()
        if faction not in FACTIONS:
            return False, "Facção desconhecida."
        standings = self.standings(entity_id)
        standings[faction] += 10
        self._ledger[entity_id] = standings
        self._save()
        return True, faction

    # ------------------------------------------------------------------
    # Hooks do motor
    # ------------------------------------------------------------------

    async def on_start(self) -> None:
        return None

    async def on_tick(self, tick_number: int) -> None:
        # Nenhum trabalho periódico: o motor é puramente reativo. O cap
        # diário é avaliado sob demanda, por evento, o que mantém o
        # on_tick honesto.
        return None

    async def on_event(self, event: dict) -> None:
        if not isinstance(event, dict):
            return
        event_type = str(event.get("type", ""))
        rules = REPUTATION_RULES.get(event_type)
        if not rules:
            return
        actor = str(event.get("source", ""))
        if not actor:
            return
        day_key = str(event.get("timestamp", "")).split("T", 1)[0] or "unknown"
        per_faction, total = self._current_deltas(actor, day_key)
        changed: dict[str, int] = {}
        for rule in rules:
            delta = self._resolve_delta(event, rule)
            if not delta:
                continue
            for faction, points in delta.items():
                if points == 0:
                    continue
                applied, capped = self._apply_with_cap(
                    actor, faction, int(points), per_faction, total,
                )
                if applied:
                    changed[faction] = changed.get(faction, 0) + applied
                if capped and applied == 0:
                    log.info(
                        "tyr: cap diário de reputação atingido para %s/%s",
                        actor, faction,
                    )
        if changed:
            self._deltas[actor] = self._deltas.get(actor, {})
            self._deltas[actor][day_key] = {
                faction: per_faction.get(faction, 0)
                for faction in FACTIONS
            }
            self._deltas[actor][day_key]["__total__"] = total
            self._save()
            await self._emit_change(actor, event, changed)

    async def on_stop(self) -> None:
        self._save()

    # ------------------------------------------------------------------
    # Internos
    # ------------------------------------------------------------------

    def _current_deltas(
        self, actor: str, day_key: str
    ) -> tuple[dict[str, int], int]:
        bucket = self._deltas.get(actor, {}).get(day_key, {})
        per_faction = {
            faction: int(bucket.get(faction, 0))
            for faction in FACTIONS
        }
        total = int(bucket.get("__total__", sum(per_faction.values())))
        return per_faction, total

    def _apply_with_cap(
        self,
        actor: str,
        faction: str,
        points: int,
        per_faction: dict[str, int],
        total: int,
    ) -> tuple[int, bool]:
        """Aplica ``points`` respeitando os caps diários. Devolve (aplicado, cap_atingido)."""
        if points == 0:
            return 0, False
        # Cap por facção tem prioridade sobre o cap global, garantindo que
        # uma facção isolada não absorva a cota global.
        if points > 0:
            room_faction = self.daily_cap_per_faction - per_faction.get(faction, 0)
            room_global = self.daily_cap_global - total
            allowed = min(max(0, room_faction), max(0, room_global))
            if allowed <= 0:
                return 0, True
            points = min(points, allowed)
        standings = self.standings(actor)
        standings[faction] = standings.get(faction, 0) + points
        self._ledger[actor] = standings
        per_faction[faction] = per_faction.get(faction, 0) + points
        # Soma o ponto no total apenas se for positivo; perdas nunca
        # reduzem o cap global já consumido.
        if points > 0:
            total += points
        return points, False

    def _resolve_delta(
        self, event: dict, rule: dict[str, Any]
    ) -> dict[str, int]:
        """Resolve o delta de reputação para uma regra e um evento."""
        applies = str(rule.get("applies", ""))
        delta = int(rule.get("delta", 0))
        if applies == "ally_of_faction":
            payload = event.get("payload", {}) if isinstance(event.get("payload"), dict) else {}
            target_faction = str(payload.get("target_faction", ""))
            if not target_faction or target_faction not in FACTIONS:
                return {}
            if not _ally_of_faction_from_event(event, target_faction):
                return {}
            return {target_faction: delta}
        if applies == "zone_owner":
            payload = event.get("payload", {}) if isinstance(event.get("payload"), dict) else {}
            room = str(payload.get("room", "") or event.get("target", "") or "")
            faction = _zone_owner_for_room(room)
            if not faction:
                return {}
            return {faction: delta}
        if applies == "citadel_faction":
            payload = event.get("payload", {}) if isinstance(event.get("payload"), dict) else {}
            faction = str(payload.get("citadel_faction", ""))
            if faction not in FACTIONS:
                return {}
            return {faction: delta}
        return {}

    async def _emit_change(
        self, actor: str, event: dict, changed: dict[str, int]
    ) -> None:
        if not changed:
            return
        await self._bus.emit({
            "type": "reputation_changed",
            "source": self.name,
            "target": actor,
            "tick": int(event.get("tick", 0)),
            "timestamp": str(event.get("timestamp", "")),
            "priority": "low",
            "payload": {
                "actor": actor,
                "trigger": str(event.get("type", "")),
                "deltas": changed,
                "standings": self.standings(actor),
            },
        })

    def _save(self) -> None:
        save_json("tyr/reputation.json", self._ledger)
        save_json("tyr/daily_deltas.json", self._deltas)

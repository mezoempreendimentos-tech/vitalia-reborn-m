"""IzanamiEngine — motor de morte e pós-vida, nomeado em honra a
Izanami-no-Mikoto, deusa xintoísta da morte e do mundo subterrâneo (Yomi).

A v0.1 cobre:
    - Escuta evento `death` (emitido por Ares quando HP <= 0)
    - Extrai a alma (Soul.extracted = True)
    - Cria um corpse (entity_id único, metadata: of/room/killed_by/decay_at)
    - Coloca a entidade em ghost state (Ghost.is_ghost = True)
    - Emite `corpse_created`, `soul_extracted`
    - A cada tick, decái corpses expirados e processa ghosts expirados

A v0.2+ adiciona:
    - Resurrection (reviver via spell, prayer, soul stone)
    - Judgment (peso kármico — link com Athena)
    - Permanent death (corpo perdido, alma liberada)
    - Limbo state (link com Kali)
"""
from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Any

from yggdrasil import component
from yggdrasil.bus import EventBus
from yggdrasil.component import Component
from yggdrasil.tag_store import TagStore

from .corpse import (
    create_corpse,
    decay_expired_corpses,
)
from .ghost import (
    enter_ghost_state,
    exit_ghost_state,
    get_expired_ghosts,
)
from .soul import bind_soul, extract_soul, has_soul, is_extracted, release_soul

log = logging.getLogger("yggdrasil.engines.izanami")


class Izanami:
    """Motor de morte e pós-vida. Implementa o protocolo `Engine` do Yggdrasil."""

    name = "izanami"

    def __init__(
        self,
        config: dict[str, Any],
        bus: EventBus,
        tag_store: TagStore,
    ) -> None:
        self.corpse_decay_ticks: int = int(config.get("corpse_decay_ticks", 30))
        self.ghost_duration_ticks: int = int(config.get("ghost_duration_ticks", 15))
        self.ghost_template_vnum: str = str(config.get("ghost_template_vnum", ""))
        self.auto_resurrect: bool = bool(config.get("auto_resurrect", False))
        if self.corpse_decay_ticks < 1:
            raise ValueError("corpse_decay_ticks deve ser >= 1")
        if self.ghost_duration_ticks < 1:
            raise ValueError("ghost_duration_ticks deve ser >= 1")
        self._bus = bus
        self._tag_store = tag_store
        # Jordh (engine world state) — injetado via set_jordh() pós-load (Slice E3).
        # Quando None, corpse não recebe fertility_modifier.
        self._jordh: Any = None
        self._listening = False

    async def on_start(self) -> None:
        self._bus.subscribe("death", self._on_death)
        self._listening = True
        log.info(
            "Izanami iniciado (corpse_decay=%d, ghost_dur=%d, auto_res=%s)",
            self.corpse_decay_ticks,
            self.ghost_duration_ticks,
            self.auto_resurrect,
        )

    async def on_stop(self) -> None:
        log.info("Izanami parando")

    async def on_tick(self, tick_number: int) -> None:
        # Decai corpses expirados
        decayed = decay_expired_corpses(self._tag_store, tick_number)
        for corpse_id in decayed:
            log.info("izanami: corpse %s decay", corpse_id)
            await self._bus.emit({
                "type": "corpse_decayed",
                "source": self.name,
                "target": corpse_id,
                "tick": tick_number,
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "priority": "low",
                "payload": {"corpse": corpse_id},
            })

        # Processa ghosts expirados
        expired_ghosts = get_expired_ghosts(self._tag_store, tick_number)
        for entity_id in expired_ghosts:
            if self.auto_resurrect:
                await self._auto_resurrect(entity_id, tick_number)
            else:
                # Sem auto-resurrect: ghost fica até alguém ressuscitar
                # (v0.2+). Por agora, só remove o ghost state.
                exit_ghost_state(self._tag_store, entity_id)
                log.info("izanami: ghost %s expirou (sem auto-resurrect)", entity_id)
                await self._bus.emit({
                    "type": "ghost_expired",
                    "source": self.name,
                    "target": entity_id,
                    "tick": tick_number,
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                    "priority": "normal",
                    "payload": {"entity": entity_id},
                })

    async def on_event(self, event: dict) -> None:
        # Já roteado via on_start(). No-op.
        pass

    # ---------- Cross-engine wiring (Slice E3) ----------

    def set_jordh(self, jordh: Any) -> None:
        """Injeta referência ao Jordh (engine de world state).

        Chamado pelo server.py pós-load. Permite Izanami consultar a fase
        das luas pra aplicar fertility_modifier no corpse (Vael new → ×1.5).

        Slice E3 (binding input): Vael new → corpse fertility ×1.5.
        """
        self._jordh = jordh
        log.info("izanami: jordh engine wired")

    def _get_fertility_modifier(self, tick: int) -> float:
        """Consulta Jordh pra fertility_modifier baseado na lua.

        Returns:
            1.5 se Vael new (lua escura = corpos alimentam a terra),
            senão 1.0 (baseline).
        """
        if self._jordh is None:
            return 1.0
        try:
            moon = self._jordh.get_moon_state(tick)
        except (AttributeError, Exception):
            return 1.0
        if not moon:
            return 1.0
        vael = moon.get("vael", {})
        if vael.get("is_new"):
            return 1.5
        return 1.0

    async def _on_death(self, event: dict) -> None:
        """Processa uma morte: cria corpse, extrai soul, entra em ghost state."""
        payload = event.get("payload", {})
        entity_id = payload.get("entity") or event.get("target")
        killer_id = payload.get("killer", "")
        tick = int(event.get("tick", 0))

        if not entity_id:
            log.warning("death event sem entity: %r", event)
            return

        # Bind soul se não tem (ex: mob sem soul pré-existente)
        if not has_soul(self._tag_store, entity_id):
            bind_soul(self._tag_store, entity_id)

        # Extrai a alma
        extract_soul(self._tag_store, entity_id, tick)
        await self._bus.emit({
            "type": "soul_extracted",
            "source": self.name,
            "target": entity_id,
            "tick": tick,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "priority": "normal",
            "payload": {"entity": entity_id, "killer": killer_id},
        })

        # Cria o corpse
        # v0.1+: room vem do Position component do entity (ou do killer como fallback).
        # Se nenhum dos dois tem Position, fica a sala default.
        from yggdrasil import position as position_mod
        room = ""
        entity_room = position_mod.get_position(self._tag_store, entity_id)
        if entity_room:
            room = entity_room
        if not room and killer_id:
            killer_room = position_mod.get_position(self._tag_store, killer_id)
            if killer_room:
                room = killer_room
        if not room:
            room = "R010101010001"  # fallback final se nenhum dos dois tem Position

        # Slice E3: fertility_modifier baseado na lua (Vael new → ×1.5)
        fertility = self._get_fertility_modifier(tick)
        corpse_id = create_corpse(
            self._tag_store,
            of=entity_id,
            killed_by=killer_id,
            room=room,
            tick=tick,
            decay_in=self.corpse_decay_ticks,
            fertility=fertility,
        )
        if fertility != 1.0:
            log.info(
                "izanami: corpse %s fertility=%.2f (Vael new)",
                corpse_id, fertility,
            )
        await self._bus.emit({
            "type": "corpse_created",
            "source": self.name,
            "target": corpse_id,
            "tick": tick,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "priority": "normal",
            "payload": {
                "corpse": corpse_id,
                "of": entity_id,
                "killer": killer_id,
                "room": room,
                "fertility": fertility,
            },
        })

        # Entra em ghost state
        enter_ghost_state(
            self._tag_store, entity_id, tick=tick, duration=self.ghost_duration_ticks
        )
        # Marca Mob como morto (impede regen depois do ghost expirar)
        mob_comp = component.get(self._tag_store, entity_id, "Mob")
        if mob_comp is not None:
            component.attach(
                self._tag_store, entity_id,
                Component(name="Mob", tags={**mob_comp.tags, "is_alive": False}),
            )
        await self._bus.emit({
            "type": "ghost_entered",
            "source": self.name,
            "target": entity_id,
            "tick": tick,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "priority": "normal",
            "payload": {"entity": entity_id},
        })

        log.info(
            "izanami: %s morto por %s, corpse=%s, ghost=%d ticks",
            entity_id, killer_id or "<env>", corpse_id, self.ghost_duration_ticks,
        )

    async def _auto_resurrect(self, entity_id: str, tick: int) -> None:
        """Auto-ressurreição no fim do ghost duration."""
        if not has_soul(self._tag_store, entity_id):
            log.warning("izanami: %s sem soul, não pode auto-ressuscitar", entity_id)
            return
        if not is_extracted(self._tag_store, entity_id):
            exit_ghost_state(self._tag_store, entity_id)
            return

        release_soul(self._tag_store, entity_id)
        exit_ghost_state(self._tag_store, entity_id)
        # Restaura HP parcial
        health = component.get(self._tag_store, entity_id, "Health")
        if health is not None:
            max_hp = int(health.get("max_hp", 0))
            component.attach(
                self._tag_store,
                entity_id,
                Component(
                    name="Health",
                    tags={**health.tags, "hp": max_hp // 4},  # ressuscita com 25% HP
                ),
            )
        # Marca Mob como vivo de novo (se for mob)
        mob_comp = component.get(self._tag_store, entity_id, "Mob")
        if mob_comp is not None:
            component.attach(
                self._tag_store, entity_id,
                Component(name="Mob", tags={**mob_comp.tags, "is_alive": True}),
            )

        log.info("izanami: %s auto-ressuscitou", entity_id)
        await self._bus.emit({
            "type": "resurrection",
            "source": self.name,
            "target": entity_id,
            "tick": tick,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "priority": "high",
            "payload": {"entity": entity_id, "method": "auto"},
        })

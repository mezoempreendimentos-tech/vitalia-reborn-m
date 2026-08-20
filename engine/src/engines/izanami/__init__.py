"""Izanami, motor de morte, pós-vida jogável e ressurgimento.

O corpo de uma personagem é recolhido ao templo e os seus pertences ficam sob
custódia do cadáver. A mesma entidade passa a representar a alma na Zona das
Almas, onde só carrega o legado persistente de esferas até regressar ao corpo.
"""
from __future__ import annotations

import json
import logging
from datetime import datetime, timezone
from typing import Any

from yggdrasil import component
from yggdrasil.bus import EventBus
from yggdrasil.component import Component
from yggdrasil.tag_store import TagStore

from .corpse import create_corpse, decay_expired_corpses, get_corpse_for
from .ghost import enter_ghost_state, exit_ghost_state, get_expired_ghosts, is_ghost
from .soul import bind_soul, extract_soul, has_soul, is_extracted, release_soul
from .spheres import SPHERE_TYPES, add_sphere, get_sphere_bonuses, init_soul_spheres


log = logging.getLogger("yggdrasil.engines.izanami")


class Izanami:
    """Implementa morte, alma, recompensas espirituais e retorno ao corpo."""

    name = "izanami"

    def __init__(
        self, config: dict[str, Any], bus: EventBus, tag_store: TagStore,
        mob_loader: Any = None, zone_manifest: Any = None, room_loader: Any = None,
    ) -> None:
        self.corpse_decay_ticks = int(config.get("corpse_decay_ticks", 30))
        self.ghost_duration_ticks = int(config.get("ghost_duration_ticks", 15))
        self.ghost_template_vnum = str(config.get("ghost_template_vnum", ""))
        self.auto_resurrect = bool(config.get("auto_resurrect", True))
        self.soul_zone_room = str(config.get("soul_zone_room", "R010101000001"))
        self.resurrection_room = str(config.get("resurrection_room", "R010101020016"))
        self.resurrection_hp_ratio = float(config.get("resurrection_hp_ratio", 0.25))
        self.soul_behavior_interval_ticks = max(1, int(config.get("soul_behavior_interval_ticks", 2)))
        if self.corpse_decay_ticks < 1 or self.ghost_duration_ticks < 1:
            raise ValueError("corpse_decay_ticks e ghost_duration_ticks devem ser >= 1")
        self._bus = bus
        self._tag_store = tag_store
        self._jordh: Any = None
        self._mob_loader = mob_loader
        self._zone_manifest = zone_manifest
        self._room_loader = room_loader

    async def on_start(self) -> None:
        # Eventos declarados em engines.toml são encaminhados pelo EngineHost
        # a on_event(). Inscrevê-los aqui também duplicaria cadáveres, prêmios
        # espirituais e ritos de retorno no mesmo evento.
        log.info("Izanami iniciado (alma=%s, templo=%s, espera=%d)", self.soul_zone_room, self.resurrection_room, self.ghost_duration_ticks)

    async def on_stop(self) -> None:
        log.info("Izanami parando")

    async def on_tick(self, tick_number: int) -> None:
        for decayed in decay_expired_corpses(self._tag_store, tick_number, with_metadata=True):
            await self._emit("corpse_decayed", str(decayed["corpse"]), tick_number, decayed, priority="low")
        # O retorno automático é a regra do ciclo atual; a flag legada apenas
        # preserva compatibilidade de configuração para mundos antigos.
        for entity_id in get_expired_ghosts(self._tag_store, tick_number):
            await self.resurrect_player(entity_id, tick=tick_number, method="auto")
        await self._respawn_wandering_souls(tick_number)
        if tick_number % self.soul_behavior_interval_ticks == 0:
            await self._advance_wandering_souls(tick_number)

    async def on_event(self, event: dict) -> None:
        if event.get("type") == "death":
            await self._on_death(event)
        elif event.get("type") in {"spell_cast", "cast_attempt"}:
            await self._on_magic_event(event)

    def set_jordh(self, jordh: Any) -> None:
        self._jordh = jordh

    def _get_fertility_modifier(self, tick: int) -> float:
        if self._jordh is None:
            return 1.0
        try:
            moon = self._jordh.get_moon_state(tick) or {}
            return 1.5 if moon.get("vael", {}).get("is_new") else 1.0
        except Exception:  # o pós-vida não pode cair por integração opcional
            return 1.0

    async def _on_death(self, event: dict) -> None:
        payload = event.get("payload", {})
        entity_id = str(payload.get("entity") or event.get("target") or "")
        killer_id = str(payload.get("killer", ""))
        tick = int(event.get("tick", 0))
        if not entity_id:
            log.warning("death event sem entity: %r", event)
            return
        if self._is_wandering_soul(entity_id):
            await self._schedule_wandering_soul_respawn(entity_id, tick)
            await self._grant_wandering_soul_reward(entity_id, killer_id, tick)
            return

        if not has_soul(self._tag_store, entity_id):
            bind_soul(self._tag_store, entity_id)
        extract_soul(self._tag_store, entity_id, tick)

        from yggdrasil import position as position_mod
        death_room = str(payload.get("death_room") or payload.get("room") or "")
        if not death_room:
            death_room = position_mod.get_position(self._tag_store, entity_id)
        if not death_room and killer_id:
            death_room = position_mod.get_position(self._tag_store, killer_id)
        death_room = death_room or "R010101010001"
        # Artesãos e outras criaturas podem usar Character para níveis e
        # perícias. A presença inequívoca de Mob prevalece: somente entidades
        # sem Mob são jogadores, portanto apenas elas têm o corpo levado ao
        # templo e a alma transportada à zona espiritual.
        mob_comp = component.get(self._tag_store, entity_id, "Mob")
        is_player = mob_comp is None and component.get(self._tag_store, entity_id, "Character") is not None
        corpse_room = self.resurrection_room if is_player else death_room
        # Todo ser com inventário pode deixar um corpo saqueável. Jogadores
        # mantêm a restauração pela ressurreição; mobs transferem o saque
        # declarativo do spawn para o cadáver da sala em que morreram.
        possessions = self._extract_body_possessions(entity_id)
        corpse_id = create_corpse(
            self._tag_store, of=entity_id, killed_by=killer_id, room=corpse_room,
            tick=tick, decay_in=self.corpse_decay_ticks, fertility=self._get_fertility_modifier(tick),
            possessions=possessions, death_room=death_room,
        )
        await self._emit("soul_extracted", entity_id, tick, {"entity": entity_id, "killer": killer_id})
        await self._emit("corpse_created", corpse_id, tick, {"corpse": corpse_id, "of": entity_id, "killer": killer_id, "room": corpse_room, "death_room": death_room})

        enter_ghost_state(self._tag_store, entity_id, tick=tick, duration=self.ghost_duration_ticks)
        if mob_comp is not None:
            component.attach(self._tag_store, entity_id, Component(name="Mob", tags={**mob_comp.tags, "is_alive": False}))
        if is_player:
            position_mod.set_position(self._tag_store, entity_id, self.soul_zone_room, tick=tick)
            init_soul_spheres(entity_id)
        await self._emit("ghost_entered", entity_id, tick, {
            "entity": entity_id, "soul_room": self.soul_zone_room if is_player else "",
            "corpse_room": corpse_room, "is_player": is_player,
        })
        log.info("izanami: %s morto, corpo=%s alma=%s", entity_id, corpse_room, self.soul_zone_room if is_player else "ghost")

    async def resurrect_player(self, entity_id: str, *, tick: int = 0, method: str = "magic", caster: str = "") -> bool:
        """Devolve uma alma extraída ao corpo, no Santuário das Três Chamas."""
        if not has_soul(self._tag_store, entity_id) or not is_extracted(self._tag_store, entity_id):
            return False
        self._restore_body_possessions(entity_id)
        release_soul(self._tag_store, entity_id)
        exit_ghost_state(self._tag_store, entity_id)
        from yggdrasil import position as position_mod
        position_mod.set_position(self._tag_store, entity_id, self.resurrection_room, tick=tick)
        health = component.get(self._tag_store, entity_id, "Health")
        if health is not None:
            bonuses = get_sphere_bonuses(entity_id)
            base_max_hp = max(1, int(health.get("izanami_base_max_hp", health.get("max_hp", 1))))
            max_hp = max(1, int(round(base_max_hp * (1.0 + float(bonuses.get("max_hp", 0.0))))))
            component.attach(self._tag_store, entity_id, Component(name="Health", tags={
                **health.tags, "izanami_base_max_hp": base_max_hp, "max_hp": max_hp,
                "hp": max(1, int(max_hp * self.resurrection_hp_ratio)),
            }))
        mana = component.get(self._tag_store, entity_id, "Mana")
        if mana is not None:
            bonuses = get_sphere_bonuses(entity_id)
            base_max_mana = max(1, int(mana.get("izanami_base_max_mana", mana.get("max_mp", 1))))
            max_mana = max(1, int(round(base_max_mana * (1.0 + float(bonuses.get("max_mana", 0.0))))))
            component.attach(self._tag_store, entity_id, Component(name="Mana", tags={
                **mana.tags, "izanami_base_max_mana": base_max_mana, "max_mp": max_mana,
                "mp": max(1, int(max_mana * self.resurrection_hp_ratio)),
            }))
        mob_comp = component.get(self._tag_store, entity_id, "Mob")
        if mob_comp is not None:
            component.attach(self._tag_store, entity_id, Component(name="Mob", tags={**mob_comp.tags, "is_alive": True}))
        await self._emit("resurrection", entity_id, tick, {
            "entity": entity_id, "method": method, "caster": caster, "room": self.resurrection_room,
            "bonuses": get_sphere_bonuses(entity_id),
        }, priority="high")
        return True

    async def _on_magic_event(self, event: dict) -> None:
        payload = event.get("payload", {})
        effect = payload.get("effect", {})
        effect_kind = str(
            effect.get("spiritual_effect", "") if isinstance(effect, dict)
            else payload.get("effect_kind", payload.get("effect", ""))
        ).lower()
        if effect_kind not in {"resurrection", "resurrect", "revive"}:
            return
        target = str(payload.get("target") or event.get("target") or "")
        if target:
            await self.resurrect_player(target, tick=int(event.get("tick", 0)), method="magic", caster=str(payload.get("caster", "")))

    def _extract_body_possessions(self, entity_id: str) -> str:
        inventory = component.get(self._tag_store, entity_id, "Inventory")
        crafted = component.get(self._tag_store, entity_id, "CraftedItems")
        payload = {"inventory": inventory.tags if inventory else None, "crafted": crafted.tags if crafted else None}
        if inventory is not None:
            component.attach(self._tag_store, entity_id, Component(name="Inventory", tags={**inventory.tags, "items": "", "containers": "", "body_weight_current": 0.0}))
        if crafted is not None:
            component.attach(self._tag_store, entity_id, Component(name="CraftedItems", tags={"items": ""}))
        return json.dumps(payload, ensure_ascii=False, sort_keys=True)

    def _restore_body_possessions(self, entity_id: str) -> None:
        corpse_id = get_corpse_for(self._tag_store, entity_id)
        corpse = component.get(self._tag_store, corpse_id, "Corpse") if corpse_id else None
        try:
            payload = json.loads(corpse.get("possessions", "") if corpse else "")
        except (TypeError, json.JSONDecodeError):
            payload = {}
        if isinstance(payload.get("inventory"), dict):
            component.attach(self._tag_store, entity_id, Component(name="Inventory", tags=payload["inventory"]))
        if isinstance(payload.get("crafted"), dict):
            component.attach(self._tag_store, entity_id, Component(name="CraftedItems", tags=payload["crafted"]))

    def _is_wandering_soul(self, entity_id: str) -> bool:
        return entity_id.startswith("M010101000") and component.get(self._tag_store, entity_id, "Mob") is not None

    async def _schedule_wandering_soul_respawn(self, soul_id: str, tick: int) -> None:
        """Remove uma alma vencida e agenda seu retorno pelo manifesto da zona."""
        spawn = self._zone_manifest.spawn_of(soul_id) if self._zone_manifest is not None else None
        delay = max(1, int(getattr(spawn, "respawn_ticks", 8) or 8))
        self._tag_store.set("WORLD", f"izanami.soul_respawn.{soul_id}", tick + delay)
        from yggdrasil.mob_spawn import despawn_mob
        despawn_mob(self._tag_store, soul_id)
        await self._emit("wandering_soul_departed", soul_id, tick, {
            "entity": soul_id, "returns_at": tick + delay, "reason": "defeated",
        }, priority="low")

    async def _respawn_wandering_souls(self, tick: int) -> None:
        """Reconstitui almas vencidas no quarto definido pelo spawn declarativo."""
        if self._zone_manifest is None or self._mob_loader is None:
            return
        for key, due_tick in self._tag_store.get_by_prefix("WORLD", "izanami.soul_respawn.").items():
            if int(due_tick) > tick:
                continue
            soul_id = key.rsplit(".", 1)[-1]
            spawn = self._zone_manifest.spawn_of(soul_id)
            blueprint = self._mob_loader.get(soul_id)
            if spawn is None or blueprint is None or not spawn.rooms:
                self._tag_store.delete("WORLD", key)
                continue
            from yggdrasil.mob_spawn import respawn_mob
            respawn_mob(self._tag_store, blueprint, room=spawn.rooms[0], tick=tick)
            self._tag_store.delete("WORLD", key)
            await self._emit("wandering_soul_returned", soul_id, tick, {
                "entity": soul_id, "room": spawn.rooms[0], "behavior": blueprint.get("soul_behavior", "wander"),
            }, priority="low")

    async def _advance_wandering_souls(self, tick: int) -> None:
        """Executa intenções leves e movimentos válidos das almas ainda ativas."""
        if self._room_loader is None:
            return
        from yggdrasil import position as position_mod
        for soul_id in sorted(entity for entity in self._tag_store.entities() if entity.startswith("M010101000")):
            mob = component.get(self._tag_store, soul_id, "Mob")
            room_vnum = position_mod.get_position(self._tag_store, soul_id)
            if mob is None or not room_vnum or not bool(mob.get("is_alive", True)):
                continue
            behavior = str(mob.get("soul_behavior", "wander"))
            home_room = str(mob.get("home_room", room_vnum))
            intent, destination = self._soul_intent(behavior, room_vnum, home_room, tick)
            if destination and destination != room_vnum:
                position_mod.set_position(self._tag_store, soul_id, destination, tick=tick)
            component.attach(self._tag_store, soul_id, Component(name="Mob", tags={**mob.tags, "intent": intent}))
            await self._emit("npc_intent", soul_id, tick, {
                "entity": soul_id, "intent": intent, "behavior": behavior,
                "room": destination or room_vnum,
            }, priority="low")

    def _soul_intent(self, behavior: str, room_vnum: str, home_room: str, tick: int) -> tuple[str, str | None]:
        """Converte o comportamento do blueprint em uma única ação por ciclo."""
        if behavior == "guard":
            return "guard", home_room if room_vnum != home_room else None
        room = self._room_loader.get(room_vnum) if self._room_loader is not None else None
        exits = self._room_loader.available_exits(room) if isinstance(room, dict) else {}
        destinations = sorted(str(destination) for destination in exits.values() if str(destination).startswith("R01010100"))
        if not destinations:
            return ("stalk" if behavior == "stalk" else "linger"), None
        if behavior == "flee":
            return "evade", destinations[-1]
        if behavior == "stalk":
            return "stalk", destinations[0]
        return "wander", destinations[tick % len(destinations)]

    async def _grant_wandering_soul_reward(self, soul_id: str, killer_id: str, tick: int) -> None:
        if not killer_id or not is_ghost(self._tag_store, killer_id):
            return
        keys = tuple(SPHERE_TYPES)
        key = keys[(sum(ord(ch) for ch in soul_id) + tick) % len(keys)]
        result = add_sphere(killer_id, key)
        await self._emit("soul_sphere_acquired", killer_id, tick, {
            "entity": killer_id, "defeated_soul": soul_id, "sphere": key,
            "result": result, "bonuses": get_sphere_bonuses(killer_id),
        })

    async def _emit(self, event_type: str, target: str, tick: int, payload: dict[str, Any], priority: str = "normal") -> None:
        await self._bus.emit({"type": event_type, "source": self.name, "target": target, "tick": tick, "timestamp": datetime.now(timezone.utc).isoformat(), "priority": priority, "payload": payload})

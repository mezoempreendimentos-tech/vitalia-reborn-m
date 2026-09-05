"""AresEngine — motor de combate nomeado em honra a Ares, deus grego da guerra.

Modelo v0.2 (refatorado):
    - `attack` event ENTRA em combate (modo persistente)
    - A cada TICK: 1 round da "dança" — atacante e defensor batem
      simultaneamente
    - Fim do combate: morte (HP=0), flee (sai da sala ou 50% chance),
      surrender (clemência)
    - Sem cooldown, sem attack_speed — combate é fluxo persistente

A v0.3+ adiciona:
    - Attack speed (vai voltando, mas como modificador de dano, não cooldown)
    - Special moves (backstab, bash, disarm)
    - PvP flags e consent
    - Range/line-of-sight com Position
"""
from __future__ import annotations

import json
import logging
from datetime import datetime, timezone
from typing import Any

from yggdrasil import component
from yggdrasil.bus import EventBus
from yggdrasil.tag_store import TagStore

from .pulse import combat_pulse

log = logging.getLogger("yggdrasil.engines.ares")


class Ares:
    """Motor de combate."""

    name = "ares"

    def __init__(
        self,
        config: dict[str, Any],
        bus: EventBus,
        tag_store: TagStore,
    ) -> None:
        self.regen_per_tick: int = int(config.get("regen_per_tick", 1))
        self.state_default_duration: int = int(config.get("state_default_duration", 3))
        self.death_threshold_hp: int = int(config.get("death_threshold_hp", 0))
        if self.regen_per_tick < 0:
            raise ValueError("regen_per_tick deve ser >= 0")
        if self.death_threshold_hp < 0:
            raise ValueError("death_threshold_hp deve ser >= 0")
        self._bus = bus
        self._tag_store = tag_store
        self._listening = False

    async def on_start(self) -> None:
        self._bus.subscribe("attack", self._on_attack)
        self._bus.subscribe("state_change", self._on_state_change)
        # Slice 5 (Hécate integration): Ares ouve spell_cast e aplica efeito
        # (damage → target, debuff → cria SpellEffect, buff → caster).
        self._bus.subscribe("spell_cast", self._on_spell_cast)
        self._listening = True
        log.info(
            "Ares iniciado (regen=%d, state_dur=%d, model=1-round-per-tick)",
            self.regen_per_tick, self.state_default_duration,
        )

    async def on_stop(self) -> None:
        log.info("Ares parando")

    async def on_tick(self, tick_number: int) -> None:
        events = combat_pulse(
            self._tag_store,
            tick_number,
            regen_per_tick=self.regen_per_tick,
        )
        for evt in events:
            await self._bus.emit(evt)

    async def on_event(self, event: dict) -> None:
        # Já roteado via on_start(). No-op.
        pass

    async def _on_attack(self, event: dict) -> None:
        """Entra em combate (a "dança" começa).

        Payload: {attacker, defender} ou source/target.

        Idempotente: se já estão em combate, não faz nada.

        Slice 3 (2026-09-05): NPC (imortal, is_attackable=False) é
        imune a ataque. Rejeita silenciosamente — sem entrar em combate.
        """
        from .pulse import enter_combat

        payload = event.get("payload", {})
        attacker_id = payload.get("attacker") or event.get("source")
        defender_id = payload.get("defender") or event.get("target")
        if not attacker_id or not defender_id:
            log.warning("attack event sem attacker/defender: %r", event)
            return
        if attacker_id == defender_id:
            log.warning("attack contra si mesmo: %s", attacker_id)
            return
        # Defesa: NPC é imune (Mob component tem is_attackable=False)
        defender_mob = component.get(self._tag_store, defender_id, "Mob")
        if defender_mob is not None and defender_mob.get("is_attackable") is False:
            log.info(
                "ares: attack %s → %s rejeitado (NPC imortal)",
                attacker_id, defender_id,
            )
            await self._bus.emit({
                "type": "attack_rejected",
                "source": self.name,
                "target": attacker_id,
                "tick": int(event.get("tick", 0)),
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "priority": "low",
                "payload": {
                    "attacker": attacker_id, "defender": defender_id,
                    "reason": "npc_immortal",
                },
            })
            return
        tick = int(event.get("tick", 0))
        started = enter_combat(self._tag_store, attacker_id, defender_id, tick)
        if started:
            log.info(
                "ares: combate iniciado %s vs %s (tick=%d)",
                attacker_id, defender_id, tick,
            )
            await self._bus.emit({
                "type": "combat_start",
                "source": self.name,
                "target": defender_id,
                "tick": tick,
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "priority": "normal",
                "payload": {"attacker": attacker_id, "defender": defender_id},
            })
        else:
            log.debug(
                "ares: %s já está em combate com %s",
                attacker_id, defender_id,
            )

    async def _on_state_change(self, event: dict) -> None:
        """Aplica mudanças de estado (heal, cure, etc)."""
        payload = event.get("payload", {})
        target = event.get("target") or payload.get("entity")
        state = payload.get("state")
        value = payload.get("value")
        if not target or not state:
            return

        from .pulse import set_hp
        from .state import apply_state, remove_state

        if value is True:
            apply_state(self._tag_store, target, state)
        elif value is False:
            remove_state(self._tag_store, target, state)
        elif isinstance(value, (int, float)):
            # Damage/heal direto via state_change
            health = component.get(self._tag_store, target, "Health")
            if health is not None:
                new_hp = max(0, int(health.get("hp", 0)) - int(value))
                set_hp(self._tag_store, target, new_hp)
                if new_hp <= 0:
                    await self._bus.emit({
                        "type": "death",
                        "source": self.name,
                        "target": target,
                        "tick": event.get("tick", 0),
                        "timestamp": datetime.now(timezone.utc).isoformat(),
                        "priority": "high",
                        "payload": {"entity": target, "killer": payload.get("attacker")},
                    })

    async def _on_spell_cast(self, event: dict) -> None:
        """Slice 5 (Hécate integration): aplica o efeito de um spell no alvo.

        Payload de `spell_cast` (Hécate):
            caster: caster_id
            target: target_id (ou None pra self/room)
            payload: {
                spell_key, verb, element, tier, tier_factor, scope, effect_kind, effect,
                additional_effects, mp_cost, cooldown_ticks, save,
            }

        Comportamento por effect_kind:
            - "damage": inicia combate bilateral, rola dice, aplica no target via
              set_hp e emite damage event. Se target morre, emite death.
            - "debuff": anexa SpellEffect no target (DoT vive lá, Hécate on_tick tick-down).
            - "buff": anexa SpellEffect no caster (placeholder p/ v0.3+ reflection).
            - "heal" (slice 5+ opcional): soma HP ao caster.
        """
        outer = event.get("payload", {})
        caster_id = event.get("caster") or outer.get("caster")
        # target está no TOP-LEVEL do evento (não no payload).
        target_id = event.get("target") or outer.get("target")
        raw_targets = outer.get("targets")
        target_ids = raw_targets if isinstance(raw_targets, list) else [target_id]
        effect = outer.get("effect") or {}
        effect_kind = outer.get("effect_kind") or effect.get("kind")
        spell_key = outer.get("spell_key", "")
        tick = int(event.get("tick", 0))

        if not caster_id or not effect:
            log.debug("spell_cast sem caster/effect, ignorando: %r", event)
            return

        save = outer.get("save") or {}
        if save.get("negated"):
            await self._bus.emit({
                "type": "spell_resisted",
                "source": self.name,
                "target": target_id,
                "tick": tick,
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "priority": "normal",
                "payload": {"caster": caster_id, "spell_key": spell_key, "save": save},
            })
            return

        if effect_kind == "damage":
            for resolved_target in filter(None, target_ids):
                await self._begin_hostile_spell_combat(caster_id, resolved_target, tick)
                await self._apply_spell_damage(
                    caster_id, resolved_target, effect, spell_key, tick, save,
                )
            # v0.2: damage spells podem ter DoT embutido (cast.ignis tem burn).
            # data: {dot: "burn", dot_dice: "1d2", dot_ticks: 3}
            dot_dice = effect.get("dot_dice")
            dot_ticks = int(effect.get("dot_ticks", 0) or 0)
            if dot_dice and dot_ticks > 0:
                dot_effect = {
                    "kind": "debuff",
                    "dice": str(dot_dice),
                    "element": effect.get("element", "fire"),
                    "duration_ticks": dot_ticks,
                }
                for resolved_target in filter(None, target_ids):
                    self._attach_spell_effect(
                        resolved_target, caster_id, f"{spell_key}.{effect.get('dot', 'dot')}",
                        dot_effect, kind="debuff", tick=tick,
                    )
        elif effect_kind == "debuff":
            for resolved_target in filter(None, target_ids or [caster_id]):
                self._attach_spell_effect(
                    resolved_target, caster_id, spell_key,
                    effect, kind="debuff", tick=tick,
                )
        elif effect_kind == "buff":
            # Buffs ficam no caster (self-target) ou no target (group buff).
            self._attach_spell_effect(
                caster_id, caster_id, spell_key,
                effect, kind="buff", tick=tick,
            )
        elif effect_kind == "heal":
            # slice 5+ opcional
            self._apply_spell_heal(caster_id, effect, tick)
        else:
            log.debug("spell_cast effect_kind desconhecido: %r", effect_kind)

    async def _begin_hostile_spell_combat(
        self, caster_id: str, target_id: str, tick: int,
    ) -> None:
        """Entra na dança de Ares antes de resolver dano mágico hostil.

        O dano inicial do feitiço ainda acontece no mesmo evento. O componente
        Combat bilateral garante que, se ambos sobreviverem, o alvo tenha uma
        ação no próximo pulso em vez de permanecer passivo indefinidamente.
        """
        from .pulse import enter_combat

        if caster_id == target_id:
            return
        if not component.has(self._tag_store, caster_id, "Health"):
            return
        if not component.has(self._tag_store, target_id, "Health"):
            return
        target_health = component.get(self._tag_store, target_id, "Health")
        if target_health is None or int(target_health.get("hp", 0)) <= 0:
            return
        if not enter_combat(self._tag_store, caster_id, target_id, tick):
            return
        await self._bus.emit({
            "type": "combat_start",
            "source": self.name,
            "target": target_id,
            "tick": tick,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "priority": "normal",
            "payload": {"attacker": caster_id, "defender": target_id, "via": "spell"},
        })

    async def _apply_spell_damage(
        self,
        caster_id: str,
        target_id: str | None,
        effect: dict,
        spell_key: str,
        tick: int,
        save: dict | None = None,
    ) -> None:
        """Rola dice do spell e aplica no target."""
        from .pulse import set_hp
        from .damage import mitigate_damage, roll_dice
        from engines.hecate.save_throw import apply_save_to_damage

        if not target_id or not component.has(self._tag_store, target_id, "Health"):
            log.debug("spell damage: target inválido ou sem Health: %r", target_id)
            return
        dice = str(effect.get("dice", "1d4"))
        damage_type = str(effect.get("element", effect.get("damage_type", "true")))
        raw = roll_dice(dice)
        save_reduced = bool((save or {}).get("saved"))
        saved_raw = apply_save_to_damage(raw, save_reduced)
        mitigation = mitigate_damage(
            self._tag_store, target_id, saved_raw, damage_type, apply_armor=False,
        )
        amount = mitigation["amount"]
        health = component.get(self._tag_store, target_id, "Health")
        current_hp = int(health.get("hp", 0)) if health else 0
        new_hp = max(0, current_hp - amount)
        set_hp(self._tag_store, target_id, new_hp)
        now_iso = datetime.now(timezone.utc).isoformat()
        await self._bus.emit({
            "type": "damage",
            "source": "ares",
            "target": target_id,
            "tick": tick,
            "timestamp": now_iso,
            "priority": "normal",
            "payload": {
                "attacker": caster_id,
                "defender": target_id,
                "amount": amount,
                "raw": raw,
                "damage_type": damage_type,
                "armor_absorbed": mitigation["armor_absorbed"],
                "resistance_absorbed": mitigation["resistance_absorbed"],
                "shield_absorbed": mitigation["shield_absorbed"],
                "save_reduced": save_reduced,
                "new_hp": new_hp,
                "via": "spell",
                "spell_key": spell_key,
            },
        })
        log.info(
            "spell damage: %s → %s (%d %s via %s, hp=%d)",
            caster_id, target_id, amount, damage_type, spell_key, new_hp,
        )
        lifesteal_pct = max(0.0, min(1.0, float(effect.get("lifesteal_pct", 0))))
        if lifesteal_pct and amount > 0 and component.has(self._tag_store, caster_id, "Health"):
            caster_health = component.get(self._tag_store, caster_id, "Health") or {}
            current_caster_hp = int(caster_health.get("hp", 0))
            max_caster_hp = int(caster_health.get("max_hp", current_caster_hp))
            healed = min(max_caster_hp - current_caster_hp, int(amount * lifesteal_pct))
            if healed > 0:
                set_hp(self._tag_store, caster_id, current_caster_hp + healed)
                await self._bus.emit({
                    "type": "heal",
                    "source": self.name,
                    "target": caster_id,
                    "tick": tick,
                    "timestamp": now_iso,
                    "priority": "normal",
                    "payload": {
                        "source_entity": caster_id,
                        "amount": healed,
                        "via": "lifesteal",
                        "spell_key": spell_key,
                        "from_target": target_id,
                    },
                })
        if new_hp <= 0:
            # Mortes diretas por magia não passam pelo combat_pulse. Encerrar
            # ambos os componentes aqui impede um alvo morto de retaliar no
            # próximo tick enquanto Izanami materializa o cadáver.
            from .pulse import leave_combat
            leave_combat(self._tag_store, caster_id)
            from yggdrasil import position as position_mod
            await self._bus.emit({
                "type": "death",
                "source": self.name,
                "target": target_id,
                "tick": tick,
                "timestamp": now_iso,
                "priority": "high",
                "payload": {"entity": target_id, "killer": caster_id, "via": "spell", "death_room": position_mod.get_position(self._tag_store, target_id) or ""},
            })

    def _attach_spell_effect(
        self,
        target_id: str,
        caster_id: str,
        spell_key: str,
        effect: dict,
        kind: str,
        tick: int,
    ) -> None:
        """Anexa SpellEffect component. Hécate on_tick tick-down damage per tick."""
        if not target_id:
            return
        existing = self._tag_store.get(target_id, "component.SpellEffect", None)
        effects_list: list[dict] = []
        if existing:
            try:
                effects_list = json.loads(existing) if isinstance(existing, str) else list(existing)
            except (json.JSONDecodeError, TypeError):
                effects_list = []
        duration = int(effect.get("duration_ticks", 0))
        if duration <= 0:
            return  # sem duração = sem DoT
        new_effect = {
            "spell_key": spell_key,
            "source": caster_id,
            "kind": kind,
            "damage_dice": effect.get("dice"),
            "damage_type": effect.get("element", "true"),
            "buff_kind": effect.get("buff_kind"),
            "stat": effect.get("stat"),
            "modifier": int(effect.get("modifier", 0)),
            "ac_bonus": int(effect.get("ac_bonus", 0)),
            "resistance_pct": effect.get("resistance_pct", 0),
            "resist_types": effect.get("resist_types", []),
            "absorb_dice": effect.get("absorb_dice"),
            "absorb_types": effect.get("absorb_types", []),
            "ticks_remaining": duration,
            "applied_at_tick": tick,
        }
        effects_list.append(new_effect)
        self._tag_store.set(target_id, "component.SpellEffect", json.dumps(effects_list, ensure_ascii=False))
        log.info(
            "spell_effect: %s ganhou %s (%s, %d ticks)",
            target_id, spell_key, kind, duration,
        )

    def _apply_spell_heal(
        self,
        target_id: str,
        effect: dict,
        tick: int,
    ) -> None:
        """Aplica heal (slice 5+ opcional, sem teste)."""
        from .pulse import set_hp
        from .damage import roll_dice
        if not target_id or not component.has(self._tag_store, target_id, "Health"):
            return
        health = component.get(self._tag_store, target_id, "Health")
        from engines.izanami.spheres import get_sphere_bonuses
        healing_multiplier = 1.0 + float(get_sphere_bonuses(target_id).get("healing_effectiveness", 0.0))
        heal_amount = max(1, int(round(roll_dice(str(effect.get("dice", "1d4"))) * healing_multiplier)))
        new_hp = min(int(health.get("max_hp", 0)), int(health.get("hp", 0)) + heal_amount)
        set_hp(self._tag_store, target_id, new_hp)

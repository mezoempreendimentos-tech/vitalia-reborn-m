"""HecateEngine — motor de magia arcana (v0.2.0 fechado).

Hécate (deusa grega da magia, encruzilhadas, feitiçaria) é o motor de
magia arcana do Aethernus. Modelo procedural: verb (intent) + element(s)
(substância) + adverb (scope) → effect.

Slices entregues (v0.2.0):
    1. Engine skeleton: load registries, expõe cost/mana/cooldown.
       8 verbos × 6 elementos t1 = 48 effects catalogados.
       1-element spells apenas.
    2. Fusões (2+ elementos) + fizzle. 100% fizzle se não-estudado.
       Fusão estudada 3+ elem → fizzle_chance_3plus × (n-2).
       Fizzle consome MP, marca cooldown, emite spell_failed (flavor_1..5).
    3. Study + codex persistence + catalisadores (t2/t3).
    4. Tiers 2/3 + 5 save types (para, rod, petri, breath, spell).
    5. Integração combate (Ares ouve spell_cast, aplica damage/DoT/buff).
       Lore romanceado: cada spell_cast inclui `lore_key`, `lore_color`,
       `lore_params` (handler em player.py renderiza com cor).

v0.3+ (próximos): class × level table pra saves, position-based regen,
WIS multiplier, reflexive spells, focus/concentration.

Emite: `spell_cast`, `spell_failed`, `effect_expired`, `study_result`, `death`.
Escuta: `cast_attempt`, `study_attempt`, `TICK`.
"""
from __future__ import annotations

import json
import logging
import random
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from yggdrasil.bus import EventBus
from yggdrasil.tag_store import TagStore

from yggdrasil import component
from yggdrasil.component import Component
from .adverbs import Adverb, AdverbRegistry
from .casting import CANONICAL_VERBS, parse_cast_input, resolve_spell
from .codex import (
    CodexData, has_catalyst_in_inventory, learn, load_codex, need_catalyst,
    save_codex,
)
from .codex import consume_catalyst as _consume_catalyst
from .cooldown import can_cast, mark_cast, ticks_until_ready
from .cost import compute_cooldown, compute_cost
from .effects import EffectTable
from .elements import Element, ElementRegistry
from .mana import get_mp, has_mana, init_mana, spend_mp, tick_regen

log = logging.getLogger("yggdrasil.engines.hecate")

# Quantos flavors de fizzle existem (hecate.fizzle.flavor_1..N)
FIZZLE_FLAVOR_COUNT = 5


class Hecate:
    """Motor de magia arcana (procedural)."""

    name = "hecate"

    def __init__(
        self,
        config: dict[str, Any],
        bus: EventBus,
        tag_store: TagStore,
        data_root: Path | None = None,
        live_root: Path | None = None,
        rng: "random.Random | None" = None,
        mob_loader: Any = None,
        session_registry: Any = None,
    ) -> None:
        self._config = config
        self._bus = bus
        self._tag_store = tag_store
        # Mob loader (opcional, injetado via extra_engine_kwargs do server).
        # Usado pra resolver target_name → entity_id quando user digita "cast ignis espectro".
        self._mob_loader = mob_loader
        # Registro opcional de jogadores online. Alguns efeitos declarativos
        # podem autorizar alvos remotos, sem transformar o motor em uma lista
        # de magias especiais.
        self._session_registry = session_registry
        # Resolve data path: <data_root>/hecate/*.json
        if data_root is None:
            # Fallback: relative to cwd
            data_root = Path("data")
        self._data_root = Path(data_root) / "hecate"
        # Live root (codex persistence). Default: <data_root>/../live/
        if live_root is None:
            live_root = Path(data_root).parent / "live"
        self._live_root = Path(live_root)
        # Carrega registries
        self.elements = ElementRegistry(self._data_root / "elements.json")
        self.adverbs = AdverbRegistry(self._data_root / "adverbs.json")
        self.effects = EffectTable(self._data_root / "effects.json")
        # Config extras
        self.fizzle_chance_3plus: float = float(
            config.get("fizzle_chance_3plus", 0.05)
        )
        # RNG (injetável pra tests determinísticos)
        import random as _random
        self._rng = rng or _random.Random()
        # Estado interno
        self._current_tick: int = 0
        self._listening = False

    async def on_start(self) -> None:
        self._bus.subscribe("cast_attempt", self._on_cast_attempt)
        self._bus.subscribe("study_attempt", self._on_study_attempt)
        self._listening = True
        log.info(
            "Hécate iniciado: %d elementos, %d advérbios, %d effects",
            len(self.elements), len(self.adverbs), len(self.effects),
        )

    async def on_stop(self) -> None:
        log.info("Hécate parando")

    # ---------- Cross-engine wiring (Slice E3) ----------

    def set_jordh(self, jordh: Any) -> None:
        """Injeta referência ao Jordh (engine de world state).

        Chamado pelo server.py pós-load. Permite Hécate consultar a fase
        das luas pra aplicar moon_modifier no spell_cast payload.

        Slice E3 (binding input): Vael full → +20% potency.
        """
        self._jordh = jordh
        log.info("hecate: jordh engine wired")

    def _get_moon_modifier(self) -> tuple[float, dict[str, Any] | None]:
        """Consulta Jordh pra modifier baseado na fase da lua.

        Returns:
            (multiplier, moon_state_or_None)
            - Vael full: 1.2 (luz amplifica magia)
            - Outras fases: 1.0 (sem boost)
        """
        if not hasattr(self, "_jordh") or self._jordh is None:
            return 1.0, None
        try:
            raw_calendar = self._tag_store.get("WORLD", "jordh.calendar", "{}")
            calendar = json.loads(raw_calendar) if isinstance(raw_calendar, str) else {}
            influences = calendar.get("influences", {}) if isinstance(calendar, dict) else {}
            if isinstance(influences, dict) and "magic_multiplier" in influences:
                return float(influences["magic_multiplier"]), self._jordh.get_moon_state(self._current_tick)
            moon = self._jordh.get_moon_state(self._current_tick)
        except (AttributeError, Exception):
            return 1.0, None
        if not moon:
            return 1.0, None
        vael = moon.get("vael", {})
        if vael.get("is_full"):
            return 1.2, moon
        return 1.0, moon

    async def on_tick(self, tick_number: int) -> None:
        self._current_tick = int(tick_number)
        # Regen de MP por player (slice 1: regen automático de todos que
        # tem component Mana). v0.3+ filtra por position via Position.
        for entity_id in self._tag_store.entities():
            if has_mana(self._tag_store, entity_id):
                # Em slice 1 a position é sempre "standing" — v0.3+ usa Position component
                tick_regen(self._tag_store, entity_id, tick_number, position="standing")
        # Slice 5: tick-down SpellEffect components (DoT/buff duration).
        # Cada effect perde 1 tick; se tem damage_dice, aplica dano per tick
        # (delegado ao Ares, que ouve o `damage` event e atualiza Health).
        await self._tick_spell_effects(tick_number)

    async def on_event(self, event: dict) -> None:
        # Já roteado via on_start. No-op.
        pass

    # ---------- Public API (chamado pelo command ou outros engines) ----------

    def get_cost(self, verb: str, elements: list[Element], adverb: Adverb) -> int:
        return compute_cost(verb, elements, adverb, self._config)

    def get_cooldown(self, cost: int) -> int:
        return compute_cooldown(cost, self._config)

    def can_caster_cast(
        self, caster_id: str, spell_key: str, cooldown_ticks: int,
    ) -> tuple[bool, str | None]:
        """Verifica se o caster pode conjurar. Retorna (ok, reason)."""
        if self._tag_store.has(caster_id, "component.States.silenced"):
            return False, "silenced"
        if not has_mana(self._tag_store, caster_id):
            return False, "no_mana"
        mp = get_mp(self._tag_store, caster_id)
        if mp <= 0:
            return False, "no_mana"
        ok = can_cast(
            self._tag_store, caster_id, self._current_tick,
            spell_key, cooldown_ticks,
        )
        if not ok:
            return False, "on_cooldown"
        return True, None

    @staticmethod
    def _scale_effect_by_tier(effect: dict[str, Any], tier_factor: float) -> dict[str, Any]:
        """Aplica tier_factor ao effect entry (slice 4).

        Regras:
            dice: 1d6 → 1d(6*tier_factor) (int, min 1)
            duration_ticks: int * tier_factor (int)
            modifier: int * tier_factor (int)
        Slice 5 vai aplicar a damage de verdade; aqui só ajustamos o effect.
        """
        if tier_factor == 1.0:
            return effect
        scaled = dict(effect)
        # Dice scaling: parse "1d6" → "1d12" (for t2 = 1.5x → 1d9; t3 = 2x → 1d12)
        dice = scaled.get("dice")
        if dice and "d" in dice:
            try:
                left, right = dice.split("d", 1)
                n = int(left) if left else 1
                faces_s = right.split("+")[0].split("-")[0]  # strip mods
                faces = int(faces_s)
                bonus_s = right[len(faces_s):]  # "+3" or "-1" or ""
                new_faces = max(1, int(faces * tier_factor))
                scaled["dice"] = f"{n}d{new_faces}{bonus_s}"
            except (ValueError, IndexError):
                pass
        # Duration scaling
        if "duration_ticks" in scaled:
            try:
                scaled["duration_ticks"] = int(int(scaled["duration_ticks"]) * tier_factor)
            except (ValueError, TypeError):
                pass
        # Modifier scaling
        if "modifier" in scaled:
            try:
                scaled["modifier"] = int(int(scaled["modifier"]) * tier_factor)
            except (ValueError, TypeError):
                pass
        return scaled

    def get_ticks_until_ready(self, caster_id: str) -> int:
        return ticks_until_ready(self._tag_store, caster_id, self._current_tick)

    # ---------- Codex learn API (slice 3) ----------

    def load_player_codex(self, entity_id: str) -> CodexData:
        """Carrega o codex persistido do player. Se não existe, retorna o default v0.2."""
        codex = load_codex(self._live_root, entity_id)
        # v0.2 default: todos verbos + 6 elem t1 + 3 adverbs são grátis
        # (slice 3: codex vazio no disco = "v0.2 free" mode)
        # Se codex está vazio, popula com defaults
        if not any([codex.known_verbs, codex.known_elements,
                    codex.known_adverbs, codex.known_fusions]):
            for v in CANONICAL_VERBS:
                codex.known_verbs.add(v)
            for elem_key in self.elements.all_keys():
                if elem_key.endswith(".t1"):
                    codex.known_elements.add(elem_key)
            for adv in self.adverbs.all_keys():
                codex.known_adverbs.add(adv)
        return codex

    def save_player_codex(self, entity_id: str, codex: CodexData) -> None:
        save_codex(self._live_root, entity_id, codex)

    def learn_codex_entry(
        self, caster_id: str, codex_type: str, target: str,
        inventory_items: list[dict] | None = None,
    ) -> dict[str, Any]:
        """Aprende `target` no codex do player. Consome catalisador se necessário.

        Args:
            caster_id: entity_id do player
            codex_type: "verb" | "element" | "adverb" | "fusion"
            target: o que aprender ("cast", "ignis.t2", "cast.ignis.aer.target", ...)
            inventory_items: lista de items do inventário (procura catalisador)

        Returns:
            {"ok": bool, "reason": str, **params}
        """
        codex = self.load_player_codex(caster_id)
        if codex.is_known(codex_type, target):
            return {
                "ok": False, "reason": "already_known",
                "codex_type": codex_type, "target": target,
            }
        # Verifica se precisa catalisador
        catalyst_vnum = need_catalyst(codex_type, target)
        if catalyst_vnum is not None:
            if not inventory_items or not has_catalyst_in_inventory(inventory_items, catalyst_vnum):
                return {
                    "ok": False, "reason": "missing_catalyst",
                    "codex_type": codex_type, "target": target,
                    "catalyst": catalyst_vnum,
                }
            # Consome catalisador do inventário
            ok, new_items = _consume_catalyst(inventory_items, catalyst_vnum)
            if not ok:
                return {
                    "ok": False, "reason": "consume_failed",
                    "catalyst": catalyst_vnum,
                }
            # Aplica inventário atualizado
            from yggdrasil import inventory as inv_mod
            from yggdrasil import component as component_mod
            from yggdrasil.component import Component
            inv_comp = component_mod.get(self._tag_store, caster_id, "Inventory")
            if inv_comp is not None:
                inv_comp.tags["items"] = json.dumps(new_items, ensure_ascii=False)
                component_mod.attach(self._tag_store, caster_id, inv_comp)
        # Aprende
        result = learn(codex, codex_type, target)
        if result.get("ok"):
            self.save_player_codex(caster_id, codex)
        return result

    # ---------- Internals ----------

    async def _on_study_attempt(self, event: dict) -> None:
        """Handler de `study_attempt`. Aprende verb/element/adverb/fusion, consome catalisador."""
        from yggdrasil import inventory as inv_mod
        payload = event.get("payload", {})
        caster_id = payload.get("caster") or event.get("source")
        codex_type = payload.get("codex_type", "")
        target = payload.get("target", "")
        if not caster_id or not codex_type or not target:
            await self._study_fail(caster_id or "?", "missing_params")
            return
        # Pega inventário atual
        inv_data = inv_mod.Inventory._inv(self._tag_store, caster_id)
        inventory_items: list[dict] = []
        if inv_data is not None:
            inventory_items = list(inv_data.get("items", []))
        # Learn (com consume de catalisador)
        result = self.learn_codex_entry(
            caster_id=caster_id,
            codex_type=codex_type,
            target=target,
            inventory_items=inventory_items,
        )
        # Emite evento de resultado
        await self._bus.emit({
            "type": "study_result",
            "source": self.name,
            "caster": caster_id,
            "tick": self._current_tick,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "priority": "normal",
            "payload": {
                **result,
                "codex_type": codex_type,
                "target": target,
            },
        })
        if result.get("ok"):
            log.info(
                "study: %s aprendeu %s=%s",
                caster_id, codex_type, target,
            )
        else:
            log.debug(
                "study_fail: %s reason=%s",
                caster_id, result.get("reason"),
            )

    async def _study_fail(self, caster_id: str, reason: str) -> None:
        await self._bus.emit({
            "type": "study_result",
            "source": self.name,
            "caster": caster_id,
            "tick": self._current_tick,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "priority": "normal",
            "payload": {"ok": False, "reason": reason},
        })

    async def _on_cast_attempt(self, event: dict) -> None:
        """Handler de `cast_attempt`. Resolve, valida, aplica."""
        payload = event.get("payload", {})
        caster_id = payload.get("caster") or event.get("source")
        raw_input = payload.get("raw_input", "")
        if not caster_id or not raw_input:
            log.warning("cast_attempt sem caster/input: %r", event)
            return

        # Parse
        args = raw_input.split()
        verb, elements_raw, adverb_raw, target_name = parse_cast_input(args)
        if verb is None:
            await self._fail(caster_id, "usage", raw=raw_input)
            return
        if not elements_raw:
            await self._fail(caster_id, "no_elements", raw=raw_input)
            return

        # Inferência: se a última palavra não resolve como element conhecido
        # mas o resto sim, trata a última como target implícito
        # (atalho: "cast ignis espectro" → "cast ignis no alvo espectro")
        if len(elements_raw) >= 2 and not target_name:
            last = elements_raw[-1]
            if self.elements.resolve(last) is None:
                # Tenta o resto como elementos
                candidate = parse_cast_input(args[:-1] + ["no", "alvo", last])
                if candidate[0] is not None and len(candidate[1]) >= 1 and candidate[3] == last:
                    verb, elements_raw, adverb_raw, target_name = candidate

        # Slice 2: codex vem do PlayerSession (passado via payload opcional).
        # Por enquanto, fallback: codex vazio (nenhuma fusão conhecida).
        codex_fusions = payload.get("codex_fusions")
        known_fusions = set(codex_fusions) if codex_fusions is not None else set()

        # Resolve (passa known_fusions + fizzle_chance)
        resolved = resolve_spell(
            verb=verb,
            elements_raw=elements_raw,
            adverb_raw=adverb_raw,
            element_reg=self.elements,
            adverb_reg=self.adverbs,
            effects=self.effects,
            known_fusions=known_fusions,
            fizzle_chance_3plus=self.fizzle_chance_3plus,
        )
        if not resolved.get("ok"):
            await self._fail(
                caster_id,
                resolved.get("reason", "unknown"),
                **{
                    k: v for k, v in resolved.items()
                    if k not in ("ok", "reason", "primary", "additional",
                                 "primary_effect", "additional_effects",
                                 "adverb", "fizzle_chance", "unstudied")
                },
            )
            return

        # Dados resolvidos
        primary: Element = resolved["primary"]
        additional: list[Element] = resolved["additional"]
        adv: Adverb = resolved["adverb"]
        primary_effect: dict = resolved["primary_effect"]
        additional_effects: list[dict] = resolved["additional_effects"]
        spell_key: str = resolved["spell_key"]
        fizzle_chance: float = resolved["fizzle_chance"]
        unstudied: bool = resolved["unstudied"]

        # Magias ofensivas não devem ferir o próprio conjurador quando o
        # jogador omite o advérbio. Para preservar a gramática curta do MUD,
        # escolhemos o primeiro mob hostil vivo na mesma sala; se não houver
        # alvo, falhamos antes de consumir MP.
        if (
            primary_effect.get("kind") in {"damage", "debuff"}
            and adv.scope == "caster"
            and not target_name
        ):
            target_name = self._nearest_hostile_target(caster_id)
            target_adv = self.adverbs.resolve("target")
            if not target_name or target_adv is None:
                await self._fail(caster_id, "no_target")
                return
            adv = target_adv
            spell_key = f"{spell_key.rsplit('.', 1)[0]}.{adv.key}"

        # Custo (verb_base + todos os elementos, com stacking)
        cost = self.get_cost(verb, [primary] + additional, adv)
        cd = self.get_cooldown(cost)
        from engines.izanami.spheres import get_sphere_bonuses
        cooldown_reduction = float(get_sphere_bonuses(caster_id).get("cooldown_reduction", 0.0))
        if cd > 0 and cooldown_reduction > 0:
            cd = max(1, int(round(cd * (1.0 - cooldown_reduction))))

        # === PRÉ-VALIDAÇÃO: target existe? (antes de gastar MP) ===
        # Padrão MUD: cast sem alvo válido = erro, MP NÃO gasto.
        if adv.key == "target" and target_name:
            pre_id, _ = self._resolve_target(
                caster_id, target_name, adv,
                allow_remote_player=bool(primary_effect.get("target_remote_player", False)),
            )
            if not pre_id:
                await self._fail(
                    caster_id, "no_target",
                    target_name=target_name,
                )
                return

        required_room = str(primary_effect.get("required_room", "")).strip()
        if required_room:
            from yggdrasil import position as pos_mod
            if pos_mod.get_position(self._tag_store, caster_id) != required_room:
                await self._fail(caster_id, "required_location", required_room=required_room)
                return

        # Valida caster (MP + cd)
        ok, reason = self.can_caster_cast(caster_id, spell_key, cd)
        if not ok:
            if reason == "no_mana":
                await self._fail(
                    caster_id, "no_mana",
                    have=get_mp(self._tag_store, caster_id),
                    cost=cost,
                )
            elif reason == "on_cooldown":
                await self._fail(
                    caster_id, "on_cooldown",
                    ticks=self.get_ticks_until_ready(caster_id),
                )
            elif reason == "silenced":
                await self._fail(caster_id, "silenced")
            else:
                await self._fail(caster_id, reason or "cannot_cast")
            return

        # Consome MP e marca cooldown (acontece ANTES do fizzle check,
        # conforme design: "fizzle consome MP, sem efeito")
        if not spend_mp(self._tag_store, caster_id, cost):
            await self._fail(caster_id, "no_mana",
                             have=get_mp(self._tag_store, caster_id), cost=cost)
            return
        mark_cast(self._tag_store, caster_id, self._current_tick, spell_key, cooldown_ticks=cd)

        # Fizzle check (slice 2)
        fizzled = False
        if unstudied or (fizzle_chance > 0 and random.random() < fizzle_chance):
            fizzled = True

        if fizzled:
            flavor_key = f"hecate.fizzle.flavor_{random.randint(1, FIZZLE_FLAVOR_COUNT)}"
            await self._bus.emit({
                "type": "spell_failed",
                "source": self.name,
                "caster": caster_id,
                "tick": self._current_tick,
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "priority": "normal",
                "payload": {
                    "reason": "fizzle",
                    "unstudied": unstudied,
                    "fizzle_chance": fizzle_chance,
                    "flavor_key": flavor_key,
                    "spell_key": spell_key,
                    "verb": verb,
                    "mp_cost": cost,
                },
            })
            log.info(
                "spell_fizzle: %s → %s (unstudied=%s, chance=%.2f)",
                caster_id, spell_key, unstudied, fizzle_chance,
            )
            return

        # Sucesso: tier_factor do primary (slice 4: t2/t3 ativo)
        tier = primary.tier
        tier_factor = float(self._config.get("tier_factor", {}).get(f"t{tier}", 1.0))

        # Resolve target_id (engine-side, padrão MUD: Discworld/MUME).
        # Nota: target_name_pt é desempacotado mas não usado aqui — o handler
        # (player.py) usa o `target_name` original do payload. Mantido pra
        # extensibilidade (slice 5+ pode usar PT name pra mensagens).
        target_id, _target_name_pt = self._resolve_target(
            caster_id, target_name, adv,
            allow_remote_player=bool(primary_effect.get("target_remote_player", False)),
        )

        # Se user deu target_name explícito mas engine não resolveu (= mob não existe),
        # falha com no_target. Discworld/MUDE-style: cast sem alvo válido = erro, MP não gasto.
        if target_name and not target_id and adv.key == "target":
            await self._fail(
                caster_id, "no_target",
                target_name=target_name,
            )
            return

        target_ids = self._targets_for_scope(
            caster_id, target_id, adv, primary_effect.get("kind", ""),
        )

        # Slice 4: save roll (se effect tem save_type)
        save_type = primary_effect.get("save_type")
        save_roll_info: dict[str, Any] | None = None
        save_negated = False
        if save_type and target_id:
            from .save_throw import saving_throw_with_tag_store
            saved = saving_throw_with_tag_store(
                self._tag_store, target_id, save_type,
                modifier=0, rng=self._rng,
            )
            save_negated = saved and bool(primary_effect.get("save_negates", False))
            save_roll_info = {
                "save_type": save_type,
                "saved": saved,
                "negated": save_negated,
            }
            log.info(
                "save: %s vs %s → saved=%s negated=%s",
                caster_id, save_type, saved, save_negated,
            )

        # Slice 4: aplica tier_factor ao effect (scale damage dice, duration, modifier)
        scaled_effect = self._scale_effect_by_tier(primary_effect, tier_factor)

        # Slice E3: aplica moon_modifier (Jordh) — Vael full amplifica potency
        moon_modifier, moon_state = self._get_moon_modifier()
        if moon_modifier != 1.0:
            # Aplica ao dice do scaled_effect (mantém tier_factor acumulado)
            dice_str = scaled_effect.get("dice")
            if dice_str and "d" in dice_str:
                try:
                    left, right = dice_str.split("d", 1)
                    n = int(left) if left else 1
                    faces_s = right.split("+")[0].split("-")[0]
                    faces = int(faces_s)
                    bonus_s = right[len(faces_s):]
                    new_faces = max(1, int(round(faces * moon_modifier)))
                    scaled_effect = dict(scaled_effect)
                    scaled_effect["dice"] = f"{n}d{new_faces}{bonus_s}"
                except (ValueError, IndexError):
                    pass
            log.info(
                "hecate: moon_modifier=%.2f (Vael phase=%s) → spell=%s",
                moon_modifier, (moon_state or {}).get("vael", {}).get("phase", "?"),
                spell_key,
            )

        # Resolve lore (engine-side: engine conhece mundo, escolhe o i18n key).
        # O handler (player.py) faz pick + render com cores. Aqui só decide
        # qual template usar baseado em (elementos, adverb, outcome).
        all_elements = [primary.element] + [e.element for e in additional]
        from .lore import pick_lore
        outcome_for_lore = "save" if (save_roll_info and save_roll_info.get("saved")) else "hit"
        lore_key, lore_color, lore_params = pick_lore(
            all_elements, adv.key, outcome_for_lore, self._data_root,
        )

        await self._bus.emit({
            "type": "spell_cast",
            "source": self.name,
            "caster": caster_id,
            "target": target_id,
            "tick": self._current_tick,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "priority": "normal",
            "payload": {
                "spell_key": spell_key,
                "verb": verb,
                "element": primary.element,
                "element_word": primary.name_en,
                "element_word_pt": primary.name_pt,
                "tier": tier,
                "tier_factor": tier_factor,
                "scope": adv.key,
                "effect_kind": scaled_effect.get("kind"),
                "effect": scaled_effect,
                "additional_effects": additional_effects,
                "additional_elements": [
                    {"word": e.name_en, "word_pt": e.name_pt, "tier": e.tier}
                    for e in additional
                ],
                "mp_cost": cost,
                "cooldown_ticks": cd,
                "target_name": target_name,
                "targets": target_ids,
                "save": save_roll_info,
                "lore_key": lore_key,
                "lore_color": lore_color,
                "lore_params": lore_params,
                "moon_modifier": moon_modifier,
            },
        })
        log.info(
            "spell_cast: %s → %s (%s t%d + %d add, %s, %d MP, cd=%d)",
            caster_id, spell_key, primary.element, tier,
            len(additional), adv.key, cost, cd,
        )

    def _nearest_hostile_target(self, caster_id: str) -> str | None:
        """Retorna um alvo hostil vivo na sala do caster, se houver."""
        from yggdrasil import position as pos_mod

        caster_room = pos_mod.get_position(self._tag_store, caster_id)
        if not caster_room:
            return None
        for entity_id in sorted(self._tag_store.entities()):
            if entity_id == caster_id:
                continue
            if pos_mod.get_position(self._tag_store, entity_id) != caster_room:
                continue
            mob = component.get(self._tag_store, entity_id, "Mob")
            health = component.get(self._tag_store, entity_id, "Health")
            if mob and bool(mob.get("is_hostile", False)) and health and int(health.get("hp", 0)) > 0:
                return entity_id
        return None

    def _targets_for_scope(
        self,
        caster_id: str,
        target_id: str | None,
        adv: Adverb,
        effect_kind: str,
    ) -> list[str]:
        """Expande o escopo da magia para entidades vivas do mundo."""
        if adv.scope != "room":
            return [target_id] if target_id else []

        from yggdrasil import position as pos_mod

        room = pos_mod.get_position(self._tag_store, caster_id)
        if not room:
            return []
        targets: list[str] = []
        for entity_id in self._tag_store.entities():
            if pos_mod.get_position(self._tag_store, entity_id) != room:
                continue
            health = component.get(self._tag_store, entity_id, "Health")
            if not health or int(health.get("hp", 0)) <= 0:
                continue
            if effect_kind in {"damage", "debuff"} and entity_id == caster_id:
                continue
            targets.append(entity_id)
        return targets

    def _resolve_target(
        self, caster_id: str, target_name: str | None, adv: Adverb,
        *, allow_remote_player: bool = False,
    ) -> tuple[str | None, str | None]:
        """Resolve target_id (entity_id) do target_name.

        Padrão MUD (Discworld/MUME-style): engine-side resolution.
        - adv.scope="caster" → target_id = caster_id (self-cast)
        - adv.scope="single" + target_name → resolve via mob_loader no room do caster
        - adv.scope="room" → target_id = None (afeta todos no room, slice 5+)

        Returns:
            (target_id, target_name_pt) ou (None, None) se não resolveu.
            target_id é entity_id (vnum) ou caster_id (self).
            target_name_pt é o nome PT pra mensagens de feedback (do mob blueprint).

        Sem mob_loader: fallback v0.2 (retorna target_name como entity_id) — test-friendly.
        """
        if adv.scope == "caster":
            return caster_id, None
        if adv.scope == "single" and target_name:
            # Engine-side resolution: procura mob no room do caster
            if self._mob_loader is not None:
                from yggdrasil import position as pos_mod
                caster_room = pos_mod.get_position(self._tag_store, caster_id)
                if caster_room:
                    from commands._helpers import parse_ordinal
                    ordinal, target_query = parse_ordinal(target_name)
                    mob = self._mob_loader.find_by_name(caster_room, target_query)
                    if mob is not None:
                        vnum = mob.get("vnum")
                        name_pt = mob.get("name", {}).get("pt") or mob.get("name", {}).get("en") or target_query
                        # O loader encontra o *blueprint*. Ares, porém, só
                        # aceita a entidade runtime que possui Health. Em
                        # populações recorrentes os dois IDs diferem; enviar o
                        # VNUM aqui fazia a magia parecer visualmente correta,
                        # mas sem dano nem evento de morte.
                        from yggdrasil.mob_spawn import is_mob_alive, mob_instances_in_room
                        candidates = [
                            entity_id for entity_id in mob_instances_in_room(self._tag_store, caster_room, str(vnum))
                            if is_mob_alive(self._tag_store, entity_id)
                        ]
                        if len(candidates) >= ordinal:
                            return candidates[ordinal - 1], name_pt
                        for entity_id in candidates:
                            if is_mob_alive(self._tag_store, entity_id):
                                return entity_id, name_pt
                        return None, name_pt
            if allow_remote_player and self._session_registry is not None:
                query = target_name.casefold()
                for session in self._session_registry.all():
                    entity_id = str(getattr(session, "entity_id", ""))
                    web_session = getattr(session, "web_session", None)
                    display_name = str(web_session.get("displayName", "")) if isinstance(web_session, dict) else ""
                    if query in {entity_id.casefold(), display_name.casefold()}:
                        return entity_id, display_name or entity_id
            if self._mob_loader is not None:
                # Nenhum alvo local nem jogador remoto permitido respondeu.
                return None, target_name
            # Fallback sem mob_loader: assume target_name já é entity_id (v0.2 behavior)
            return target_name, target_name
        # room scope: target_id None (Ares vai iterar todos do room)
        return None, target_name

    # ---------- SpellEffect (DoT/buff) bookkeeping (slice 5) ----------

    async def _tick_spell_effects(self, tick_number: int) -> None:
        """Tick-down SpellEffect components, aplica DoT, remove expirados.

        SpellEffect (anexado por Ares em `spell_cast` handler):
            {
              "spell_key": str,
              "source": caster_id,
              "kind": "debuff" | "buff",
              "damage_dice": "1d4" | None,
              "damage_type": "fire" | ...,
              "buff_kind": "fire_shield" | None,
              "ticks_remaining": int,
              "applied_at_tick": int,
            }

        Side effects:
            - Emite `damage` event com `via: "dot"` e `spell_key`
            - Aplica HP ao target (Hécate aplica direto, Ares é event consumer)
            - Emite `effect_expired` event pra UI/cleanup
            - Remove o effect (e o componente se vazio) ao expirar
        """
        for entity_id in list(self._tag_store.entities()):
            raw = self._tag_store.get(entity_id, "component.SpellEffect", None)
            if not raw:
                continue
            try:
                effects = json.loads(raw) if isinstance(raw, str) else list(raw)
            except (json.JSONDecodeError, TypeError):
                continue
            if not effects:
                continue
            new_effects: list[dict] = []
            for eff in effects:
                ticks_left = int(eff.get("ticks_remaining", 0)) - 1
                # Aplica DoT se aplicável
                if eff.get("damage_dice") and eff.get("kind") == "debuff":
                    # Pula DoT se o target está morto (HP=0). Sem isso, o effect
                    # fica pingando death events tick após tick e o player ganha
                    # XP duplicado — exploit de farm de XP.
                    # Nota: usamos só Health.hp > 0 (não is_mob_alive) porque
                    # SpellEffect pode estar anexado a alvos sem Mob component.
                    target_hp = 0
                    if component.has(self._tag_store, entity_id, "Health"):
                        health = component.get(self._tag_store, entity_id, "Health")
                        target_hp = int(health.get("hp", 0)) if health else 0
                    if target_hp <= 0:
                        # Effect morre junto com o dono — emite expired pra UI
                        # cleanup mas NÃO reaplica em new_effects.
                        await self._bus.emit({
                            "type": "effect_expired",
                            "source": self.name,
                            "target": entity_id,
                            "tick": tick_number,
                            "timestamp": datetime.now(timezone.utc).isoformat(),
                            "priority": "low",
                            "payload": {
                                "spell_key": eff.get("spell_key", "?"),
                                "kind": eff.get("kind", "?"),
                                "reason": "target_died",
                            },
                        })
                        log.debug(
                            "spell_effect skipped (target dead): %s → %s",
                            entity_id, eff.get("spell_key", "?"),
                        )
                        continue
                    # Reaproveita roll_dice do Ares (função pura, sem ciclo).
                    from engines.ares.damage import roll_dice
                    raw_dmg = roll_dice(str(eff["damage_dice"]))
                    # Aplica HP direto no target (não dependemos do Ares pra isso)
                    new_hp: int | None = None
                    if component.has(self._tag_store, entity_id, "Health"):
                        health = component.get(self._tag_store, entity_id, "Health")
                        current_hp = int(health.get("hp", 0)) if health else 0
                        new_hp = max(0, current_hp - raw_dmg)
                        component.attach(
                            self._tag_store, entity_id,
                            Component(
                                name="Health",
                                tags={**health.tags, "hp": new_hp},
                            ),
                        )
                        if new_hp <= 0:
                            await self._bus.emit({
                                "type": "death",
                                "source": self.name,
                                "target": entity_id,
                                "tick": tick_number,
                                "timestamp": datetime.now(timezone.utc).isoformat(),
                                "priority": "high",
                                "payload": {
                                    "entity": entity_id,
                                    "killer": eff.get("source", "?"),
                                    "via": "dot",
                                },
                            })
                    await self._bus.emit({
                        "type": "damage",
                        "source": self.name,
                        "target": entity_id,
                        "tick": tick_number,
                        "timestamp": datetime.now(timezone.utc).isoformat(),
                        "priority": "normal",
                        "payload": {
                            "attacker": eff.get("source", "?"),
                            "defender": entity_id,
                            "amount": raw_dmg,
                            "raw": raw_dmg,
                            "damage_type": str(eff.get("damage_type", "true")),
                            "armor_absorbed": 0,
                            "new_hp": new_hp,
                            "via": "dot",
                            "spell_key": eff.get("spell_key", "?"),
                        },
                    })
                if ticks_left > 0:
                    eff["ticks_remaining"] = ticks_left
                    new_effects.append(eff)
                else:
                    await self._bus.emit({
                        "type": "effect_expired",
                        "source": self.name,
                        "target": entity_id,
                        "tick": tick_number,
                        "timestamp": datetime.now(timezone.utc).isoformat(),
                        "priority": "low",
                        "payload": {
                            "spell_key": eff.get("spell_key", "?"),
                            "kind": eff.get("kind", "?"),
                        },
                    })
                    log.info(
                        "spell_effect expired: %s → %s",
                        entity_id, eff.get("spell_key", "?"),
                    )
            if new_effects:
                self._tag_store.set(
                    entity_id, "component.SpellEffect",
                    json.dumps(new_effects, ensure_ascii=False),
                )
            else:
                self._tag_store.delete(entity_id, "component.SpellEffect")

    async def _fail(self, caster_id: str, reason: str, **params) -> None:
        await self._bus.emit({
            "type": "spell_failed",
            "source": self.name,
            "caster": caster_id,
            "tick": self._current_tick,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "priority": "normal",
            "payload": {
                "reason": reason,
                **params,
            },
        })
        log.debug("spell_failed: %s reason=%s params=%s", caster_id, reason, params)

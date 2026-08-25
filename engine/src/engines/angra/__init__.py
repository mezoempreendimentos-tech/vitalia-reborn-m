"""AngraEngine — motor de gather (coleta) e craft (forja/cozinha).

Nome em honra a Angra Mainyu (zoroastrismo) — o destruidor/transformador.
No Yggdrasil, Angra DESTRÓI a forma original dos materiais e CRIA
algo novo: a "dança destrutiva" da craft.

Cobre (v0.1.1):
    - Gather: coletar materials de nodes (tangerina, water, etc) e skin de corpses
    - Craft: recipes com template narrativo, dedup automático de materials
    - Skill check (d100 vs skill) com XP por uso
    - Skill cap 100, level cap 100, remort (zera level, +1 ascension_point)
    - Inventário (body + containers) com regra de "container dentro consome slots"
    - Recipe scrolls (study <pergaminho> pra aprender recipe)
    - Multi-step craft stateful (select recipe → select slots → confirm)
    - Cooking intermediário (raw food material + cooked crafted food)
    - Effects dinâmicos por slot (compute_dynamic_effects, com quality_bonus opcional)

Roadmap (v0.2+):
    - Quality tier efetivo (Mithrill vs Cobre) — bota `quality` nos materials
      e o `slot_quality_bonus` da recipe já aplica automaticamente.
"""
from __future__ import annotations

import logging
import json
import random
import uuid
import time
from datetime import datetime, timezone
from typing import Any

from yggdrasil.bus import EventBus
from yggdrasil.tag_store import TagStore
from shared.live_state import load_json, save_json

from .craft import try_craft
from .quality import BY_KEY, apply_quality_to_recipe_effects, decorate_name, quality_metadata, roll_normal, validate_divine_grant
from .gather import try_gather, try_skin
from .skill_check import skill_check

log = logging.getLogger("yggdrasil.engines.angra")


class Angra:
    """Motor de gather + craft."""

    name = "angra"

    def __init__(
        self,
        config: dict[str, Any],
        bus: EventBus,
        tag_store: TagStore,
        node_loader=None,
        mob_loader=None,
        material_loader=None,
        object_loader=None,
        recipe_loader=None,
    ) -> None:
        self._bus = bus
        self._tag_store = tag_store
        self._node_loader = node_loader
        self._mob_loader = mob_loader
        self._material_loader = material_loader
        self._object_loader = object_loader
        self._recipe_loader = recipe_loader
        # Jordh (engine world state) — injetado via set_jordh() pós-load (Slice E3).
        # Quando None, gather não aplica moon modifier.
        self._jordh: Any = None
        self._quality_rng = random.random
        self.xp_per_success: int = int(config.get("xp_per_success", 3))
        self.xp_per_critical: int = int(config.get("xp_per_critical", 6))
        self.xp_per_narrow: int = int(config.get("xp_per_narrow", 1))

    async def on_start(self) -> None:
        log.info("Angra iniciado (xp=%d/%d/%d)", self.xp_per_success, self.xp_per_critical, self.xp_per_narrow)

    async def on_stop(self) -> None:
        log.info("Angra parando")

    async def on_tick(self, tick_number: int) -> None:
        """Expira corrupções ambientais sem depender de uma sessão conectada."""
        self._process_admin_grants()
        now = time.time()
        for entity_id in self._tag_store.entities():
            amount = int(self._tag_store.get(entity_id, "component.AngraCorruption.amount", 0) or 0)
            expires_at = float(self._tag_store.get(entity_id, "component.AngraCorruption.expires_at", 0) or 0)
            if amount <= 0 or expires_at <= 0 or expires_at > now:
                continue
            self._clear_corruption(entity_id)
            await self._bus.emit({
                "type": "angra_corruption_expired",
                "source": self.name,
                "actor": entity_id,
                "tick": int(tick_number),
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "priority": "normal",
                "payload": {"previous_amount": amount},
            })

    async def on_event(self, event: dict) -> None:
        """Aceita aplicações ambientais de corrupção por outros motores."""
        if event.get("type") != "angra_corruption_apply":
            return None
        payload = event.get("payload") or {}
        target_id = str(payload.get("target") or event.get("actor") or "")
        if not target_id:
            return None
        result = self.apply_corruption(
            target_id,
            amount=int(payload.get("amount", 0) or 0),
            duration_seconds=int(payload.get("duration_seconds", 0) or 0),
            source=str(payload.get("source", event.get("source", "world"))),
        )
        if result.get("applied"):
            await self.emit_corruption(target_id, result, tick=int(event.get("tick", 0) or 0))
        return None

    def _clear_corruption(self, entity_id: str) -> None:
        for key in (
            "component.AngraCorruption.amount",
            "component.AngraCorruption.expires_at",
            "component.AngraCorruption.source",
            "component.States.corrupted",
        ):
            self._tag_store.delete(entity_id, key)

    def apply_corruption(
        self,
        entity_id: str,
        *,
        amount: int,
        duration_seconds: int,
        source: str = "angra",
        now: float | None = None,
    ) -> dict[str, Any]:
        """Aplica corrupção ambiental persistente e limitada a 100 pontos.

        A corrupção reduz a resistência efetiva na trilha única de Ares. Os
        dados vivem em tags escalares para serem salvos no estado da personagem
        e sobreviverem a reconexões sem exigir um segundo formato de debuff.
        """
        applied_amount = max(0, int(amount))
        # A Lua Velada cheia e as estações hostis alteram a pressão da
        # corrupção por meio do snapshot único de Jörð.
        raw_calendar = self._tag_store.get("WORLD", "jordh.calendar", "{}")
        try:
            calendar = json.loads(raw_calendar) if isinstance(raw_calendar, str) else {}
            influence = float((calendar.get("influences") or {}).get("corruption_multiplier", 1.0))
        except (TypeError, ValueError, json.JSONDecodeError):
            influence = 1.0
        applied_amount = max(0, int(round(applied_amount * influence)))
        from engines.izanami.spheres import get_sphere_bonuses
        courage = float(get_sphere_bonuses(entity_id).get("corruption_resistance", 0.0))
        if courage > 0:
            applied_amount = max(0, int(round(applied_amount * (1.0 - courage))))
        duration = max(0, int(duration_seconds))
        if not entity_id or applied_amount <= 0 or duration <= 0:
            return {"applied": False, "amount": 0}
        now = time.time() if now is None else float(now)
        previous = int(self._tag_store.get(entity_id, "component.AngraCorruption.amount", 0) or 0)
        previous_expiry = float(self._tag_store.get(entity_id, "component.AngraCorruption.expires_at", 0) or 0)
        total = min(100, previous + applied_amount)
        expires_at = max(previous_expiry, now + duration)
        self._tag_store.set(entity_id, "component.AngraCorruption.amount", total)
        self._tag_store.set(entity_id, "component.AngraCorruption.expires_at", expires_at)
        self._tag_store.set(entity_id, "component.AngraCorruption.source", source[:80])
        self._tag_store.set(entity_id, "component.States.corrupted", True)
        return {
            "applied": True,
            "amount": total,
            "added": total - previous,
            "expires_at": int(expires_at),
            "source": source[:80],
        }

    async def emit_corruption(
        self,
        actor_id: str,
        result: dict[str, Any],
        *,
        tick: int = 0,
        context: dict[str, Any] | None = None,
    ) -> None:
        """Publica a aplicação somente depois de a tag persistente ser confirmada."""
        if not result.get("applied"):
            return
        await self._bus.emit({
            "type": "angra_corruption_applied",
            "source": self.name,
            "actor": actor_id,
            "tick": int(tick),
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "priority": "normal",
            "payload": {**result, **(context or {})},
        })

    async def emit_result(
        self,
        event_type: str,
        actor_id: str,
        result: dict[str, Any],
        *,
        tick: int = 0,
        context: dict[str, Any] | None = None,
    ) -> None:
        """Publica uma ação bem-sucedida para Moiras, UI e futuras quests.

        A mutação de inventário continua síncrona e local. A telemetria é
        assíncrona, acontece só após sucesso e jamais redefine o resultado da
        coleta, esfolamento ou forja.
        """
        if not result.get("ok"):
            return
        payload = {
            "actor": actor_id,
            "material_vnum": result.get("material_vnum"),
            "qty": int(result.get("qty", 0) or 0),
            "yields": result.get("yields", []),
            "recipe_id": result.get("recipe_id"),
            "xp_gained": int(result.get("xp_gained", 0) or 0),
            "critical": bool(result.get("critical", False)),
            "remaining_resource": result.get("remaining_resource"),
            **(context or {}),
        }
        await self._bus.emit({
            "type": event_type,
            "source": self.name,
            "actor": actor_id,
            "tick": int(tick),
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "priority": "normal",
            "payload": payload,
        })

    # ---------- Cross-engine wiring (Slice E3) ----------

    def set_jordh(self, jordh: Any) -> None:
        """Injeta referência ao Jordh (engine de world state).

        Chamado pelo server.py pós-load. Permite Angra consultar a fase
        das luas pra aplicar yield_modifier no gather.

        Slice E3 (binding input): Dusca new → +15% gather yield.
        """
        self._jordh = jordh
        log.info("angra: jordh engine wired")

    # ---------- Gather ----------

    def gather(
        self,
        entity_id: str,
        node_vnum: str,
        current_tick: int = 0,
    ) -> dict[str, Any]:
        """Tenta coletar de um node. Retorna dict com resultado (sem side-effect de emit).

        Keys: ok, reason, material_vnum, qty, xp_gained, leveled_up, remaining_resource.
        Em erro: ok=False + reason (+ params pra tradução i18n no angra.py).
        """
        return try_gather(
            self._tag_store, entity_id, node_vnum,
            node_loader=self._node_loader,
            material_loader=self._material_loader,
            object_loader=self._object_loader,
            skill_check_fn=skill_check,
            xp_per_success=self.xp_per_success,
            xp_per_critical=self.xp_per_critical,
            xp_per_narrow=self.xp_per_narrow,
            current_tick=current_tick,
            jordh=self._jordh,
        )

    def skin(
        self,
        entity_id: str,
        mob_vnum: str,
        current_tick: int = 0,
        corpse_id: str = "",
    ) -> dict[str, Any]:
        """Tenta esfolar um mob morto (chamado pelo player via corpse).

        Args:
            corpse_id: entity_id do corpse específico (binding 2026-08-24).
                Sem ele, skin não tem contador e falha se o blueprint não
                tiver skin_count explícito.
        """
        return try_skin(
            self._tag_store, entity_id, mob_vnum,
            corpse_id=corpse_id,
            mob_loader=self._mob_loader,
            material_loader=self._material_loader,
            object_loader=self._object_loader,
            skill_check_fn=skill_check,
            xp_per_success=self.xp_per_success,
            xp_per_critical=self.xp_per_critical,
            xp_per_narrow=self.xp_per_narrow,
            current_tick=current_tick,
        )

    # ---------- Craft ----------

    def list_recipes(self, entity_id: str) -> list[dict[str, Any]]:
        """Lista as recipes conhecidas pelo player."""
        from yggdrasil import skills as skills_mod
        recipe_refs = skills_mod.list_known_recipes(self._tag_store, entity_id)
        out = []
        seen: set[str] = set()
        for recipe_ref in recipe_refs:
            r = self._recipe_loader.get(recipe_ref) if self._recipe_loader else None
            if r is not None:
                vnum = str(r.get("vnum") or r.get("id") or recipe_ref)
                if vnum in seen:
                    continue
                seen.add(vnum)
                out.append(r)
        return out

    def craft(
        self,
        entity_id: str,
        recipe_vnum: str,
        slot_choices: dict[str, str],
        current_room: str,
        style_id: str | None = None,
    ) -> dict[str, Any]:
        """Tenta craftar uma recipe com os materials escolhidos pelo player.

        slot_choices: {slot_name: material_vnum}
        current_room: vnum da sala atual (pra checar station)
        """
        controls = self._quality_controls()
        return try_craft(
            self._tag_store, entity_id, recipe_vnum, slot_choices, current_room, style_id,
            node_loader=self._node_loader,
            recipe_loader=self._recipe_loader,
            material_loader=self._material_loader,
            object_loader=self._object_loader,
            skill_check_fn=skill_check,
            xp_per_success=self.xp_per_success,
            xp_per_critical=self.xp_per_critical,
            xp_per_narrow=self.xp_per_narrow,
            quality_rng=self._quality_rng,
            creator_name=entity_id,
            quality_enabled=bool(controls.get("craft", True)),
            masterpiece_enabled=bool(controls.get("masterpiece", True)),
        )

    @staticmethod
    def _quality_controls() -> dict[str, bool]:
        controls = load_json("admin/controls.json", {})
        quality = controls.get("quality", {}) if isinstance(controls, dict) else {}
        return quality if isinstance(quality, dict) else {}

    def spawn_item(self, entity_id: str, object_vnum: str, *, source: str = "world_spawn") -> dict[str, Any]:
        """Materializa um item de mundo como instância única com qualidade normal.

        Este é o ponto obrigatório para futuros baús, drops e vendedores de
        evento. Materiais empilháveis continuam no fluxo de coleta, pois sua
        qualidade é ingrediente, não uma instância de equipamento.
        """
        from yggdrasil import inventory as inv_mod
        blueprint = self._object_loader.get(object_vnum) if self._object_loader else None
        if not blueprint:
            return {"ok": False, "reason": "no_object"}
        quality = roll_normal(self._quality_rng) if self._quality_controls().get("spawn", True) else BY_KEY["common"]
        base_effects = dict(blueprint.get("effects") or {})
        effects = apply_quality_to_recipe_effects(base_effects, base_effects, quality.multiplier)
        base_name = blueprint.get("name", {}).get("pt", object_vnum)
        crafted_id = f"spawn_{uuid.uuid4().hex[:12]}"
        inv_mod.Inventory.add_crafted_item(
            self._tag_store, entity_id, crafted_id=crafted_id, vnum=object_vnum,
            name=decorate_name(base_name, quality),
            description=blueprint.get("description", {}).get("pt", ""),
            effects=effects, qty=1,
            metadata={"quality": quality_metadata(quality, source=source)},
        )
        if not inv_mod.Inventory.add_item(
            self._tag_store, entity_id, object_vnum, 1, is_stackable=False,
            target_container=None, object_loader=self._object_loader, crafted_id=crafted_id,
        ):
            inv_mod.Inventory.remove_crafted_item(self._tag_store, entity_id, crafted_id, 1)
            return {"ok": False, "reason": "no_space"}
        return {"ok": True, "crafted_id": crafted_id, "quality": quality.key, "quality_label": quality.label, "effects": effects}

    def grant_divine_item(self, entity_id: str, object_vnum: str, *, event_id: str, admin_event: bool = False) -> dict[str, Any]:
        """Concede um item Divino exclusivamente durante evento administrativo."""
        from yggdrasil import inventory as inv_mod
        try:
            quality = validate_divine_grant("divine", admin_event=admin_event)
        except PermissionError:
            return {"ok": False, "reason": "admin_event_required"}
        blueprint = self._object_loader.get(object_vnum) if self._object_loader else None
        if not blueprint or not event_id:
            return {"ok": False, "reason": "no_object_or_event"}
        base_effects = dict(blueprint.get("effects") or {})
        effects = apply_quality_to_recipe_effects(base_effects, base_effects, quality.multiplier)
        crafted_id = f"div_{uuid.uuid4().hex[:12]}"
        inv_mod.Inventory.add_crafted_item(
            self._tag_store, entity_id, crafted_id=crafted_id, vnum=object_vnum,
            name=decorate_name(blueprint.get("name", {}).get("pt", object_vnum), quality),
            description=blueprint.get("description", {}).get("pt", ""), effects=effects, qty=1,
            metadata={"quality": quality_metadata(quality, source="admin_event"), "event_id": event_id},
        )
        added = inv_mod.Inventory.add_item(
            self._tag_store, entity_id, object_vnum, 1, is_stackable=False,
            target_container=None, object_loader=self._object_loader, crafted_id=crafted_id,
        )
        return {"ok": bool(added), "reason": "ok" if added else "no_space", "crafted_id": crafted_id, "quality": quality.key, "event_id": event_id}

    def _process_admin_grants(self) -> None:
        """Processa a fila gravada pelo painel sem abrir um canal privilegiado ao jogador.

        Apenas o painel protegido pode escrever solicitações. Angra é a única
        autoridade que converte uma delas em item Divino, e só quando o alvo
        está materializado no mundo.
        """
        queue = load_json("admin/divine_grants.json", [])
        if not isinstance(queue, list) or not queue:
            return
        changed = False
        for grant in queue:
            if not isinstance(grant, dict) or grant.get("status") != "pending":
                continue
            target = str(grant.get("recipient_entity_id", ""))
            if target not in self._tag_store.entities():
                continue
            result = self.grant_divine_item(
                target, str(grant.get("object_vnum", "")), event_id=str(grant.get("event_id", "")), admin_event=True
            )
            grant["status"] = "granted" if result.get("ok") else "failed"
            grant["result"] = result
            grant["processed_at"] = int(time.time())
            changed = True
        if changed:
            save_json("admin/divine_grants.json", queue)

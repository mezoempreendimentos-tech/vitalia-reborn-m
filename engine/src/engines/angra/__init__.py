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
from typing import Any

from yggdrasil.bus import EventBus
from yggdrasil.tag_store import TagStore

from .craft import try_craft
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
        self.xp_per_success: int = int(config.get("xp_per_success", 3))
        self.xp_per_critical: int = int(config.get("xp_per_critical", 6))
        self.xp_per_narrow: int = int(config.get("xp_per_narrow", 1))

    async def on_start(self) -> None:
        log.info("Angra iniciado (xp=%d/%d/%d)", self.xp_per_success, self.xp_per_critical, self.xp_per_narrow)

    async def on_stop(self) -> None:
        log.info("Angra parando")

    async def on_tick(self, tick_number: int) -> None:
        # Angra é reativo (responde a comandos), não tem loop próprio.
        # v0.2 pode usar pra cooldown de gather per-source.
        pass

    async def on_event(self, event: dict) -> None:
        # Escuta `mob_killed` (emitido por Ares? ou detectamos via death?). v0.1: passivo.
        pass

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
    ) -> dict[str, Any]:
        """Tenta esfolar um mob morto (chamado pelo player via corpse)."""
        return try_skin(
            self._tag_store, entity_id, mob_vnum,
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
        ids = skills_mod.list_known_recipes(self._tag_store, entity_id)
        out = []
        for rid in ids:
            r = self._recipe_loader.get(rid) if self._recipe_loader else None
            if r is not None:
                out.append(r)
        return out

    def craft(
        self,
        entity_id: str,
        recipe_id: str,
        slot_choices: dict[str, str],
        current_room: str,
    ) -> dict[str, Any]:
        """Tenta craftar uma recipe com os materials escolhidos pelo player.

        slot_choices: {slot_name: material_vnum}
        current_room: vnum da sala atual (pra checar station)
        """
        return try_craft(
            self._tag_store, entity_id, recipe_id, slot_choices, current_room,
            node_loader=self._node_loader,
            recipe_loader=self._recipe_loader,
            material_loader=self._material_loader,
            object_loader=self._object_loader,
            skill_check_fn=skill_check,
            xp_per_success=self.xp_per_success,
            xp_per_critical=self.xp_per_critical,
            xp_per_narrow=self.xp_per_narrow,
        )

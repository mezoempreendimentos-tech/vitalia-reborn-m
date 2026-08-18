"""InteractionsEngine — gerencia nodes (poços, árvores, fontes) e suas
regenerações.

Na v0.1 o motor mantém um cache em memória do `current_resource` de cada
node, lido no on_start() do `data_root/world/.../nodes.json`. A cada
TICK (ou a cada N ticks), regenera recursos até o cap. Os handlers de
comando chamam `consume(vnum, amount)` para gastar o recurso do node.

O nome "interactions" é genérico e cresce organicamente: na v0.2 pode
escutar eventos `interact` e rotear para handlers especializados.
"""
from __future__ import annotations

import json
import logging
import os
import tempfile
from pathlib import Path
from typing import Any

from yggdrasil.bus import EventBus
from yggdrasil.node_loader import NodeLoader
from yggdrasil.tag_store import TagStore

log = logging.getLogger("yggdrasil.engines.interactions")


class Interactions:
    """Motor de interações com nodes (poços, árvores, fontes, etc)."""

    name = "interactions"

    def __init__(
        self,
        config: dict[str, Any],
        bus: EventBus,
        tag_store: TagStore,
        node_loader: NodeLoader | None = None,
    ) -> None:
        self._bus = bus
        self._tag_store = tag_store
        self._node_loader = node_loader
        # Cache: vnum -> {"current_resource": int, "cap": int, "regen_ticks": int,
        #                 "kind": str, "resource": str, "file_path": Path,
        #                 "node_dict": dict}
        self._state: dict[str, dict[str, Any]] = {}
        self._tick_count: int = 0
        self.interval_ticks: int = int(config.get("interval_ticks", 1))

    async def on_start(self) -> None:
        """Carrega todos os nodes do disco e inicializa o cache."""
        if self._node_loader is None:
            log.warning("interactions: sem node_loader, nada para fazer")
            return
        self._load_all_nodes()
        log.info(
            "Interactions iniciado: %d node(s) carregado(s) (interval=%d)",
            len(self._state), self.interval_ticks,
        )

    def _load_all_nodes(self) -> None:
        """Varre data_root/world/.../nodes.json e popula o cache."""
        assert self._node_loader is not None
        data_root = self._node_loader.data_root
        world_root = data_root / "world"
        if not world_root.exists():
            log.warning("interactions: %s não existe", world_root)
            return
        # Varre recursivamente procurando nodes.json
        for nodes_path in world_root.rglob("nodes.json"):
            try:
                with open(nodes_path, encoding="utf-8") as f:
                    data = json.load(f)
            except (OSError, json.JSONDecodeError) as e:
                log.error("interactions: falha ao ler %s: %s", nodes_path, e)
                continue
            for vnum, node in data.get("nodes", {}).items():
                self._register_node(vnum, node, nodes_path)

    def _register_node(self, vnum: str, node: dict[str, Any], file_path: Path) -> None:
        """Registra um node no cache."""
        # Tenta inferir o cap. Por padrão, 100.
        cap = int(node.get("current_resource_cap", 100))
        regen_ticks = int(node.get("regen_ticks", 20))
        current = int(node.get("current_resource", cap))
        self._state[vnum] = {
            "current_resource": current,
            "cap": cap,
            "regen_ticks": regen_ticks,
            "kind": node.get("kind", "unknown"),
            "resource": node.get("resource", ""),
            "file_path": file_path,
            "node_dict": node,
            "room": str(node.get("room", "")),
            "zone": self._zone_for_room(str(node.get("room", ""))),
        }

    def get_current(self, vnum: str) -> int:
        """Retorna o current_resource atual de um node, ou 0 se não existir."""
        st = self._state.get(vnum)
        if st is None:
            return 0
        return int(st["current_resource"])

    def get_state(self, vnum: str) -> dict[str, Any] | None:
        """Retorna o state completo (cap, kind, etc) de um node, ou None."""
        return self._state.get(vnum)

    def can_consume(self, vnum: str, amount: int) -> bool:
        """Retorna True se o node tem `amount` de recurso disponível."""
        st = self._state.get(vnum)
        if st is None:
            return False
        return int(st["current_resource"]) >= amount

    def consume(self, vnum: str, amount: int) -> int:
        """Gasta `amount` do recurso. Retorna o current_resource após o gasto.

        Não faz clamp em 0 — caller deve checar antes com can_consume.
        Retorna -1 se o node não existir.
        """
        st = self._state.get(vnum)
        if st is None:
            return -1
        st["current_resource"] = max(0, int(st["current_resource"]) - amount)
        return st["current_resource"]

    async def on_tick(self, tick_number: int) -> None:
        """Regenera recursos a cada N ticks."""
        self._tick_count += 1
        if self._tick_count % self.interval_ticks != 0:
            return
        for vnum, st in self._state.items():
            if int(st["current_resource"]) >= int(st["cap"]):
                continue
            # Regenera com weather modifier (default 1.0)
            weather_mult = float(st.get("_weather_multiplier", 1.0))
            # Slice 4: aplica soil multiplier (default 1.0)
            soil_mult = float(st.get("_soil_multiplier", 1.0))
            # Slice 5: aplica season multiplier (default 1.0)
            season_mult = float(st.get("_season_multiplier", 1.0))
            # Slice E1: aplica biome multiplier (default 1.0)
            biome_mult = float(st.get("_biome_multiplier", 1.0))
            # Slice E2: aplica eclipse multiplier (default 1.0)
            eclipse_mult = float(st.get("_eclipse_multiplier", 1.0))
            # Combined: weather * soil * season * biome * eclipse
            combined = (weather_mult * soil_mult * season_mult
                        * biome_mult * eclipse_mult)
            # Cast pra int (regen é discreto); modifier 0.5 → 0 regen/tick
            regen_amount = max(0, int(round(1 * combined)))
            if regen_amount == 0:
                continue
            st["current_resource"] = min(
                int(st["cap"]),
                int(st["current_resource"]) + regen_amount,
            )
            if st["current_resource"] == st["cap"]:
                log.debug(
                    "interactions: node %s regerou completamente (%d/%d, mult=%.2f)",
                    vnum, st["current_resource"], st["cap"], combined,
                )

    def apply_weather_modifier(self, weather: str, reactions: Any) -> None:
        """Slice 2 (Jordh integration): aplica weather modifier per-node.

        Args:
            weather: nome do weather atual (ex: "rain", "storm", "fog", "clear").
            reactions: instância de `engines.jordh.reactions.Reactions`.
                Passamos a reactions table inteira (em vez de modifier
                pré-computado) pra desacoplar Interactions do schema de reactions.
        """
        applied = 0
        for vnum, st in self._state.items():
            kind = str(st.get("kind", "unknown"))
            modifier = reactions.get_regen_modifier(kind, weather)
            st["_weather_multiplier"] = float(modifier)
            applied += 1
        log.info(
            "interactions: weather=%s aplicado em %d node(s)",
            weather, applied,
        )

    def apply_zone_weather(self, weather_by_room: dict[str, str], reactions: Any) -> None:
        """Aplica clima local ao node sem usar o último clima global publicado."""
        for st in self._state.values():
            weather = str(weather_by_room.get(str(st.get("room", "")), "clear"))
            st["_weather_multiplier"] = float(reactions.get_regen_modifier(str(st.get("kind", "unknown")), weather))

    def apply_seasonal_ecology(self, season: str, multiplier: float) -> None:
        """O mesmo calendário regula tanto regeneração quanto pressão de coleta."""
        for st in self._state.values():
            kind = str(st.get("kind", ""))
            local = multiplier
            if season == "greenfire" and kind in {"herb", "plant", "food"}:
                local *= 1.35
            if season == "longnight" and kind in {"herb", "plant", "food"}:
                local *= 0.45
            if season == "ashfall" and kind in {"wood", "fiber"}:
                local *= 0.65
            st["_season_multiplier"] = local

    @staticmethod
    def _zone_for_room(room: str) -> str:
        return "/".join((room[1:3], room[3:5], room[5:7], room[7:9])) if len(room) >= 9 else ""

    def get_weather_multiplier(self, vnum: str) -> float:
        """Retorna o weather multiplier atual de um node (default 1.0)."""
        st = self._state.get(vnum)
        if st is None:
            return 1.0
        return float(st.get("_weather_multiplier", 1.0))

    def set_soil_multiplier(self, vnum: str, multiplier: float) -> None:
        """Slice 4 (Jordh integration): define soil multiplier per-node.

        multiplier = soil_health / 100. Soil depleted (0) → regen 0.
        """
        st = self._state.get(vnum)
        if st is None:
            return
        st["_soil_multiplier"] = float(max(0.0, multiplier))

    def get_soil_multiplier(self, vnum: str) -> float:
        """Retorna o soil multiplier atual de um node (default 1.0)."""
        st = self._state.get(vnum)
        if st is None:
            return 1.0
        return float(st.get("_soil_multiplier", 1.0))

    def set_biome_multiplier(self, vnum: str, multiplier: float) -> None:
        """Slice E1 (Jordh integration): define biome multiplier per-node.

        multiplier = biomes.get_kind_modifier(biome, kind). Range 0-2.0.
        """
        st = self._state.get(vnum)
        if st is None:
            return
        st["_biome_multiplier"] = float(max(0.0, multiplier))

    def get_biome_multiplier(self, vnum: str) -> float:
        """Retorna o biome multiplier atual de um node (default 1.0)."""
        st = self._state.get(vnum)
        if st is None:
            return 1.0
        return float(st.get("_biome_multiplier", 1.0))

    def set_eclipse_multiplier(self, vnum: str, multiplier: float) -> None:
        """Slice E2 (Jordh integration): define eclipse multiplier per-node.

        multiplier = eclipses.get_modifier(type). 0.0 = total, 2.0 = double, 1.0 = normal.
        """
        st = self._state.get(vnum)
        if st is None:
            return
        st["_eclipse_multiplier"] = float(max(0.0, multiplier))

    def get_eclipse_multiplier(self, vnum: str) -> float:
        """Retorna o eclipse multiplier atual de um node (default 1.0)."""
        st = self._state.get(vnum)
        if st is None:
            return 1.0
        return float(st.get("_eclipse_multiplier", 1.0))

    async def on_event(self, event: dict) -> None:
        """No-op na v0.1. v0.2 pode rotear `interact` events."""
        pass

    async def on_stop(self) -> None:
        """Persiste o current_resource atualizado de volta no JSON."""
        if not self._state:
            return
        # Agrupa por arquivo
        by_path: dict[Path, list[str]] = {}
        for vnum, st in self._state.items():
            by_path.setdefault(st["file_path"], []).append(vnum)
        for path, vnums in by_path.items():
            try:
                # Lê o JSON atual
                with open(path, encoding="utf-8") as f:
                    data = json.load(f)
                # Atualiza current_resource dos nodes gerenciados
                nodes = data.get("nodes", {})
                changed = False
                for vnum in vnums:
                    if vnum in nodes and vnum in self._state:
                        old = nodes[vnum].get("current_resource")
                        new = int(self._state[vnum]["current_resource"])
                        if old != new:
                            nodes[vnum]["current_resource"] = new
                            changed = True
                if not changed:
                    continue
                # Atomic write: tmp + os.replace
                tmp_dir = path.parent
                fd, tmp_path = tempfile.mkstemp(
                    dir=str(tmp_dir), prefix=".nodes_", suffix=".json.tmp",
                )
                try:
                    with os.fdopen(fd, "w", encoding="utf-8") as f:
                        json.dump(data, f, ensure_ascii=False, indent=2)
                    os.replace(tmp_path, path)
                except Exception:
                    # Cleanup em caso de falha
                    if os.path.exists(tmp_path):
                        os.unlink(tmp_path)
                    raise
                log.debug("interactions: persistiu %d node(s) em %s", len(vnums), path)
            except (OSError, json.JSONDecodeError) as e:
                log.error("interactions: falha ao persistir %s: %s", path, e)
        log.info("Interactions parando — %d node(s) persistido(s)", len(self._state))

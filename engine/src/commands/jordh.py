"""Comandos de Jordh (time, season, plant, harvest, moon).

Engine-side: cmd_plant e cmd_harvest são finos. Jordh engine (via
`plant_crop` e `harvest_crop`) faz a lógica de state machine, validation,
e item yield. cmd_time/cmd_season/cmd_moon são read-only display.

Aliases PT: hora, tempo, estação, estacao, plantar, colher, luas.
"""
from __future__ import annotations

from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from yggdrasil.engine_host import EngineHost


_PLANT_ALIASES: list[str] = [
    "plant", "plantar", "semear", "seed",
]

_HARVEST_ALIASES: list[str] = [
    "harvest", "colher", "colheita", "recolher",
]

_TIME_ALIASES: list[str] = [
    "time", "hora", "tempo", "clock",
]

_SEASON_ALIASES: list[str] = [
    "season", "estação", "estacao", "estações", "estacoes",
]

_MOON_ALIASES: list[str] = [
    "moon", "luas", "lua", "moons", "satellite", "satélite",
]

_BIOME_ALIASES: list[str] = [
    "biome", "bioma", "biomas", "terrain", "terreno", "região", "regiao",
]


def _join_args(args: list[str]) -> str:
    return " ".join(str(a) for a in args if a is not None)


def register(registry: Any, host: "EngineHost | None" = None) -> None:
    """Registra os comandos de Jordh no registry."""
    DOMAIN = "ecosystem"

    # --- time ---

    async def cmd_time(session: Any, args: list[str]) -> None:
        """`time` — mostra day, season, hour, weather, moon phases."""
        jordh = host.get("jordh") if host else None
        if jordh is None:
            await session.write_line(session.t("jordh.error.no_engine"))
            return
        from yggdrasil import component as component_mod
        from yggdrasil import position as pos_mod
        from ..engines.jordh.state import DAYS_PER_YEAR
        # Get weather from current room
        current_room = pos_mod.get_position(session._tag_store, session.entity_id) or jordh.room_vnum
        env = component_mod.get(session._tag_store, current_room, "Environment")
        weather = env.tags.get("weather", "?") if env else "?"
        d = jordh.describe(jordh._state.tick)
        await session.write_line(
            f"Ano {d['year']} de Aetherion — dia {d['day_in_month']} de {d['month_name']} "
            f"({d['month_epithet']}); {d['season_name']}."
        )
        await session.write_line(
            f"Kairós: hora {d['hour_of_day']:02d}; clima: {weather}; "
            f"Vael {d['moon_a_phase_name']} e Dusca {d['moon_b_phase_name']}."
        )

    # --- season ---

    async def cmd_season(session: Any, args: list[str]) -> None:
        """`season` — descreve a season atual + tabela de modifiers."""
        jordh = host.get("jordh") if host else None
        if jordh is None:
            await session.write_line(session.t("jordh.error.no_engine"))
            return
        d = jordh.describe(jordh._state.tick)
        season = d["season"]
        await session.write_line(f"{d['season_name']} — {d['season_climate']}. {d['season_lore']}")
        table = jordh.get_season_modifiers_table()
        if table:
            import json as _json
            table_str = _json.dumps(table, ensure_ascii=False)
            await session.write_line(session.t(
                "jordh.season.effects_table", table=table_str,
            ))

    # --- moon ---

    async def cmd_moon(session: Any, args: list[str]) -> None:
        """`moon` — mostra phase atual de Vael e Dusca."""
        jordh = host.get("jordh") if host else None
        if jordh is None:
            await session.write_line(session.t("jordh.error.no_engine"))
            return
        from ..engines.jordh.moon import get_moons_state
        d = jordh.describe(jordh._state.tick)
        moons = get_moons_state(d["day_of_year"])
        for moon_name, m in moons.items():
            await session.write_line(session.t(
                f"jordh.moon.{moon_name}"
            ))
            phase_key = m["phase"]
            phase_text = session.t(f"jordh.phase.{phase_key.replace('_', '')}")
            if not phase_text or phase_text == f"jordh.phase.{phase_key.replace('_', '')}":
                # Fallback pra phase name como literal
                phase_text = phase_key.replace("_", " ")
            await session.write_line(session.t(
                f"jordh.moon.phase.{moon_name}", phase=phase_text,
            ))

    # --- biome ---

    async def cmd_biome(session: Any, args: list[str]) -> None:
        """`biome` — mostra o biome atual do room (ou `list` pra listar todos)."""
        jordh = host.get("jordh") if host else None
        if jordh is None:
            await session.write_line(session.t("jordh.error.no_engine"))
            return
        # Subcommand: `biome list` (ou `biomas`) — lista todos os 6 biomas
        if args and args[0].lower() in ("list", "lista", "all", "todos"):
            biomes_table = jordh.get_biomes().list_biomes()
            await session.write_line(session.t("jordh.biome.list_header"))
            for biome_id in biomes_table:
                info = jordh.get_biome_info(biome_id, lang="pt")
                lore = info.get("lore")
                lore_part = f" ({lore})" if lore and lore.lower() != info.get("display", "").lower() else ""
                await session.write_line(session.t(
                    "jordh.biome.list_item",
                    id=biome_id,
                    display=info.get("display", biome_id),
                    feeling=info.get("feeling", ""),
                    lore=lore_part,
                ))
            return
        from yggdrasil import position as pos_mod
        current_room = pos_mod.get_position(session._tag_store, session.entity_id) or jordh.room_vnum
        biome_id = jordh.get_biome_for_room(current_room)
        info = jordh.get_biome_info(biome_id, lang="pt")
        # Linha principal
        await session.write_line(session.t(
            "jordh.biome.line",
            biome=info.get("display", biome_id),
            feeling=info.get("feeling", ""),
        ))
        # Lore name (se existir e diferente)
        if info.get("lore") and info["lore"].lower() != info.get("display", "").lower():
            await session.write_line(f"  (lore: {info['lore']})")

    # --- plant ---

    async def cmd_plant(session: Any, args: list[str]) -> None:
        """`plant <seed> <node>` — planta um seed num node."""
        if not args or len(args) < 2:
            await session.write_line(session.t("jordh.plant.usage"))
            return
        seed_query = args[0]
        node_query = " ".join(args[1:])
        jordh = host.get("jordh") if host else None
        if jordh is None:
            await session.write_line(session.t("jordh.error.no_engine"))
            return
        from yggdrasil import inventory as inv_mod
        inv_data = inv_mod.Inventory._inv(session._tag_store, session.entity_id)
        if inv_data is None:
            await session.write_line(session.t("jordh.plant.no_inventory"))
            return
        items = inv_data.get("items", [])
        seed_item = None
        seed_vnum = None
        for it in items:
            vnum = it.get("vnum", "")
            if vnum == seed_query:
                seed_item = it
                seed_vnum = vnum
                break
            if session._object_loader is not None:
                bp = session._object_loader.get(vnum)
                if bp is not None:
                    name_pt = (bp.get("name", {}).get("pt", "") or "").lower()
                    name_en = (bp.get("name", {}).get("en", "") or "").lower()
                    aliases = [a.lower() for a in bp.get("aliases", [])]
                    q = seed_query.lower()
                    if q in name_pt or q in name_en or any(q in a for a in aliases):
                        seed_item = it
                        seed_vnum = vnum
                        break
        if seed_item is None:
            await session.write_line(session.t("jordh.plant.no_seed", query=seed_query))
            return
        from yggdrasil import position as pos_mod
        current_room = pos_mod.get_position(session._tag_store, session.entity_id)
        if not current_room:
            await session.write_line(session.t("jordh.plant.no_room"))
            return
        node = None
        node_vnum = None
        if session._node_loader is not None:
            found = session._node_loader.find_by_name(current_room, node_query)
            if found is not None:
                node = found
                node_vnum = found.get("vnum", "")
        if node is None:
            await session.write_line(session.t("jordh.plant.no_node", query=node_query))
            return
        kind = node.get("kind", "")
        d = jordh.describe(jordh._state.tick)
        result = jordh.plant_crop(
            node_vnum=node_vnum,
            seed_vnum=seed_vnum,
            kind=kind,
            planted_at_tick=d["day_of_year"],
            weather="",
        )
        if not result.get("ok"):
            reason = result.get("reason", "unknown")
            if reason == "invalid_seed":
                await session.write_line(session.t(
                    "jordh.plant.invalid_seed",
                    seed=seed_vnum, kind=kind,
                ))
            elif reason == "already_planted":
                await session.write_line(session.t(
                    "jordh.plant.already_planted",
                    node=node.get("name", {}).get("pt", node_vnum),
                ))
            else:
                await session.write_line(session.t("jordh.plant.error", reason=reason))
            return
        inv_mod.Inventory.remove_item(
            session._tag_store, session.entity_id, seed_vnum, qty=1,
        )
        await session.write_line(session.t(
            "jordh.plant.success",
            node=node.get("name", {}).get("pt", node_vnum),
        ))

    # --- harvest ---

    async def cmd_harvest(session: Any, args: list[str]) -> None:
        """`harvest <node>` — colhe um crop mature."""
        if not args:
            await session.write_line(session.t("jordh.harvest.usage"))
            return
        node_query = _join_args(args)
        jordh = host.get("jordh") if host else None
        if jordh is None:
            await session.write_line(session.t("jordh.error.no_engine"))
            return
        from yggdrasil import position as pos_mod
        current_room = pos_mod.get_position(session._tag_store, session.entity_id)
        if not current_room:
            await session.write_line(session.t("jordh.plant.no_room"))
            return
        node = None
        node_vnum = None
        if session._node_loader is not None:
            found = session._node_loader.find_by_name(current_room, node_query)
            if found is not None:
                node = found
                node_vnum = found.get("vnum", "")
        if node is None:
            await session.write_line(session.t(
                "jordh.harvest.no_node", query=node_query,
            ))
            return
        result = jordh.harvest_crop(node_vnum)
        if not result.get("ok"):
            reason = result.get("reason", "unknown")
            if reason == "no_crop":
                await session.write_line(session.t("jordh.harvest.no_crop"))
            elif reason == "not_mature":
                await session.write_line(session.t(
                    "jordh.harvest.not_mature", state=result.get("state", "?"),
                ))
            else:
                await session.write_line(session.t(
                    "jordh.harvest.error", reason=reason,
                ))
            return
        yield_vnum = result.get("yield_vnum", "")
        yield_qty = int(result.get("yield_qty", 1))
        from yggdrasil import inventory as inv_mod
        inv_mod.Inventory.add_item(
            session._tag_store, session.entity_id,
            yield_vnum, qty=yield_qty,
            is_stackable=True,
            object_loader=session._object_loader,
        )
        await session.write_line(session.t(
            "jordh.harvest.success",
            node=node.get("name", {}).get("pt", node_vnum),
        ))

    # --- Registro ---
    registry.register(
        name=_PLANT_ALIASES[0],
        handler=cmd_plant,
        aliases=_PLANT_ALIASES[1:],
        domain=DOMAIN,
    )
    registry.register(
        name=_HARVEST_ALIASES[0],
        handler=cmd_harvest,
        aliases=_HARVEST_ALIASES[1:],
        domain=DOMAIN,
    )
    registry.register(
        name=_TIME_ALIASES[0],
        handler=cmd_time,
        aliases=_TIME_ALIASES[1:],
        domain=DOMAIN,
    )
    registry.register(
        name=_SEASON_ALIASES[0],
        handler=cmd_season,
        aliases=_SEASON_ALIASES[1:],
        domain=DOMAIN,
    )
    registry.register(
        name=_MOON_ALIASES[0],
        handler=cmd_moon,
        aliases=_MOON_ALIASES[1:],
        domain=DOMAIN,
    )
    registry.register(
        name=_BIOME_ALIASES[0],
        handler=cmd_biome,
        aliases=_BIOME_ALIASES[1:],
        domain=DOMAIN,
    )

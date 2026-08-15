"""Comandos de Hécate (cast, study, codex).

Comandos disponíveis:
    - `cast <verb> <element> [adverb] [target]` — conjura magia (proc)
    - `study <scroll>` — aprende verb/element/adverb/fusion do codex
    - `codex [section]` — lista vocabulário conhecido

Engine-side: cmd_cast é fino (parse + emit). Hécate engine resolve
target (mob_loader), fizzle, save throw, tier scaling, e anexa
lore_key/lore_color/lore_params no payload do spell_cast event.
Handler (player.py) renderiza com cor ANSI.

Aliases PT: lançar, conjurar, castar, evocar, abjurar, encantar, ...
"""
from __future__ import annotations

from datetime import datetime, timezone
from typing import TYPE_CHECKING, Any

from commands._base import needs_args, stub

if TYPE_CHECKING:
    from yggdrasil.engine_host import EngineHost


_CAST_ALIASES: list[str] = [
    "cast", "lançar", "lancar", "castar", "conjurar", "evocar",
    "magia", "feitiço", "feitico", "c", "mag",
]

_STUDY_ALIASES: list[str] = [
    "study", "estudar", "aprender", "ler",
]

_CODEX_ALIASES: list[str] = [
    "codex", "grimorio", "grimoire", "codex_magias",
]


def _join_args(args: list[str]) -> str:
    """Junta args com espaço. None-safe."""
    return " ".join(str(a) for a in args if a is not None)


def register(registry: Any, host: "EngineHost | None" = None) -> None:
    """Registra os comandos de Hécate no registry."""
    DOMAIN = "magic"

    async def cmd_cast(session: Any, args: list[str]) -> None:
        """`cast <verb> <element> [adverb] [target]` — conjura magia.

        Padrão MUD (Discworld/MUME): cmd_cast só faz parse + emit.
        Target resolution (nome→entity_id) é responsabilidade do engine (Hécate),
        que tem acesso a mob_loader/position. Isso desacopla o command do mundo.
        """
        if not args:
            await session.write_line(session.t("hecate.cast.usage"))
            return
        if session._bus is None:
            await session.write_line(session.t("hecate.error.no_bus"))
            return
        # O dispatcher já consumiu o nome do comando (cast/lançar/conjurar/etc).
        # Mas o engine espera o verbo D&D (cast/evoke/abjure/...) como args[0]
        # do parse_cast_input. Prependemos "cast" — o cmd_cast cobre o verbo D&D "cast".
        # Pra evoke/abjure/etc, o usuário precisaria de outro comando (futuro).
        raw_input = "cast " + _join_args(args)

        # Slice 2: passa codex pro engine (known_fusions check)
        codex_fusions = list(session.codex.get("known_fusions", set()))
        await session._bus.emit({
            "type": "cast_attempt",
            "source": session.entity_id,
            "target": session.entity_id,
            "tick": 0,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "priority": "normal",
            "payload": {
                "caster": session.entity_id,
                "raw_input": raw_input,
                "codex_fusions": codex_fusions,
            },
        })

    async def cmd_study(session: Any, args: list[str]) -> None:
        """`study <scroll>` — aprende verb/element/adverb/fusion do codex (slice 3)."""
        if not args:
            await session.write_line(session.t("hecate.study.usage"))
            return
        if session._bus is None:
            await session.write_line(session.t("hecate.error.no_bus"))
            return
        # Encontra o Hecate engine
        hecate = host.get("hecate") if host else None
        if hecate is None:
            await session.write_line(session.t("hecate.error.no_engine"))
            return
        # Procura o scroll no inventário por nome
        from yggdrasil import inventory as inv_mod
        inv_data = inv_mod.Inventory._inv(session._tag_store, session.entity_id)
        if inv_data is None:
            await session.write_line(session.t("hecate.study.no_inventory"))
            return
        items = inv_data.get("items", [])
        query = " ".join(args).lower()
        scroll_item = None
        for it in items:
            vnum = it.get("vnum", "")
            if session._object_loader:
                bp = session._object_loader.get(vnum)
                if bp and bp.get("category") == "scroll" and bp.get("scroll_type") == "codex":
                    name = bp.get("name", {}).get("pt", "").lower()
                    aliases = [a.lower() for a in bp.get("aliases", [])]
                    if query in name or any(query in a for a in aliases):
                        scroll_item = it
                        scroll_bp = bp
                        break
        if scroll_item is None:
            await session.write_line(session.t("hecate.study.not_found", query=query))
            return
        # Scroll achado. Chama engine.
        codex_type = scroll_bp.get("codex_type", "")
        target = scroll_bp.get("codex_target", "")
        if not codex_type or not target:
            await session.write_line(session.t("hecate.study.bad_scroll"))
            return
        # Envia evento study_attempt (engine resolve, consome catalisador, atualiza codex)
        await session._bus.emit({
            "type": "study_attempt",
            "source": session.entity_id,
            "target": session.entity_id,
            "tick": 0,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "priority": "normal",
            "payload": {
                "caster": session.entity_id,
                "codex_type": codex_type,
                "target": target,
                "scroll_vnum": scroll_item.get("vnum", ""),
            },
        })

    async def cmd_codex(session: Any, args: list[str]) -> None:
        """`codex [verb|element|adverb|fusion]` — lista o vocabulário conhecido (slice 3)."""
        # Atualiza o codex in-memory com o que o engine tem persistido
        hecate = host.get("hecate") if host else None
        if hecate is None:
            await session.write_line(session.t("hecate.error.no_engine"))
            return
        codex = hecate.load_player_codex(session.entity_id)
        # Sincroniza session.codex (pra cast usar a versão atualizada)
        session.codex["known_verbs"] = codex.known_verbs
        session.codex["known_elements"] = codex.known_elements
        session.codex["known_adverbs"] = codex.known_adverbs
        session.codex["known_fusions"] = codex.known_fusions
        # Filtra por seção (default: all)
        section = args[0].lower() if args else "all"
        # Render
        await session.write_line(session.t("hecate.codex.header"))
        if section in ("all", "verb", "verbs"):
            await session.write_line(
                session.t("hecate.codex.section_verbs",
                          items=", ".join(sorted(codex.known_verbs)) or "—")
            )
        if section in ("all", "element", "elements"):
            await session.write_line(
                session.t("hecate.codex.section_elements",
                          items=", ".join(sorted(codex.known_elements)) or "—")
            )
        if section in ("all", "adverb", "adverbs"):
            await session.write_line(
                session.t("hecate.codex.section_adverbs",
                          items=", ".join(sorted(codex.known_adverbs)) or "—")
            )
        if section in ("all", "fusion", "fusions"):
            await session.write_line(
                session.t("hecate.codex.section_fusions",
                          items=", ".join(sorted(codex.known_fusions)) or "—")
            )

    registry.register(
        "cast", cmd_cast,
        aliases=_CAST_ALIASES,
        domain=DOMAIN,
    )
    registry.register(
        "study", cmd_study,
        aliases=_STUDY_ALIASES,
        domain=DOMAIN,
    )
    registry.register(
        "codex", cmd_codex,
        aliases=_CODEX_ALIASES,
        domain=DOMAIN,
    )

    # Stubs de magias não-procedurais (slice 5+)
    registry.register(
        "sing", stub("sing", motor="hecate"),
        aliases=["sing", "cantar", "canção", "cancao", "chanson"],
        domain=DOMAIN,
    )
    registry.register(
        "spells", stub("spells", motor="hecate"),
        aliases=["spells", "magias", "lista de magias", "lista_magias"],
        domain=DOMAIN,
    )
    registry.register(
        "skills", stub("skills", motor="hecate"),
        aliases=["skills", "pericias", "perícias", "lista de skills"],
        domain=DOMAIN,
    )
    registry.register(
        "practica", stub("practica", motor="hecate"),
        aliases=["practica", "praticar magia", "praticar"],
        domain=DOMAIN,
    )

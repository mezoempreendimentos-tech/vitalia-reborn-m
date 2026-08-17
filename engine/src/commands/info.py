"""Comandos de informação — score, time, weather, who, where, etc.

Reais: help (cmd_help dinâmico).
Stubs: score, time, weather, who, where, whoami, whois, exits, history,
       levels, areas, inventory, equipment, gold, affects, motd, news,
       policy, credits, version, immlist, wizlist, happyhour, qualinfo,
       consider, diagnose, evaluate, motd.
"""
from __future__ import annotations

from typing import TYPE_CHECKING, Any

from commands._base import stub

if TYPE_CHECKING:
    from yggdrasil.engine_host import EngineHost


# Constantes de formatação do help (largura do banner e comandos por linha)
_BANNER_WIDTH = 60
_CMDS_PER_LINE = 5


# Rótulos de domínio para o help
_DOMAIN_LABELS_PT: dict[str, str] = {
    "info": "Informação",
    "movement": "Movimento",
    "comms": "Comunicação",
    "items": "Itens",
    "combat": "Combate",
    "magic": "Magia",
    "character": "Personagem",
    "socials": "Sociais",
    "toggles": "Toggles",
    "util": "Utilitários",
    "wiz": "Wiz (Imortais)",
    "angra": "Angra (Craft/Gather)",
}
_DOMAIN_LABELS_EN: dict[str, str] = {
    "info": "Information",
    "movement": "Movement",
    "comms": "Communication",
    "items": "Items",
    "combat": "Combat",
    "magic": "Magic",
    "character": "Character",
    "socials": "Socials",
    "toggles": "Toggles",
    "util": "Utilities",
    "wiz": "Wiz (Immortals)",
    "angra": "Angra (Craft/Gather)",
}


def _label(domain: str, lang: str) -> str:
    """Retorna o rótulo traduzido de um domínio (fallback: o próprio code)."""
    if lang == "pt":
        return _DOMAIN_LABELS_PT.get(domain, domain)
    return _DOMAIN_LABELS_EN.get(domain, domain)


def _aliases_for(registry: Any, canonical: str) -> list[str]:
    """Lista os aliases de um comando canônico."""
    return sorted(
        a for a, c in getattr(registry, "_aliases", {}).items() if c == canonical
    )


async def cmd_help(session: Any, args: list[str]) -> None:
    """Help dinâmico — lista comandos por domínio ou detalhe de um comando."""
    registry = getattr(session, "_registry", None)
    if registry is None:
        await session.write_line(session.t("help.registry_unavailable"))
        return

    if args:
        query = " ".join(args).lower()
        # Tenta match por label PT-BR
        domain_match = None
        for d, label_pt in _DOMAIN_LABELS_PT.items():
            if label_pt.lower() == query or d == query:
                domain_match = d
                break
        if domain_match and domain_match in registry.commands_by_domain():
            cmds = registry.commands_by_domain()[domain_match]
            label = _label(domain_match, session.lang)
            await session.write_line(
                session.t("help.domain_header", label=label, count=len(cmds))
            )
            for i in range(0, len(cmds), _CMDS_PER_LINE):
                await session.write_line("  " + "  ".join(cmds[i : i + _CMDS_PER_LINE]))
            return
        # Tenta como comando
        canonical, _ = registry.resolve(query)
        if canonical is None:
            await session.write_line(session.t("help.unknown_query", query=query))
            return
        domain = registry.domain_of(canonical) or ""
        unknown_label = session.t("help.unknown_domain").strip()
        domain_text = domain or unknown_label
        aliases = _aliases_for(registry, canonical)
        await session.write_line(session.t("help.command_header", canonical=canonical))
        await session.write_line(
            session.t("help.domain_label", domain=domain_text)
        )
        if aliases:
            await session.write_line(
                session.t("help.aliases_label", aliases=", ".join(aliases))
            )
        return

    # Resumo
    by_domain = registry.commands_by_domain()
    sep = "=" * _BANNER_WIDTH
    dash = "-" * _BANNER_WIDTH
    await session.write_line(sep)
    await session.write_line(session.t("help.banner_title"))
    await session.write_line(sep)
    for domain, cmds in sorted(by_domain.items()):
        label = _label(domain, session.lang)
        await session.write_line(
            session.t(
                "help.domain_line",
                label=label,
                count=len(cmds),
                cmd_word=("comando" if session.lang == "pt" else "command"),
            )
        )
    await session.write_line(dash)
    total = len(registry.list_commands())
    await session.write_line(session.t("help.total_line", count=total))
    await session.write_line(session.t("help.hint_list_domains"))
    await session.write_line(session.t("help.hint_command_details"))


_INFO_ALIASES: dict[str, list[str]] = {
    "help": ["ajuda", "h", "?"],
    "score": ["status", "pontuação", "pontuacao", "score", "atributos"],
    "time": ["hora", "tempo", "time"],
    "weather": ["clima", "weather"],
    "who": ["quem", "who"],
    "where": ["onde", "where"],
    "whoami": ["quem sou eu", "whoami"],
    "whois": ["quem é", "whois"],
    "exits": ["saídas", "saidas", "exits"],
    "history": ["história", "historia", "history"],
    "levels": ["níveis", "niveis", "levels"],
    "areas": ["áreas", "areas", "regiões", "regioes"],
    "inventory": ["inventário", "inventario", "inv", "i"],
    "equipment": ["equipamento", "eq", "equipment"],
    "gold": ["ouro", "moedas", "dinheiro", "gold"],
    "affects": ["efeitos", "buffs", "debuffs", "affects"],
    "motd": ["mensagem do dia", "motd"],
    "news": ["novidades", "news"],
    "policy": ["políticas", "politicas", "policy", "regras"],
    "credits": ["créditos", "creditos", "credits"],
    "version": ["versão", "versao", "version"],
    "immlist": ["imortais", "immlist"],
    "wizlist": ["lista de imortais", "wizlist"],
    "happyhour": ["hora feliz", "happyhour"],
    "qualinfo": ["qualidade", "qualinfo"],
    "consider": ["considerar", "analisar", "consider"],
    "diagnose": ["diagnosticar", "diagnose"],
    "evaluate": ["avaliar", "evaluate"],
}


def register(registry: Any, host: "EngineHost | None") -> None:
    """Registra todos os comandos de info no registry."""
    DOMAIN = "info"
    # Real
    registry.register("help", cmd_help, aliases=_INFO_ALIASES["help"], domain=DOMAIN)
    # Stubs
    for cmd_name in (
        "score", "time", "weather", "who", "where", "whoami", "whois",
        "exits", "history", "levels", "areas", "inventory", "equipment",
        "gold", "affects", "motd", "news", "policy", "credits", "version",
        "immlist", "wizlist", "happyhour", "qualinfo", "consider", "diagnose",
        "evaluate",
    ):
        motor = "ares" if cmd_name in ("consider", "diagnose") else (
            "hecate" if cmd_name == "evaluate" else "yggdrasil"
        )
        registry.register(
            cmd_name,
            stub(
                cmd_name, motor=motor,
                pending_pt=f"O comando '{cmd_name}' aguarda a próxima fase do Aethernus.",
                pending_en=f"The '{cmd_name}' command awaits a future phase.",
            ),
            aliases=_INFO_ALIASES[cmd_name],
            domain=DOMAIN,
        )

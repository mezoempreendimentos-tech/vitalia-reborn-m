"""Comandos de comunicação — slice 2a (canais + toggles).

Reais (Hermes slice 1+2a):
    - say, tell, reply, gossip (slice 1)
    - whisper, shout, holler, grats, gemote, ask (slice 2a)
    - notell, nogossip, noshout, nograts, noauction, nosummon, away, norepeat (toggles)

Stubs (v0.3+):
    - auction, gsay/gtell, qsay/qecho, pray, page, write, eavesdrop
    - norepeat, nosummon (mantidos como toggle helpers)
"""
from __future__ import annotations

import asyncio
import logging
from datetime import datetime, timezone
from typing import TYPE_CHECKING, Any

from commands._base import stub

if TYPE_CHECKING:
    from yggdrasil.engine_host import EngineHost

log = logging.getLogger("yggdrasil.commands.comms")


# Aliases canônicos (PT-BR é o sinônimo)
_COMMS_ALIASES: dict[str, list[str]] = {
    "say": ["dizer", "falar", "say"],
    "tell": ["contar", "sussurrar pra", "tell", "dizer pra", "dizer para"],
    "reply": ["responder", "reply"],
    "whisper": ["sussurrar", "whisper", "murmurar"],
    "ask": ["perguntar", "ask", "indagar"],
    "shout": ["gritar", "shout", "voz alta"],
    "holler": ["berrar", "holler", "bradar"],
    "gossip": ["fofocar", "fofoca", "gossip", "fofoqueiro"],
    "mail": ["correio", "mail", "cartas", "carta"],
    "read": ["ler", "read"],
    "delete": ["deletar", "delete", "apagar"],
    "language": ["lingua", "lingua", "language", "idioma", "idiomas", "línguas"],
    "speak": ["falar", "speak"],
    "learn": ["aprender", "learn"],
    "grats": ["parabéns", "parabens", "grats", "congratular"],
    "auction": ["leilão", "leilao", "auction", "leiloar"],
    "gemote": ["gemote", "emote global", "pose global"],
    "gsay": ["gsay", "falar ao grupo"],
    "gtell": ["gtell", "contar ao grupo", "dizer ao grupo"],
    "qsay": ["qsay", "falar na quest"],
    "qecho": ["qecho", "eco da quest"],
    "pray": ["orar", "rezar", "pray", "prece", "rogativa"],
    "page": ["pagar", "page", "notificar"],
    "write": ["escrever", "write", "anotar"],
    "eavesdrop": ["escutar", "eavesdrop", "ouvir alheio"],
    # toggles (com prefixo no/away)
    "notell": ["notell"],
    "nogossip": ["nogossip"],
    "noshout": ["noshout"],
    "nograts": ["nograts"],
    "noauction": ["noauction"],
    "nosummon": ["nosummon"],
    "away": ["afastado", "aw", "afk", "away"],
    "norepeat": ["norepeat"],
    "nocolor": ["nocolor", "cor", "cores", "semcor", "nocor", "color", "mono"],
}


# Comandos que ainda são stubs (v0.3+)
_STUB_COMMANDS = {
    "auction", "gsay", "gtell", "qsay", "qecho",
    "pray", "page", "write", "eavesdrop",
}


# Canais que delegam pro Hermes
_HERMES_CHANNELS = {
    "say": "say",
    "tell": "tell",
    "reply": "reply",
    "gossip": "gossip",
    "whisper": "whisper",
    "shout": "shout",
    "holler": "holler",
    "grats": "grats",
    "gemote": "gemote",
    "ask": "ask",
}


# Toggles que o comando toggle() sabe aplicar
_KNOWN_TOGGLES = {
    "notell", "nogossip", "noshout", "nograts",
    "noauction", "nosummon", "away", "norepeat",
    "nocolor",  # 2026-08-11: desativa cores ANSI
}


# Map: cada toggle → o canal que ele bloqueia (para a i18n key)
_TOGGLE_TO_CHANNEL = {
    "notell": "tells",
    "nogossip": "gossip",
    "noshout": "shouts",
    "nograts": "grats",
    "noauction": "auction",
    "nosummon": "summons",
    "norepeat": "your own echo",
    "away": "n/a (afk marker)",
    "nocolor": "ANSI colors",
}


# === Helpers ===

def _actor_name(session) -> str:
    return getattr(session, "name", None) or getattr(session, "peer", "?")


def _send_message(bus, channel: str, sender_id: str, sender_name: str,
                  text: str, target_name: str = "") -> None:
    """Emite um `player_message` event no bus com o payload padrão."""
    if bus is None:
        return
    payload = {
        "channel": channel,
        "sender": sender_id,
        "sender_name": sender_name,
        "text": text,
    }
    if target_name:
        payload["target_name"] = target_name
    asyncio.create_task(bus.emit({
        "type": "player_message",
        "source": sender_id,
        "target": None,
        "tick": 0,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "priority": "normal",
        "payload": payload,
    }))


# === Comandos Hermes (canais) ===

def _simple_channel(channel: str, usage_key: str):
    """Fábrica de handlers simples (1-arg: text)."""
    async def handler(session, args):
        if not args:
            return await session.write_line(session.t(usage_key))
        text = " ".join(args)
        bus = getattr(session, "_bus", None)
        _send_message(bus, channel, session.entity_id, _actor_name(session), text)
    return handler


async def cmd_say(session, args) -> None:
    if not args:
        return await session.write_line(session.t("comms.usage_say"))
    text = " ".join(args)
    bus = getattr(session, "_bus", None)
    _send_message(bus, "say", session.entity_id, _actor_name(session), text)


async def cmd_tell(session, args) -> None:
    if len(args) < 2:
        return await session.write_line(session.t("comms.usage_tell"))
    target_name = args[0]
    text = " ".join(args[1:])
    bus = getattr(session, "_bus", None)
    _send_message(bus, "tell", session.entity_id, _actor_name(session), text, target_name=target_name)


async def cmd_reply(session, args) -> None:
    if not args:
        return await session.write_line(session.t("comms.usage_say"))
    text = " ".join(args)
    bus = getattr(session, "_bus", None)
    _send_message(bus, "reply", session.entity_id, _actor_name(session), text)


async def cmd_gossip(session, args) -> None:
    if not args:
        return await session.write_line(session.t("comms.usage_say"))
    text = " ".join(args)
    bus = getattr(session, "_bus", None)
    _send_message(bus, "gossip", session.entity_id, _actor_name(session), text)


async def cmd_whisper(session, args) -> None:
    if len(args) < 2:
        return await session.write_line(session.t("comms.whisper_usage"))
    target_name = args[0]
    text = " ".join(args[1:])
    bus = getattr(session, "_bus", None)
    _send_message(bus, "whisper", session.entity_id, _actor_name(session), text, target_name=target_name)


cmd_shout = _simple_channel("shout", "comms.usage_shout")
cmd_holler = _simple_channel("holler", "comms.usage_holler")
cmd_grats = _simple_channel("grats", "comms.usage_grats")
cmd_gemote = _simple_channel("gemote", "comms.usage_gemote")
cmd_ask = _simple_channel("ask", "comms.usage_ask")


# === Language (slice 2c) ===

async def cmd_language(session, args) -> None:
    """Comando de línguas — list, speak, learn.

    Uso:
        language           → lista línguas conhecidas com nível de compreensão
        language speak <lang>   → muda a língua ativa (i18n + comunicação)
        language learn <lang>   → stub (v0.3+ — aprende via study ou teacher)
    """
    if not args:
        # List
        langs = getattr(session, "languages", None) or {}
        await session.write_line(session.t("language.header"))
        if not langs:
            await session.write_line(session.t("language.empty"))
            return
        for code, level in sorted(langs.items()):
            mark = " ★" if code == session.lang else ""
            bar = "█" * (level // 10) + "░" * (10 - level // 10)
            await session.write_line(
                session.t("language.line", code=code, level=level, bar=bar, mark=mark)
            )
        return

    sub = args[0].lower()
    if sub == "speak" and len(args) >= 2:
        new_lang = args[1].lower()
        langs = getattr(session, "languages", None) or {}
        if new_lang not in langs:
            return await session.write_line(
                session.t("language.unknown_lang", lang=new_lang)
            )
        if langs[new_lang] < 25:
            return await session.write_line(session.t("language.cant_speak", lang=new_lang))
        session.lang = new_lang
        return await session.write_line(session.t("language.now_speaking", lang=new_lang))

    if sub == "learn" and len(args) >= 2:
        # Stub — em v0.3+, vai ser via study ou teacher
        new_lang = args[1].lower()
        return await session.write_line(
            session.t("language.learn_stub", lang=new_lang)
        )

    await session.write_line(session.t("language.usage"))


# === Mail (slice 2b) ===

def _get_hermes(session):
    """Resolve o engine Hermes a partir do registry de sessões / host."""
    # O Hermes fica acessível via session._bus (não direto).
    # Truque: a gente assume que o engine host está acessível via session
    # (não está hoje). Workaround: busca no mundo via tag_store + lookup.
    # Mais limpo: passar Hermes via session._hermes no startup.
    hermes = getattr(session, "_hermes", None)
    if hermes is not None:
        return hermes
    # Fallback: tenta via bus. Não temos ponte direta, então None.
    return None


async def cmd_mail(session, args) -> None:
    """Correio offline — list, read, delete, send.

    Uso:
        mail                       → lista inbox (não-lidas primeiro)
        mail <user> <subject>      → envia (pega o resto do body via stdin? não — simples)
        mail <user> = <subject> / <body>   → Diku-style send
        mail read <id>             → lê um mail
        mail delete <id>           → deleta um mail
    """
    hermes = _get_hermes(session)
    if hermes is None:
        return await session.write_line(session.t("mail.unavailable"))

    if not args:
        # List inbox
        mails = hermes.list_mail(session.entity_id)
        if not mails:
            return await session.write_line(session.t("mail.empty_inbox"))
        # header
        unread = hermes.count_unread_mail(session.entity_id)
        await session.write_line(
            session.t("mail.inbox_header", total=len(mails), unread=unread)
        )
        for m in mails:
            marker = session.t("mail.marker_unread") if not m.is_read() else "  "
            await session.write_line(
                session.t("mail.list_line", marker=marker, mid=m.id, sender=m.sender_name, subject=m.subject)
            )
        return

    sub = args[0].lower()
    # mail read <id>
    if sub == "read" and len(args) >= 2:
        mail_id = args[1]
        result = hermes.read_mail(session.entity_id, mail_id)
        if not result["ok"]:
            return await session.write_line(
                session.t(f"mail.{result['reason']}")
            )
        m = result["mail"]
        await session.write_line(
            session.t("mail.read_header", mid=m.id, sender=m.sender_name, sent_at=m.sent_at)
        )
        await session.write_line(
            session.t("mail.read_subject", subject=m.subject)
        )
        await session.write_line(
            session.t("mail.read_body", body=m.body)
        )
        return

    # mail delete <id>
    if sub == "delete" and len(args) >= 2:
        mail_id = args[1]
        if hermes.delete_mail(session.entity_id, mail_id):
            await session.write_line(session.t("mail.deleted", mid=mail_id))
        else:
            await session.write_line(session.t("mail.no_such_mail"))
        return

    # mail <user> = <subject> / <body>[ via courier]
    # Sintaxe DikuMUD: mail alice = oi pessoal / como vai?
    # Sufixo opcional: "... via courier" ou "... via mensageiro" agenda entrega.
    if len(args) >= 2 and args[1] == "=":
        # mail alice = ...
        recipient_name = args[0]
        # Acha o resto, separa subject de body por " / "
        rest = " ".join(args[2:])
        if " / " in rest:
            subject, body = rest.split(" / ", 1)
        else:
            subject = rest
            body = ""
        # Detecta sufixo de courier (Hermes slice 2d)
        via_courier = False
        courier_suffixes = (" via courier", " via mensageiro", " por mensageiro")
        for suf in courier_suffixes:
            if body.endswith(suf):
                body = body[: -len(suf)].rstrip()
                via_courier = True
                break
        target = hermes._find_session_by_name(recipient_name)
        if target is None:
            return await session.write_line(
                session.t("mail.no_such_player", name=recipient_name)
            )
        if via_courier:
            # Agenda via courier (entrega atrasada)
            current_tick = getattr(session, "current_tick", 0)
            result = hermes.send_mail_via_courier(
                sender_id=session.entity_id,
                sender_name=_actor_name(session),
                recipient_id=target.entity_id,
                subject=subject,
                body=body,
                current_tick=current_tick,
            )
            if not result["ok"]:
                return await session.write_line(session.t(f"mail.{result['reason']}"))
            ticks_left = result["arrival_tick"] - current_tick
            await session.write_line(
                session.t(
                    "messenger.sent",
                    name=recipient_name,
                    ticks=ticks_left,
                )
            )
            return
        # Instant (sem courier)
        result = hermes.send_mail(
            sender_id=session.entity_id,
            sender_name=_actor_name(session),
            recipient_id=target.entity_id,
            subject=subject,
            body=body,
        )
        if not result["ok"]:
            return await session.write_line(session.t(f"mail.{result['reason']}"))
        await session.write_line(
            session.t("mail.sent", mid=result["mail_id"], name=recipient_name)
        )
        return

    # mail alice (sem =, sem read/delete) — erro de uso
    await session.write_line(session.t("mail.usage"))


# === Toggles ===


# === Toggles ===

async def cmd_toggle(session, args) -> None:
    """Liga/desliga um toggle (notell, nogossip, etc).

    Uso: notell          → toggle notell
         notell on|off   → força estado
    """
    if not args:
        return await session.write_line(session.t("comms.toggle_usage"))
    name = args[0].lower()
    if name not in _KNOWN_TOGGLES:
        return await session.write_line(
            session.t("comms.toggle_unknown", name=name)
        )
    toggles = getattr(session, "toggles", None)
    if toggles is None:
        return  # sem infra de toggle

    if len(args) >= 2 and args[1].lower() in ("on", "off"):
        new_state = (args[1].lower() == "on")
    else:
        new_state = not toggles.get(name, False)
    toggles[name] = new_state

    # Mensagem específica pra `away` (semantica diferente)
    if name == "away":
        if new_state:
            await session.write_line(session.t("comms.away_on"))
        else:
            await session.write_line(session.t("comms.away_off"))
    elif name == "nocolor":
        # Toggle visual (não canal de comunicação)
        if new_state:
            await session.write_line(session.t("comms.nocolor_on"))
        else:
            await session.write_line(session.t("comms.nocolor_off"))
    else:
        channel_label = _TOGGLE_TO_CHANNEL.get(name, name)
        if new_state:
            await session.write_line(
                session.t("comms.toggle_on", channel=channel_label)
            )
        else:
            await session.write_line(
                session.t("comms.toggle_off", channel=channel_label)
            )


# === Registro ===

def register(registry: Any, host: "EngineHost | None") -> None:
    """Registra todos os comandos de comunicação no registry.

    Reais (Hermes slice 1+2a): 13 canais + 8 toggles.
    Stubs (v0.3+): 9 canais (auction, gsay, gtell, qsay, qecho, pray, page,
    write, eavesdrop).
    """
    logger = logging.getLogger("yggdrasil.commands.comms")

    # Canais reais (Hermes)
    channel_handlers = {
        "say": cmd_say, "tell": cmd_tell, "reply": cmd_reply, "gossip": cmd_gossip,
        "whisper": cmd_whisper, "shout": cmd_shout, "holler": cmd_holler,
        "grats": cmd_grats, "gemote": cmd_gemote, "ask": cmd_ask,
    }
    for name, handler in channel_handlers.items():
        registry.register(
            name, handler,
            aliases=_COMMS_ALIASES.get(name, [name]),
            domain="comms",
        )

    # Toggles (delegam todos pro mesmo handler)
    for name in _KNOWN_TOGGLES:
        registry.register(
            name, cmd_toggle,
            aliases=_COMMS_ALIASES.get(name, [name]),
            domain="comms",
        )

    # Mail (slice 2b) — comando único com sub-comandos (read, delete, send)
    registry.register(
        "mail", cmd_mail,
        aliases=_COMMS_ALIASES["mail"],
        domain="comms",
    )

    # Language (slice 2c) — list, speak, learn
    registry.register(
        "language", cmd_language,
        aliases=_COMMS_ALIASES["language"],
        domain="comms",
    )
    # speak e learn são sub-comandos do language, mas registra também
    # pra telnet aceitar digitação direta.
    registry.register(
        "speak", cmd_language,
        aliases=_COMMS_ALIASES["speak"],
        domain="comms",
    )
    registry.register(
        "learn", cmd_language,
        aliases=_COMMS_ALIASES["learn"],
        domain="comms",
    )

    # Stubs (v0.3+)
    for cmd_name in _STUB_COMMANDS:
        registry.register(
            cmd_name,
            stub(
                cmd_name, motor="hermes",
                pending_pt=f"O comando '{cmd_name}' aguarda uma versão futura do Hermes.",
                pending_en=f"The '{cmd_name}' command awaits a future version of Hermes.",
            ),
            aliases=_COMMS_ALIASES.get(cmd_name, [cmd_name]),
            domain="comms",
        )
    logger.info(
        "comms: %d canais + %d toggles + 1 mail + %d stubs",
        len(channel_handlers), len(_KNOWN_TOGGLES), len(_STUB_COMMANDS),
    )

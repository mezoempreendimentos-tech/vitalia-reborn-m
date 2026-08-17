"""Channels — definição dos canais de comunicação do Hermes.

Um canal é uma rota de mensagem entre jogadores. Hoje suporta:

- `room` (say): mensagens dentro da mesma sala. Auto-subscribe por sala.
- `direct` (tell, reply): 1-para-1, sem canal persistente.
- `world` (gossip): broadcast global pra todos os players online.

Canais v0.3+ (planejados): `group` (gsay/gtell — depende do sistema de
party/grupo), `zone` (shout — só mesma zona), `auction`, `pray`.

Schema do `data/hermes/channels.toml`:
    [[channels]]
    name = "say"
    scope = "room"
    min_role = "player"
    color = "say"

    [[channels]]
    name = "gossip"
    scope = "world"
    min_role = "player"
    color = "gossip"
"""
from __future__ import annotations

import logging
from dataclasses import dataclass
from enum import Enum
from typing import Any

log = logging.getLogger("yggdrasil.engines.hermes.channels")


class ChannelScope(str, Enum):
    """Escopo de um canal — quem recebe as mensagens."""
    ROOM = "room"        # todos os players na mesma sala
    ZONE = "zone"        # todos os players na mesma zona (mesmo prefixo R)
    WORLD = "world"      # todos os players online
    DIRECT = "direct"    # 1-para-1 (tell)
    GROUP = "group"      # todos os players do mesmo grupo/party (v0.3+)


@dataclass(frozen=True)
class Channel:
    """Definição imutável de um canal de comunicação."""
    name: str           # ex: "say", "tell", "gossip"
    scope: ChannelScope
    min_role: str = "player"   # "player" | "builder" | "wiz" (futuro)
    color: str = ""            # hint visual futuro (cor ANSI)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Channel:
        scope = data.get("scope", "room")
        try:
            scope_enum = ChannelScope(scope)
        except ValueError:
            log.warning("canal %r tem scope inválido %r, usando 'room'", data.get("name"), scope)
            scope_enum = ChannelScope.ROOM
        return cls(
            name=data["name"],
            scope=scope_enum,
            min_role=data.get("min_role", "player"),
            color=data.get("color", ""),
        )


# Canais defaults built-in (caso data/hermes/channels.toml não exista).
DEFAULT_CHANNELS: list[Channel] = [
    Channel(name="say", scope=ChannelScope.ROOM),
    Channel(name="tell", scope=ChannelScope.DIRECT),
    Channel(name="reply", scope=ChannelScope.DIRECT),
    Channel(name="gossip", scope=ChannelScope.WORLD),
]

"""TelnetServer — aceita conexões TCP e cria PlayerSession para cada."""
from __future__ import annotations

import asyncio
import logging
from typing import TYPE_CHECKING

from yggdrasil.bus import EventBus
from commands.registry import CommandRegistry
from yggdrasil.room_loader import RoomLoader
from yggdrasil.tag_store import TagStore

if TYPE_CHECKING:
    from engines.hermes import Hermes
    from engines.hermes.sessions import SessionRegistry
    from yggdrasil.material_loader import MaterialLoader
    from yggdrasil.mob_loader import MobLoader
    from yggdrasil.node_loader import NodeLoader
    from yggdrasil.object_loader import ObjectLoader
    from yggdrasil.recipe_loader import RecipeLoader
    from yggdrasil.speech_loader import SpeechLoader

    from ..session.player import PlayerSession

log = logging.getLogger("yggdrasil.telnet_server")


class TelnetServer:
    """Servidor telnet assíncrono — aceita conexões e cria PlayerSessions.

        Para cada cliente aceito, instancia um `PlayerSession` e roda
        `session.run()` em background. `start()` / `stop()` ligam e
        desligam o `asyncio.start_server`.
        """
    def __init__(
        self,
        *,
        host: str = "0.0.0.0",
        port: int = 4000,
        tag_store: "TagStore",
        room_loader: "RoomLoader",
        registry: "CommandRegistry",
        bus: "EventBus | None" = None,
        node_loader: "NodeLoader | None" = None,
        mob_loader: "MobLoader | None" = None,
        material_loader: "MaterialLoader | None" = None,
        object_loader: "ObjectLoader | None" = None,
        recipe_loader: "RecipeLoader | None" = None,
        speech_loader: "SpeechLoader | None" = None,
        session_registry: "SessionRegistry | None" = None,
        hermes: "Hermes | None" = None,
        default_lang: str = "pt",
        spawn_room: str = "R010101020001",
    ) -> None:
        self.host = host
        self.port = port
        self._tag_store = tag_store
        self._room_loader = room_loader
        self._registry = registry
        self._bus = bus
        self._node_loader = node_loader
        self._mob_loader = mob_loader
        self._material_loader = material_loader
        self._object_loader = object_loader
        self._recipe_loader = recipe_loader
        self._speech_loader = speech_loader
        self._session_registry = session_registry
        self._hermes = hermes
        self._default_lang = default_lang
        self._spawn_room = spawn_room
        self._server: asyncio.base_events.Server | None = None
        self._sessions: set[asyncio.Task] = set()

    async def _handle_client(
        self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter
    ) -> None:
        from session.player import PlayerSession

        session = PlayerSession(
            reader, writer,
            tag_store=self._tag_store,
            room_loader=self._room_loader,
            registry=self._registry,
            bus=self._bus,
            node_loader=self._node_loader,
            mob_loader=self._mob_loader,
            material_loader=self._material_loader,
            object_loader=self._object_loader,
            recipe_loader=self._recipe_loader,
            speech_loader=self._speech_loader,
            session_registry=self._session_registry,
            hermes=self._hermes,
            default_lang=self._default_lang,
            spawn_room=self._spawn_room,
        )
        try:
            await session.run()
        finally:
            pass

    async def start(self) -> None:
        """Abre o socket telnet (host:port) e começa a aceitar clientes."""
        self._server = await asyncio.start_server(
            self._handle_client, host=self.host, port=self.port
        )
        log.info("TelnetServer escutando em %s:%d", self.host, self.port)

    async def stop(self) -> None:
        """Fecha o socket, cancela todas as sessões ativas, espera cleanup."""
        if self._server is not None:
            self._server.close()
            await self._server.wait_closed()
            self._server = None
        for task in list(self._sessions):
            task.cancel()
        for task in list(self._sessions):
            try:
                await task
            except (asyncio.CancelledError, Exception):  # noqa: BLE001
                pass
        self._sessions.clear()
        log.info("TelnetServer parado")

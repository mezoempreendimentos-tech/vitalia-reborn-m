"""SessionRegistry — mapeia entity_id → PlayerSession ativa.

O Hermes precisa de acesso rápido às sessões dos jogadores pra entregar
mensagens (canal `tell`, `say` room-local, `gossip` global). O Yggdrasil
mantém esse registry: registra quando o player conecta, desregistra quando
desconecta.

Padrão intencional: não usamos o `bus` pra entregar mensagens diretas
(como `tell` para um player específico), porque o bus é broadcast
(pub-sub). `tell` é uma mensagem 1-para-1, então vai por lookup direto.

Uso:
    registry = SessionRegistry()
    registry.register("P000000000001", session_a)
    registry.register("P000000000002", session_b)

    target = registry.get("P000000000002")
    await target.write_line("olá!")

    everyone = registry.all()
    everyone_in_room = registry.in_room("R010101010001")
"""
from __future__ import annotations

import logging
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from session.player import PlayerSession

log = logging.getLogger("yggdrasil.engines.hermes.sessions")


class SessionRegistry:
    """Registry de sessões ativas, indexado por entity_id do player."""

    def __init__(self) -> None:
        self._by_id: dict[str, PlayerSession] = {}

    def register(self, entity_id: str, session: PlayerSession) -> None:
        """Registra uma sessão. Idempotente (sobrescreve se já existir)."""
        old = self._by_id.get(entity_id)
        if old is not None and old is not session:
            log.debug(
                "SessionRegistry: substituindo sessão de %s (peer=%s → peer=%s)",
                entity_id, getattr(old, "peer", "?"), getattr(session, "peer", "?"),
            )
        self._by_id[entity_id] = session

    def unregister(self, entity_id: str) -> bool:
        """Desregistra a sessão. Retorna True se existia."""
        return self._by_id.pop(entity_id, None) is not None

    def get(self, entity_id: str) -> PlayerSession | None:
        """Retorna a sessão do entity_id, ou None se não está registrada."""
        return self._by_id.get(entity_id)

    def all(self) -> list[PlayerSession]:
        """Retorna TODAS as sessões ativas (cópia)."""
        return list(self._by_id.values())

    def in_room(self, room_vnum: str) -> list[PlayerSession]:
        """Retorna as sessões que estão em uma determinada sala."""
        return [
            s for s in self._by_id.values()
            if getattr(s, "current_room", None) == room_vnum
            and getattr(s, "alive", True)
        ]

    def in_zone(self, zone_prefix: str) -> list[PlayerSession]:
        """Retorna as sessões em qualquer sala que comece com o prefixo da zona.

        Ex: zone_prefix='R01010101' cobre salas R010101010001..R010101010009.
        """
        return [
            s for s in self._by_id.values()
            if getattr(s, "current_room", "").startswith(zone_prefix)
            and getattr(s, "alive", True)
        ]

    def count(self) -> int:
        return len(self._by_id)

    def __contains__(self, entity_id: str) -> bool:
        return entity_id in self._by_id

    def __repr__(self) -> str:
        return f"SessionRegistry(active={len(self._by_id)})"

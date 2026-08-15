"""Barramento de eventos — pub-sub broadcast em memória.

Emite um evento = entrega a TODOS os listeners daquele 'type'.
Listeners são chamados sequencialmente, em ordem de inscrição.
Se um listener falhar, o bus registra o erro e segue para o próximo
(falha não derruba o barramento).
"""
from __future__ import annotations

import logging
from typing import Awaitable, Callable

log = logging.getLogger("yggdrasil.bus")

Listener = Callable[[dict], Awaitable[None]]


class EventBus:
    """Barramento pub-sub por 'type' de evento."""

    def __init__(self) -> None:
        self._listeners: dict[str, list[Listener]] = {}

    def subscribe(self, event_type: str, callback: Listener) -> None:
        """Inscreve um listener para um 'type' de evento."""
        if event_type not in self._listeners:
            self._listeners[event_type] = []
        self._listeners[event_type].append(callback)
        log.debug(
            "listener inscrito em '%s': %s",
            event_type,
            getattr(callback, "__name__", repr(callback)),
        )

    def unsubscribe(self, event_type: str, callback: Listener) -> None:
        """Remove um listener. No-op se não estiver inscrito."""
        if event_type in self._listeners:
            try:
                self._listeners[event_type].remove(callback)
            except ValueError:
                pass

    async def emit(self, event: dict) -> None:
        """Emite um evento. Entrega a todos os listeners do 'type'.

        Listeners que falharem são logados, mas não impedem os outros.
        """
        event_type = event.get("type", "<unknown>")
        listeners = list(self._listeners.get(event_type, []))
        log.debug(
            "evento '%s' (source=%s) — %d listener(s)",
            event_type,
            event.get("source"),
            len(listeners),
        )
        for listener in listeners:
            try:
                await listener(event)
            except Exception as e:  # noqa: BLE001 — isolamento de falha é proposital
                log.exception(
                    "listener %s falhou no evento '%s': %s",
                    getattr(listener, "__name__", listener),
                    event_type,
                    e,
                )

    def listener_count(self, event_type: str) -> int:
        """Retorna o número de listeners inscritos em um 'type'."""
        return len(self._listeners.get(event_type, []))

    def subscribed_types(self) -> list[str]:
        """Retorna a lista de 'types' que têm pelo menos um listener."""
        return sorted(self._listeners.keys())

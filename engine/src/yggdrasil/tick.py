"""TickGenerator — emite um evento TICK a cada N segundos.

O TICK é o relógio do mundo. Todos os motores escutam TICK e fazem
seu trabalho contínuo em resposta.
"""
from __future__ import annotations

import asyncio
import logging
from datetime import datetime, timezone

from .bus import EventBus

log = logging.getLogger("yggdrasil.tick")


class TickGenerator:
    """Emite TICK no barramento em intervalos regulares."""

    def __init__(self, bus: EventBus, interval_seconds: float = 3.0) -> None:
        if interval_seconds <= 0:
            raise ValueError("interval_seconds deve ser positivo")
        self.bus = bus
        self.interval_seconds = interval_seconds
        self.tick_number = 0
        self._task: asyncio.Task | None = None
        self._stopped = asyncio.Event()

    async def start(self) -> None:
        """Inicia o loop de TICK em background."""
        if self._task is not None and not self._task.done():
            log.warning("TickGenerator.start chamado mas já está rodando")
            return
        self._stopped.clear()
        self._task = asyncio.create_task(self._run(), name="yggdrasil-tick")
        log.info("TickGenerator iniciado (interval=%.2fs)", self.interval_seconds)

    async def stop(self) -> None:
        """Para o loop de TICK."""
        if self._task is None:
            return
        self._stopped.set()
        self._task.cancel()
        try:
            await self._task
        except asyncio.CancelledError:
            pass
        self._task = None
        log.info("TickGenerator parado após %d ticks", self.tick_number)

    async def _run(self) -> None:
        """Loop principal. Emite TICK até ser cancelado."""
        try:
            while not self._stopped.is_set():
                self.tick_number += 1
                await self.bus.emit({
                    "type": "tick",
                    "source": "yggdrasil",
                    "target": None,
                    "tick": self.tick_number,
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                    "priority": "normal",
                    "payload": {},
                })
                # Espera o intervalo. Se stop() for chamado, interrompe.
                try:
                    await asyncio.wait_for(
                        self._stopped.wait(), timeout=self.interval_seconds
                    )
                    # Se chegou aqui, stop foi chamado
                    break
                except asyncio.TimeoutError:
                    # Timeout normal — hora do próximo tick
                    continue
        except asyncio.CancelledError:
            log.debug("TickGenerator cancelado")
            raise

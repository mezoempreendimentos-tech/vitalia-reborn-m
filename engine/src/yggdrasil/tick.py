"""TickGenerator — emite um evento TICK a cada N segundos.

O TICK é o relógio do mundo. Todos os motores escutam TICK e fazem
seu trabalho contínuo em resposta.
"""
from __future__ import annotations

import asyncio
import logging
import time
from datetime import datetime, timezone
from typing import Callable

from .bus import EventBus
from shared.live_state import load_json, save_json

log = logging.getLogger("yggdrasil.tick")


class TickGenerator:
    """Emite TICK no barramento em intervalos regulares."""

    def __init__(
        self,
        bus: EventBus,
        interval_seconds: float = 3.0,
        *,
        state_path: str = "world/calendar.json",
        clock: Callable[[], float] = time.time,
        max_offline_ticks: int = 174_720,
    ) -> None:
        if interval_seconds <= 0:
            raise ValueError("interval_seconds deve ser positivo")
        self.bus = bus
        self.interval_seconds = interval_seconds
        self._state_path, self._clock = state_path, clock
        self.max_offline_ticks = max(0, int(max_offline_ticks))
        persisted = load_json(state_path, {})
        self.tick_number = max(0, int(persisted.get("tick", 0) or 0)) if isinstance(persisted, dict) else 0
        self.recovered_ticks = 0
        self._last_saved_at = float(persisted.get("saved_at", 0) or 0) if isinstance(persisted, dict) else 0.0
        self._task: asyncio.Task | None = None
        self._stopped = asyncio.Event()

    async def start(self) -> None:
        """Inicia o loop de TICK em background."""
        if self._task is not None and not self._task.done():
            log.warning("TickGenerator.start chamado mas já está rodando")
            return
        self._stopped.clear()
        self._recover_offline_ticks()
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
        self._persist()
        log.info("TickGenerator parado após %d ticks", self.tick_number)

    def _recover_offline_ticks(self) -> None:
        """Recompõe ticks integrais desde o último desligamento local.

        O limite de um ano evita um salto sem observabilidade depois de uma
        ausência extrema, mas mantém dias, meses, luas e estações deriváveis do
        mesmo contador persistido.
        """
        now = self._clock()
        if self._last_saved_at > 0:
            elapsed = max(0.0, now - self._last_saved_at)
            self.recovered_ticks = min(self.max_offline_ticks, int(elapsed // self.interval_seconds))
            self.tick_number += self.recovered_ticks
        self._persist(now)

    def _persist(self, now: float | None = None) -> None:
        timestamp = self._clock() if now is None else now
        self._last_saved_at = timestamp
        save_json(self._state_path, {
            "schema_version": 1,
            "tick": self.tick_number,
            "interval_seconds": self.interval_seconds,
            "saved_at": timestamp,
            "recovered_ticks": self.recovered_ticks,
        })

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
                self._persist()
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

"""Protocolo que todo motor deve satisfazer para ser carregado pelo Yggdrasil.

Qualquer objeto que implemente este contrato pode ser registrado
como motor. O Yggdrasil não exige herança — só o "shape" (métodos).
"""
from __future__ import annotations

from typing import Protocol, runtime_checkable


@runtime_checkable
class Engine(Protocol):
    """Contrato mínimo de um motor."""

    name: str

    async def on_start(self) -> None:
        """Chamado uma vez quando o motor é carregado."""
        ...

    async def on_tick(self, tick_number: int) -> None:
        """Chamado a cada TICK emitido pelo Yggdrasil."""
        ...

    async def on_event(self, event: dict) -> None:
        """Chamado para cada evento que o motor escutou."""
        ...

    async def on_stop(self) -> None:
        """Chamado uma vez quando o Yggdrasil está desligando."""
        ...

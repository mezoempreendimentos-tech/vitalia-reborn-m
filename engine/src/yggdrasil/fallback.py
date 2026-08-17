"""Política de fallback quando um motor falha.

Decidido por motor na config. O EngineHost consulta o FallbackPolicy
quando um motor levanta exceção durante on_tick ou on_event.
"""
from __future__ import annotations

import logging
from dataclasses import dataclass
from enum import Enum

log = logging.getLogger("yggdrasil.fallback")


class FallbackMode(str, Enum):
    """Como reagir à falha de um motor."""

    LOG = "log"            # apenas loga, motor fica marcado como unhealthy
    RESTART = "restart"    # tenta reiniciar o motor uma vez
    FAIL = "fail"          # derruba o Yggdrasil (último recurso)


@dataclass
class FallbackPolicy:
    """Política de fallback para um motor."""

    mode: FallbackMode = FallbackMode.LOG
    critical: bool = False  # se True, falha reinicia o Yggdrasil mesmo em modo LOG

    def handle_failure(self, engine_name: str, exception: Exception) -> None:
        """Aplica a política. Loga a falha. Em modo crítico+FAIL, levanta."""
        log.error(
            "motor '%s' falhou (mode=%s, critical=%s): %s",
            engine_name,
            self.mode.value,
            self.critical,
            exception,
        )
        if self.mode == FallbackMode.FAIL or (self.critical and self.mode == FallbackMode.RESTART):
            # Em modo crítico, qualquer falha é fatal.
            raise

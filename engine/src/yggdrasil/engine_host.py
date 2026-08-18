"""EngineHost — gerencia o ciclo de vida dos motores.

Responsabilidades:
- Carregar motores a partir da config (lista de chamada)
- Chamar on_start, on_tick, on_event, on_stop
- Isolar falhas (um motor que explode não derruba os outros)
- Aplicar a FallbackPolicy quando um motor falha
"""
from __future__ import annotations

import logging
from typing import Any

from .bus import EventBus
from .fallback import FallbackPolicy
from .protocol import Engine
from shared.live_state import load_json

log = logging.getLogger("yggdrasil.engine_host")


class EngineHost:
    """Hospeda e executa os motores.

    O EngineHost se inscreve automaticamente no barramento para
    receber TICKs — quando um TICK chega, chama on_tick em todos
    os motores saudáveis (com isolamento de falhas).
    """

    def __init__(self, bus: EventBus) -> None:
        self.bus = bus
        self._engines: dict[str, Engine] = {}
        self._policies: dict[str, FallbackPolicy] = {}
        self._healthy: dict[str, bool] = {}
        self._subscriptions: dict[str, list[tuple[str, Any]]] = {}
        # O host se inscreve no TICK para chamar on_tick em todos os motores.
        # Filtros de "tick" passados via register(listen_to=...) são ignorados
        # (TICK é sempre tratado pelo host, não via on_event).
        self.bus.subscribe("tick", self._handle_tick)

    async def _handle_tick(self, event: dict) -> None:
        """Handler interno: recebe TICK do bus e chama on_tick em todos."""
        tick_number = int(event.get("tick", 0))
        await self.tick_all(tick_number)

    def register(
        self,
        engine: Engine,
        policy: FallbackPolicy | None = None,
        listen_to: list[str] | None = None,
    ) -> None:
        """Registra um motor.

        Args:
            engine: motor que implementa o protocolo.
            policy: política de fallback. Default: LOG (não derruba).
            listen_to: lista de 'types' de evento que o motor escuta.
                NOTA: "tick" é sempre tratado pelo host (chama on_tick).
                Incluir "tick" aqui é redundante e emite warning.
        """
        name = engine.name
        if name in self._engines:
            raise ValueError(f"motor '{name}' já registrado")
        self._engines[name] = engine
        self._policies[name] = policy or FallbackPolicy()
        self._healthy[name] = True
        log.info("motor '%s' registrado (policy=%s)", name, self._policies[name].mode.value)

        # Inscreve o motor nos tipos de evento solicitados (exceto "tick")
        self._subscriptions[name] = []
        for event_type in listen_to or []:
            if event_type == "tick":
                log.warning(
                    "motor '%s': 'tick' em listen_to é redundante — "
                    "o host já chama on_tick automaticamente",
                    name,
                )
                continue
            # Cria um wrapper que lida com falhas
            async def _listener(event: dict, _name: str = name) -> None:
                await self._safe_dispatch(_name, event)

            self.bus.subscribe(event_type, _listener)
            self._subscriptions[name].append((event_type, _listener))

    def get(self, name: str) -> Engine | None:
        """Retorna o motor pelo nome, ou None."""
        return self._engines.get(name)

    def is_healthy(self, name: str) -> bool:
        """Retorna True se o motor está saudável."""
        return self._healthy.get(name, False)

    def list_engines(self) -> list[str]:
        """Retorna os nomes dos motores registrados."""
        return sorted(self._engines.keys())

    async def start_all(self) -> None:
        """Chama on_start em todos os motores (isolando falhas)."""
        for name, engine in self._engines.items():
            try:
                await engine.on_start()
            except Exception as e:  # noqa: BLE001
                log.exception("on_start falhou em '%s': %s", name, e)
                self._healthy[name] = False
                self._policies[name].handle_failure(name, e)

    async def stop_all(self) -> None:
        """Chama on_stop em todos os motores (isolando falhas)."""
        for name, engine in self._engines.items():
            try:
                await engine.on_stop()
            except Exception as e:  # noqa: BLE001
                log.exception("on_stop falhou em '%s': %s", name, e)

    async def tick_all(self, tick_number: int) -> None:
        """Chama on_tick em todos os motores saudáveis (isolando falhas)."""
        controls = load_json("admin/controls.json", {})
        engine_controls = controls.get("engines", {}) if isinstance(controls, dict) else {}
        for name, engine in self._engines.items():
            if not self._healthy.get(name, False):
                continue
            if isinstance(engine_controls, dict) and engine_controls.get(name, True) is False:
                continue
            try:
                await engine.on_tick(tick_number)
            except Exception as e:  # noqa: BLE001
                log.exception("on_tick falhou em '%s': %s", name, e)
                self._healthy[name] = False
                self._policies[name].handle_failure(name, e)

    async def _safe_dispatch(self, engine_name: str, event: dict) -> None:
        """Despacha um evento para um motor, isolando falhas."""
        engine = self._engines.get(engine_name)
        if engine is None or not self._healthy.get(engine_name, False):
            return
        try:
            await engine.on_event(event)
        except Exception as e:  # noqa: BLE001
            log.exception("on_event falhou em '%s': %s", engine_name, e)
            self._healthy[engine_name] = False
            self._policies[engine_name].handle_failure(engine_name, e)

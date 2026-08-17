"""Loader — carrega e registra motores a partir da config TOML.

Lê `engines.toml` (lista de chamada) e, para cada motor habilitado,
lê o `config.toml` do motor, instancia a classe `Engine` do pacote,
e registra no EngineHost.

O construtor dos engines é inteligente: aceita (config, bus, tag_store)
como obrigatórios e kwargs extras opcionais (ex: node_loader, material_loader).
O loader usa `inspect.signature` para detectar quais kwargs o engine aceita
e passa só os compatíveis.
"""
from __future__ import annotations

import importlib
import inspect
import logging
import tomllib
from pathlib import Path
from typing import Any

from .bus import EventBus
from .engine_host import EngineHost
from .fallback import FallbackMode, FallbackPolicy
from .tag_store import TagStore

log = logging.getLogger("yggdrasil.loader")


def load_toml(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {}
    with open(path, "rb") as f:
        return tomllib.load(f)


def _engine_accepts_kwarg(engine_class, kwarg_name: str) -> bool:
    """Detecta se o __init__ do engine aceita um kwarg específico."""
    try:
        sig = inspect.signature(engine_class.__init__)
    except (TypeError, ValueError):
        return False
    if kwarg_name in sig.parameters:
        return True
    # Aceita **kwargs?
    return any(p.kind == inspect.Parameter.VAR_KEYWORD for p in sig.parameters.values())


def register_engines_from_config(
    host: EngineHost,
    bus: EventBus,
    tag_store: TagStore,
    engines_toml_path: Path,
    engines_root: Path,
    extra_engine_kwargs: dict[str, Any] | None = None,
) -> list[str]:
    """Carrega e registra motores do toml."""
    config = load_toml(engines_toml_path)
    engines_config = config.get("engines", {})
    registered: list[str] = []
    extra = extra_engine_kwargs or {}

    for name, cfg in engines_config.items():
        if not cfg.get("enabled", False):
            log.info("engine '%s' desabilitado na config, pulando", name)
            continue

        engine_dir = engines_root / name
        engine_config_path = engine_dir / "config.toml"
        engine_config = load_toml(engine_config_path)

        try:
            module = importlib.import_module(f"engines.{name}")
        except ImportError as e:
            log.error("engine '%s' habilitado mas módulo não pôde ser importado: %s", name, e)
            continue

        engine_class = getattr(module, "Engine", None)
        if engine_class is None:
            class_name = name.capitalize() if name else ""
            engine_class = getattr(module, class_name, None) if class_name else None
        if engine_class is None:
            log.error(
                "engine '%s' não tem classe Engine nem classe com nome do módulo",
                name,
            )
            continue

        # Constrói kwargs baseado no que o engine aceita
        kwargs: dict[str, Any] = {
            "config": engine_config,
            "bus": bus,
            "tag_store": tag_store,
        }
        for k, v in extra.items():
            if _engine_accepts_kwarg(engine_class, k):
                kwargs[k] = v

        try:
            engine = engine_class(**kwargs)
        except Exception as e:  # noqa: BLE001
            log.exception("falha ao instanciar engine '%s': %s", name, e)
            continue

        # Política de fallback
        on_failure_str = cfg.get("on_failure", "log")
        try:
            on_failure = FallbackMode(on_failure_str)
        except ValueError:
            log.warning("on_failure inválido '%s' para engine '%s', usando 'log'", on_failure_str, name)
            on_failure = FallbackMode.LOG
        policy = FallbackPolicy(mode=on_failure, critical=bool(cfg.get("critical", False)))

        listen_to = list(cfg.get("listen_to", []))

        try:
            host.register(engine, policy=policy, listen_to=listen_to)
            registered.append(name)
        except Exception as e:  # noqa: BLE001
            log.exception("falha ao registrar engine '%s': %s", name, e)

    return registered

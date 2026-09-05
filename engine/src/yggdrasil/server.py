"""Server — entry point do Yggdrasil.

Só faz wiring: instancia loaders, registra engines, monta registry,
sobe o server. Os handlers de comando ficam em yggdrasil/commands/.
"""
from __future__ import annotations

import asyncio
import logging
import os
import signal
import sys
from pathlib import Path

from .bus import EventBus
from commands.registry import CommandRegistry
from commands import register_all
from .engine_host import EngineHost
from .loader import register_engines_from_config
from .material_loader import MaterialLoader
from .mob_loader import MobLoader
from .node_loader import NodeLoader
from .npc_loader import NpcLoader
from .object_loader import ObjectLoader
from .recipe_loader import RecipeLoader
from .room_loader import RoomLoader
from .speech_loader import SpeechLoader
from .tag_store import TagStore
from .telnet_server import TelnetServer
from .tick import TickGenerator

log = logging.getLogger("yggdrasil.server")

_THIS_DIR = Path(__file__).resolve().parent
_SRC_DIR = _THIS_DIR.parent
_DEFAULT_ENGINES_TOML = _THIS_DIR / "engines.toml"
_DEFAULT_ENGINES_ROOT = _SRC_DIR / "engines"
_DEFAULT_DATA_ROOT = _SRC_DIR.parent / "data"
_DEFAULT_ALIASES_TOML = _THIS_DIR / "command_aliases.toml"
DEFAULT_TELNET_HOST = "0.0.0.0"
DEFAULT_TELNET_PORT = 4000
# Limbo é o ponto seguro e repetível para sessões de desenvolvimento. Em
# produção, jogadores continuam chegando ao Portão do Dique de Valedouro.
DEFAULT_SPAWN_ROOM = "R010101010001" if os.environ.get("YGGDRASIL_DEV") == "1" else "R010101020001"
DEFAULT_LANG = "pt"


def configure_logging(level: str = "INFO") -> None:
    """Configura logging root (nível via `YGGDRASIL_LOG_LEVEL`, default INFO)."""
    log_level = getattr(logging, level.upper(), logging.INFO)
    logging.basicConfig(
        level=log_level,
        format="[%(asctime)s] [%(levelname)s] [%(name)s] %(message)s",
        datefmt="%Y-%m-%dT%H:%M:%S",
    )


def _spawn_all_mobs(manifest, mob_loader, tag_store, tick=0):
    """Spawna todos os mobs declarados no manifesto de spawn (zone.json).

    Itera por TODAS as rooms que têm pelo menos um mob no manifesto.
    Chama `commands._helpers.spawn_mobs_in_room` (que passa `room=` corretamente
    pra `spawn_mob`, evitando o bug de o mob nascer sem Position).
    """
    from commands._helpers import spawn_mobs_in_room

    total = 0
    for room_vnum in manifest.rooms_with_spawns(type_="mob"):
        created = spawn_mobs_in_room(mob_loader, tag_store, room_vnum, tick=tick)
        total += len(created)
    return total


def _spawn_all_npcs(manifest, npc_loader, tag_store, tick=0):
    """Spawna todos os NPCs declarados no manifesto de spawn (zone.json).

    Slice 3 (2026-09-05): NPCs (imortais, com história) ganham o seu próprio
    caminho de spawn. A separação de MOB e NPC garante que Athena continua
    dona de movimento de mob, Omoikane (futuro) de agência de NPC.
    """
    from commands._helpers import spawn_npcs_in_room

    total = 0
    for room_vnum in manifest.rooms_with_spawns(type_="npc"):
        created = spawn_npcs_in_room(npc_loader, tag_store, room_vnum, tick=tick)
        total += len(created)
    return total


def _seed_ground_items(manifest, object_loader, tag_store) -> int:
    """Materializa objetos declarados no chão uma só vez por mundo iniciado."""
    from yggdrasil.inventory import Inventory

    total = 0
    for spawn in manifest.all_spawns():
        if spawn.type != "object":
            continue
        for room_vnum in spawn.rooms:
            ground_id = f"GROUND::{room_vnum}"
            if Inventory._inv(tag_store, ground_id) is None:
                Inventory.init(tag_store, ground_id, body_slots=1000, body_weight=100000.0)
            inventory = Inventory._inv(tag_store, ground_id) or {}
            current = sum(
                int(item.get("qty", 0) or 0)
                for item in inventory.get("items", [])
                if str(item.get("vnum", "")) == spawn.vnum
            )
            missing = max(0, int(spawn.qty) - current)
            if missing <= 0:
                continue
            if Inventory.add_item(
                tag_store, ground_id, spawn.vnum, missing,
                is_stackable=False, object_loader=object_loader,
            ):
                total += missing
    return total


def _describe_target(session, room_vnum, query):
    """Re-export de commands._helpers.describe_target para compat com tests/."""
    try:
        from commands._helpers import describe_target as _dt
        return _dt(session, room_vnum, query)
    except Exception as e:  # noqa: BLE001
        log.warning("describe_target falhou: %s", e)
        return None


def _build_default_registry(host: "EngineHost | None" = None) -> CommandRegistry:
    """Constrói o CommandRegistry padrão com todos os handlers registrados.

    Útil pra testes (smoke) que precisam de um registry completo sem subir
    o server inteiro. Carrega os aliases do toml também.
    """
    registry = CommandRegistry()
    register_all(registry, host=host)
    if _DEFAULT_ALIASES_TOML.exists():
        registry.load_aliases_from_toml(_DEFAULT_ALIASES_TOML)
    return registry


async def run(tick_interval: float | None = None) -> None:
    """Loop principal do Yggdrasil — carrega manifestos, registra engines, abre telnet.

        Lê config de `YGGDRASIL_TICK_SECONDS`, `YGGDRASIL_TELNET_PORT`,
        `YGGDRASIL_TELNET_HOST` do env. Roda até receber SIGTERM/SIGINT
        (ou KeyboardInterrupt no Windows).
        """
    if tick_interval is None:
        env_val = os.environ.get("YGGDRASIL_TICK_SECONDS")
        tick_interval = float(env_val) if env_val else 3.0
    telnet_port = int(os.environ.get("YGGDRASIL_TELNET_PORT", str(DEFAULT_TELNET_PORT)))
    telnet_host = os.environ.get("YGGDRASIL_TELNET_HOST", DEFAULT_TELNET_HOST)

    log.info("Yggdrasil iniciando (tick=%.2fs, telnet=%s:%d)", tick_interval, telnet_host, telnet_port)

    bus = EventBus()
    tag_store = TagStore()
    host = EngineHost(bus)
    data_root = _DEFAULT_DATA_ROOT
    # Carrega o manifesto de spawn (zone.json) PRIMEIRO — loaders precisam
    # dele pra `get_in_room()` retornar os blueprints certos por sala.
    from yggdrasil.zone_manifest import ZoneManifest
    manifest = ZoneManifest.load_all(data_root)
    room_loader = RoomLoader(data_root=data_root)
    node_loader = NodeLoader(data_root=data_root, manifest=manifest)
    mob_loader = MobLoader(data_root=data_root, manifest=manifest, npc_loader=None)
    npc_loader = NpcLoader(data_root=data_root, manifest=manifest)
    # Slice 3: alias M_TO_N — mob_loader pode redirecionar VNUMs M
    # para npcs.json (janela de compat durante a migração).
    mob_loader._npc_loader = npc_loader  # type: ignore[attr-defined]
    material_loader = MaterialLoader(data_root=data_root)
    object_loader = ObjectLoader(data_root=data_root)
    recipe_loader = RecipeLoader(data_root=data_root)
    speech_loader = SpeechLoader(data_root=data_root)

    # SessionRegistry — registry de sessões ativas, usado pelo Hermes
    # pra entregar mensagens diretas (tell, gossip). Criado ANTES dos
    # engines e passado via extra_engine_kwargs.
    from engines.hermes.sessions import SessionRegistry
    session_registry = SessionRegistry()

    # Registry: delega pros módulos de commands/
    registry = CommandRegistry()
    register_all(registry, host=host)
    registry.load_aliases_from_toml(_DEFAULT_ALIASES_TOML)

    # Engines
    registered = register_engines_from_config(
        host=host, bus=bus, tag_store=tag_store,
        engines_toml_path=_DEFAULT_ENGINES_TOML,
        engines_root=_DEFAULT_ENGINES_ROOT,
        extra_engine_kwargs={
            "zone_manifest": manifest,
            "node_loader": node_loader,
            "mob_loader": mob_loader,
            "npc_loader": npc_loader,
            "material_loader": material_loader,
            "object_loader": object_loader,
            "recipe_loader": recipe_loader,
            "speech_loader": speech_loader,
            "room_loader": room_loader,
            "session_registry": session_registry,
            "mail_dir": _DEFAULT_DATA_ROOT.parent / "live" / "hermes" / "mail",
        },
    )
    # Pega a instância do Hermes pra passar ao PlayerSession (notificação de mail no login)
    hermes_instance = host.get("hermes") if registered else None

    # Spawn inicial: percorre TODAS as rooms com mob no manifesto.
    total_spawned = _spawn_all_mobs(manifest, mob_loader, tag_store, tick=0)
    log.info("Spawn inicial: %d mob(s) instanciado(s)", total_spawned)
    total_npcs = _spawn_all_npcs(manifest, npc_loader, tag_store, tick=0)
    log.info("Spawn inicial: %d npc(s) instanciado(s)", total_npcs)
    total_ground_items = _seed_ground_items(manifest, object_loader, tag_store)
    log.info("Spawn inicial: %d objeto(s) solto(s)", total_ground_items)

    # Oficinas declarativas: cada blueprint artesão aponta serviços de sua fala;
    # o motor urbano só recebe receitas e cadência já registradas nos catálogos.
    citadel_instance = host.get("citadel") if registered else None
    if citadel_instance is not None and hasattr(citadel_instance, "set_artisan_context"):
        workshops: list[dict[str, object]] = []
        for spawn in manifest.all_spawns():
            if spawn.type != "mob":
                continue
            blueprint = mob_loader.get(spawn.vnum)
            artisan = blueprint.get("artisan", {}) if isinstance(blueprint, dict) else {}
            speech_vnum = str(blueprint.get("speech", "")) if isinstance(blueprint, dict) else ""
            speech = speech_loader.get(speech_vnum) if speech_vnum else None
            if not isinstance(artisan, dict) or not isinstance(speech, dict):
                continue
            services = speech.get("services", {})
            for service_id in artisan.get("services", []):
                service = services.get(str(service_id)) if isinstance(services, dict) else None
                if not isinstance(service, dict) or service.get("kind") != "crafted_shop":
                    continue
                for production in service.get("production", []):
                    if not isinstance(production, dict) or not production.get("output"):
                        continue
                    workshops.append({
                        "key": f"{spawn.vnum}:{service_id}:{production['output']}",
                        "artisan_vnum": spawn.vnum,
                        "service": str(service_id),
                        "output": str(production["output"]),
                        "production": production,
                        "label": str(service.get("title", {}).get("pt", service_id)),
                        "cadence_cycles": int(production.get("cadence_cycles", 2)),
                        "stock_target": int(production.get("stock_target", 1)),
                        "order_cycles": int(production.get("order_cycles", 2)),
                    })
        citadel_instance.set_artisan_context(host, workshops)
        log.info("Wiring: citadel.set_artisan_context com %d oficina(s)", len(workshops))

    limbo_trade_instance = host.get("limbo_trade") if registered else None
    if limbo_trade_instance is not None and hasattr(limbo_trade_instance, "set_context"):
        limbo_trade_instance.set_context(host, object_loader, mob_loader)
        log.info("Wiring: limbo_trade.set_context(midas, object_loader, mob_loader) ok")

    # Wiring cross-engine (Jordh → Interactions, slice 2)
    # Jordh precisa de uma referência ao Interactions pra aplicar weather modifiers.
    # Feito pós-load porque o loader cria engines em ordem alfabética.
    jordh_instance = host.get("jordh")
    interactions_instance = host.get("interactions")
    if jordh_instance is not None and interactions_instance is not None:
        jordh_instance.set_interactions(interactions_instance)
        log.info("Wiring: jordh.set_interactions(interactions) ok")

    # Wiring cross-engine (Slice E3): Jordh → Hécate + Angra + Izanami
    # Engines consumidores consultam Jordh pra modifier baseado na lua
    # (Vael full → +20% spell potency, Dusca new → +15% gather yield,
    # Vael new → corpse fertility ×1.5).
    if jordh_instance is not None:
        for consumer_name in ("hecate", "angra", "izanami"):
            consumer = host.get(consumer_name)
            if consumer is not None and hasattr(consumer, "set_jordh"):
                consumer.set_jordh(jordh_instance)
                log.info("Wiring: %s.set_jordh(jordh) ok", consumer_name)

    tick = TickGenerator(bus, interval_seconds=tick_interval)
    telnet = TelnetServer(
        host=telnet_host, port=telnet_port,
        tag_store=tag_store, room_loader=room_loader,
        registry=registry, bus=bus,
        node_loader=node_loader, mob_loader=mob_loader, npc_loader=npc_loader,
        material_loader=material_loader, object_loader=object_loader,
        recipe_loader=recipe_loader,
        speech_loader=speech_loader,
        session_registry=session_registry,
        hermes=hermes_instance,
        default_lang=DEFAULT_LANG, spawn_room=DEFAULT_SPAWN_ROOM,
    )

    await host.start_all()
    await tick.start()
    await telnet.start()

    log.info(
        "Yggdrasil rodando. %d motor(es): %s. Telnet %s:%d.",
        len(registered), registered or "(nenhum)", telnet_host, telnet_port,
    )

    stop_event = asyncio.Event()
    loop = asyncio.get_running_loop()

    def _request_stop():
        log.info("Sinal de parada recebido.")
        stop_event.set()

    if sys.platform != "win32":
        for sig in (signal.SIGTERM, signal.SIGINT):
            loop.add_signal_handler(sig, _request_stop)

    try:
        await stop_event.wait()
    finally:
        log.info("Parando Yggdrasil...")
        await telnet.stop()
        await tick.stop()
        await host.stop_all()
        log.info("Yggdrasil encerrado.")


def main():
    """Entry point síncrono — `asyncio.run(run())` com tratamento de KeyboardInterrupt."""
    configure_logging()
    try:
        asyncio.run(run())
    except KeyboardInterrupt:
        log.info("Yggdrasil interrompido por KeyboardInterrupt.")

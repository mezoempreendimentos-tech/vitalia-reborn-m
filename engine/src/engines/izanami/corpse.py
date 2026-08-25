"""Gestão de cadáveres.

v0.1: gera um entity_id único pro cadáver, escreve o componente Corpse
com metadata (of, room, killed_by, decay_at), e registra no room.

Padrão de ID: C<room>-<seq> — ex: C010101010001-1, C010101010001-2.
Não misturamos com VNUMs de mob (M) ou room (R) pra evitar colisão.

v0.2+ (Týr): vincular território (corpses em zona contestada dão bonus).
"""
from __future__ import annotations

import itertools
from typing import Any

from yggdrasil import component
from yggdrasil.component import Component
from yggdrasil.tag_store import TagStore

# Counter global de corpses por room. Reset não é problema — IDs nunca colidem
# porque o seq é monotonic. Em produção, deveria ser persistido.
_CORPSE_SEQ: dict[str, itertools.count] = {}


def _next_corpse_id(room: str) -> str:
    if room not in _CORPSE_SEQ:
        _CORPSE_SEQ[room] = itertools.count(1)
    return f"C{room}-{next(_CORPSE_SEQ[room])}"


def reset_corpse_seq() -> None:
    """Reseta o counter de corpses. Útil pra testes que precisam de IDs previsíveis."""
    _CORPSE_SEQ.clear()


def create_corpse(
    tag_store: TagStore,
    *,
    of: str,
    killed_by: str,
    room: str,
    tick: int,
    decay_in: int = 30,
    fertility: float = 1.0,
    possessions: str = "",
    death_room: str = "",
    skin_remaining: int = 0,
) -> str:
    """Cria um cadáver e retorna o entity_id. Decai em `decay_in` ticks.

    Args:
        of: entity_id do falecido.
        killed_by: entity_id do killer (ou "" se death por ambiente).
        room: room vnum onde o corpo cai.
        tick: tick atual.
        decay_in: ticks até o corpse sumir.
        fertility: multiplicador de fertility do corpse (Slice E3).
            1.0 = baseline, 1.5 = lua de Vael em new (corpos alimentam a terra).
            Armazenado no componente Corpse como `fertility` tag pra
            consumers futuros (soil recovery, etc).
        skin_remaining: número de skins disponíveis neste corpse (binding
            2026-08-24 — antes infinito). Decrementado a cada skin
            bem-sucedida. 0 = "esfolado", skin retorna "empty".
    """
    corpse_id = _next_corpse_id(room)
    component.attach(
        tag_store,
        corpse_id,
        Component(
            name="Corpse",
            tags={
                "of": of,
                "killed_by": killed_by,
                "room": room,
                "created_at": tick,
                "decay_at": tick + decay_in,
                "is_corpse": True,
                "fertility": fertility,
                "possessions": possessions,
                "death_room": death_room or room,
                "skin_remaining": int(skin_remaining),
            },
        ),
    )
    # O componente Corpse é a fonte canônica para saque; Position torna o
    # corpo também uma entidade física comum para consumidores de sala, mapas
    # e futuras interações, evitando que ele exista apenas como metadado.
    from yggdrasil import position as position_mod
    position_mod.set_position(tag_store, corpse_id, room, tick=tick)
    return corpse_id


def get_corpse_for(tag_store: TagStore, entity_id: str) -> str | None:
    """Encontra o cadáver ainda ativo que abriga os pertences de uma entidade."""
    for candidate in tag_store.entities():
        corpse = component.get(tag_store, candidate, "Corpse")
        if corpse is not None and corpse.get("of") == entity_id:
            return candidate
    return None


def get_corpse_in_room(tag_store: TagStore, room: str) -> list[str]:
    """Retorna IDs de todos os cadáveres ativos em uma sala."""
    from yggdrasil import position as position_mod
    out: list[str] = []
    for entity_id in tag_store.entities():
        corpse = component.get(tag_store, entity_id, "Corpse")
        if corpse is None:
            continue
        # Position é a representação espacial canônica. Mantemos o campo
        # Corpse.room como compatibilidade e fallback para cadáveres legados.
        corpse_room = position_mod.get_position(tag_store, entity_id) or corpse.get("room")
        if corpse_room == room:
            out.append(entity_id)
    return out


def decay_expired_corpses(
    tag_store: TagStore, tick: int, *, with_metadata: bool = False,
) -> list[str] | list[dict[str, str]]:
    """Decai cadáveres cujo ``decay_at`` venceu.

    Por padrão retorna somente os IDs, preservando o contrato já usado por
    consumidores antigos. O modo com metadados permite que Izanami informe a
    sala e a identidade narrativa do cadáver depois da limpeza dos componentes.
    """
    removed: list[str] | list[dict[str, str]] = []
    for entity_id in tag_store.entities():
        corpse = component.get(tag_store, entity_id, "Corpse")
        if corpse is None:
            continue
        if int(corpse.get("decay_at", 0)) <= tick:
            record = {
                "corpse": entity_id,
                "room": str(corpse.get("room", "")),
                "of": str(corpse.get("of", "")),
            }
            component.detach(tag_store, entity_id, "Corpse")
            # Limpa qualquer outra tag residual do corpse
            for k in list(tag_store.get_keys(entity_id)):
                tag_store.delete(entity_id, k)
            if with_metadata:
                removed.append(record)
            else:
                removed.append(entity_id)
    return removed


def corpse_metadata(tag_store: TagStore, corpse_id: str) -> dict[str, Any] | None:
    """Retorna dict com metadata do corpse, ou None se não existir."""
    corpse = component.get(tag_store, corpse_id, "Corpse")
    if corpse is None:
        return None
    return dict(corpse.tags)

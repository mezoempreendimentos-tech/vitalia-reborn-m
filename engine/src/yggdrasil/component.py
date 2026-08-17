"""Modelo de componente — pacote nomeado de tags.

Um componente é um agrupamento lógico de tags. As tags continuam
sendo armazenadas no TagStore, mas usam o prefixo `component.<nome>.`
para serem identificadas como parte do componente.

Exemplo:
    Health component de "M010101010001":
        component.Health.hp = 45
        component.Health.max_hp = 100
        component.Health.regen = 1
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from .tag_store import TagStore

PREFIX = "component."


@dataclass
class Component:
    """Definição declarativa de um componente (usada para anexar)."""
    name: str
    tags: dict[str, Any] = field(default_factory=dict)

    def get(self, key: str, default: Any = None) -> Any:
        return self.tags.get(key, default)

    def set(self, key: str, value: Any) -> None:
        self.tags[key] = value


def _key(component_name: str, key: str) -> str:
    """Monta a chave qualificada de uma tag dentro de um componente."""
    return f"{PREFIX}{component_name}.{key}"


def attach(tag_store: TagStore, entity_id: str, component: Component) -> None:
    """Anexa um componente a uma entidade."""
    for key, value in component.tags.items():
        tag_store.set(entity_id, _key(component.name, key), value)


def detach(tag_store: TagStore, entity_id: str, component_name: str) -> None:
    """Remove um componente de uma entidade (todas as suas tags)."""
    full_prefix = f"{PREFIX}{component_name}."
    for key in list(tag_store.get_keys(entity_id)):
        if key.startswith(full_prefix):
            tag_store.delete(entity_id, key)


def has(tag_store: TagStore, entity_id: str, component_name: str) -> bool:
    """Retorna True se a entidade tem o componente (pelo menos uma tag)."""
    full_prefix = f"{PREFIX}{component_name}."
    return any(k.startswith(full_prefix) for k in tag_store.get_keys(entity_id))


def get(
    tag_store: TagStore, entity_id: str, component_name: str
) -> Component | None:
    """Retorna uma view do componente, ou None se não existir."""
    if not has(tag_store, entity_id, component_name):
        return None
    full_prefix = f"{PREFIX}{component_name}."
    tags: dict[str, Any] = {}
    for key in tag_store.get_keys(entity_id):
        if key.startswith(full_prefix):
            tags[key[len(full_prefix):]] = tag_store.get(entity_id, key)
    return Component(name=component_name, tags=tags)


def list_components(tag_store: TagStore, entity_id: str) -> list[str]:
    """Retorna os nomes únicos de componentes anexados a uma entidade."""
    full_prefix = PREFIX
    seen: set[str] = set()
    for key in tag_store.get_keys(entity_id):
        if key.startswith(full_prefix):
            rest = key[len(full_prefix):]
            if "." in rest:
                seen.add(rest.split(".", 1)[0])
    return sorted(seen)

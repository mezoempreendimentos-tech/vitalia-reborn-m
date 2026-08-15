"""Store de tags — chave=valor, indexado por entity_id.

Regra da v0.1: valores podem ser str, int, float, bool. Nada de
listas ou objetos aninhados (se precisar, vira tag nova).
"""
from __future__ import annotations

import logging
from typing import Any

log = logging.getLogger("yggdrasil.tag_store")


class TagStore:
    """Tags chave=valor indexadas por entity_id."""

    # Tipos permitidos para valores de tag.
    ALLOWED_TYPES = (str, int, float, bool)

    def __init__(self) -> None:
        self._tags: dict[str, dict[str, Any]] = {}

    def get(self, entity_id: str, tag_key: str, default: Any = None) -> Any:
        """Retorna o valor de uma tag, ou default se não existir."""
        return self._tags.get(entity_id, {}).get(tag_key, default)

    def set(self, entity_id: str, tag_key: str, value: Any) -> None:
        """Define o valor de uma tag. Valida o tipo do valor."""
        if not isinstance(value, self.ALLOWED_TYPES):
            raise TypeError(
                f"tag '{tag_key}' em '{entity_id}': tipo {type(value).__name__} "
                f"não suportado. Permitidos: "
                f"{', '.join(t.__name__ for t in self.ALLOWED_TYPES)}"
            )
        if entity_id not in self._tags:
            self._tags[entity_id] = {}
        self._tags[entity_id][tag_key] = value
        log.debug("tag setada: %s.%s = %r", entity_id, tag_key, value)

    def has(self, entity_id: str, tag_key: str) -> bool:
        """Retorna True se a tag existir."""
        return tag_key in self._tags.get(entity_id, {})

    def delete(self, entity_id: str, tag_key: str) -> bool:
        """Remove uma tag. Retorna True se removeu, False se não existia."""
        if entity_id in self._tags and tag_key in self._tags[entity_id]:
            del self._tags[entity_id][tag_key]
            return True
        return False

    def get_all(self, entity_id: str) -> dict[str, Any]:
        """Retorna todas as tags de uma entidade (cópia rasa)."""
        return dict(self._tags.get(entity_id, {}))

    def get_by_prefix(self, entity_id: str, prefix: str) -> dict[str, Any]:
        """Retorna tags cujo nome começa com o prefixo (ex: 'weather.')."""
        return {
            k: v
            for k, v in self._tags.get(entity_id, {}).items()
            if k.startswith(prefix)
        }

    def get_keys(self, entity_id: str) -> list[str]:
        """Retorna a lista de chaves de tags de uma entidade."""
        return list(self._tags.get(entity_id, {}).keys())

    def entities(self) -> list[str]:
        """Retorna a lista de entity_ids que têm pelo menos uma tag."""
        return list(self._tags.keys())

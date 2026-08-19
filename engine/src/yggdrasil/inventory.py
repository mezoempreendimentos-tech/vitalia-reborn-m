"""Inventory — gerencia os items do player (body + containers).

Modelo:
- Player body é o container top-level (sempre ativo, `body_slots` por padrão 10).
- Containers (mochila, etc) vivem no body OU no body de outro container (aninhado).
- Container com algo dentro = "passivo" no sentido de slot_bonus, mas AINDA
  dá seus slots INTERNOS ao player (independente do que tem dentro).
  Regra anti-nesting: se um container for colocado dentro de outro, o OUTER
  "come" slot_count slots do player (desencoraja nesting massivo).
- Itens dentro de container ocupam slots do CONTAINER (não do body).

Persistência (v0.1): in-memory no PlayerSession. v0.2 salva em players/<id>.json.

Representação interna (item no inventário):
    {
      "vnum": "A010101000040",   # vnum do blueprint
      "qty": 3,                 # 1 para unique, N para stackable
      "container": None | "<container_id>",  # None = no body, senão entity_id
    }

Containers especiais:
    "__body__" é o body do player (reservado).
    Outros containers são items-O com flag `is_container` e `slot_count`.
"""
from __future__ import annotations

import logging
from typing import Any

from yggdrasil.tag_store import TagStore

log = logging.getLogger("yggdrasil.inventory")

# Constantes
DEFAULT_BODY_SLOTS = 10
DEFAULT_BODY_WEIGHT = 50.0  # peso máximo carregável (player sem container)
SLOT_WEIGHT_SLOT = 1       # 1 slot do body = 1 unidade de "espaço"

CONTAINER_BODY = "__body__"


def _container_id(vnum: str) -> str:
    """Container entity_id é derivado do vnum (1 instância por vnum, v0.1)."""
    return f"CONT_{vnum}"


class Inventory:
    """Estado de inventário de um player.

    Onde mora: no tag_store, anexado como componente Inventory no entity_id do player.
    Componente tem tags:
        body_slots: int (limite do body, default 10)
        body_weight: float (peso max carregável, default 50)
        body_weight_current: float (soma dos pesos carregados, default 0)
        items: list[dict] — {vnum, qty, container}
        containers: list[dict] — {entity_id, vnum, slot_count, parent_container}
    """

    @staticmethod
    def init(
        tag_store: TagStore,
        entity_id: str,
        body_slots: int = DEFAULT_BODY_SLOTS,
        body_weight: float = DEFAULT_BODY_WEIGHT,
    ) -> None:
        """Inicializa o componente Inventory + CraftedItems no entity_id (idempotente)."""
        from yggdrasil.component import Component
        from yggdrasil import component as component_mod

        component_mod.attach(
            tag_store, entity_id,
            Component(name="Inventory", tags={
                "body_slots": body_slots,
                "body_weight": body_weight,
                "body_weight_current": 0.0,
                "items": "",  # JSON-serialized list; tag_store não suporta list
                "containers": "",  # idem
            }),
        )
        # CraftedItems: items únicos criados com metadata per-instance.
        # Cada entrada: {"crafted_id": str, "vnum": str, "name": str,
        #                "description": str, "effects": dict, "qty": int}
        # Serializado como JSON em "items" (tag_store não suporta list/dict nested)
        component_mod.attach(
            tag_store, entity_id,
            Component(name="CraftedItems", tags={"items": ""}),
        )

    @staticmethod
    def add_crafted_item(
        tag_store: TagStore,
        entity_id: str,
        crafted_id: str,
        vnum: str,
        name: str,
        description: str,
        effects: dict,
        qty: int = 1,
        metadata: dict | None = None,
    ) -> None:
        """Adiciona/atualiza um item crafted no componente CraftedItems.

        `metadata` é um dict opcional pra guardar info extra (ex: food, satiety,
        bonus_ticks de uma receita de comida). Keys são strings, values primitivos.
        """
        import json
        from yggdrasil.component import Component
        from yggdrasil import component as component_mod

        comp = component_mod.get(tag_store, entity_id, "CraftedItems")
        if comp is None:
            Inventory.init(tag_store, entity_id)
            comp = component_mod.get(tag_store, entity_id, "CraftedItems")
        try:
            items = json.loads(comp.tags.get("items", "") or "[]")
        except (json.JSONDecodeError, TypeError):
            items = []
        # Procura existente (mesmo crafted_id) e soma qty
        for it in items:
            if it.get("crafted_id") == crafted_id:
                it["qty"] = int(it.get("qty", 1)) + qty
                comp.tags["items"] = json.dumps(items, ensure_ascii=False)
                component_mod.attach(tag_store, entity_id, comp)
                return
        # Novo
        entry = {
            "crafted_id": crafted_id,
            "vnum": vnum,
            "name": name,
            "description": description,
            "effects": effects,
            "qty": qty,
        }
        if metadata:
            entry["metadata"] = dict(metadata)
        items.append(entry)
        comp.tags["items"] = json.dumps(items, ensure_ascii=False)
        component_mod.attach(tag_store, entity_id, comp)

    @staticmethod
    def get_crafted_item(
        tag_store: TagStore,
        entity_id: str,
        crafted_id: str,
    ) -> dict | None:
        """Retorna o item crafted por ID, ou None."""
        import json
        from yggdrasil import component as component_mod

        comp = component_mod.get(tag_store, entity_id, "CraftedItems")
        if comp is None:
            return None
        try:
            items = json.loads(comp.tags.get("items", "") or "[]")
        except (json.JSONDecodeError, TypeError):
            return []
        for it in items:
            if it.get("crafted_id") == crafted_id:
                return it
        return None

    @staticmethod
    def remove_crafted_item(
        tag_store: TagStore, entity_id: str, crafted_id: str, qty: int = 1
    ) -> int:
        """Remove qty de um item crafted. Retorna qty realmente removida."""
        import json
        from yggdrasil.component import Component
        from yggdrasil import component as component_mod

        comp = component_mod.get(tag_store, entity_id, "CraftedItems")
        if comp is None:
            return 0
        try:
            items = json.loads(comp.tags.get("items", "") or "[]")
        except (json.JSONDecodeError, TypeError):
            return 0
        new_items = []
        removed = 0
        for it in items:
            if it.get("crafted_id") == crafted_id:
                have = int(it.get("qty", 0))
                if have <= qty - removed:
                    removed += have
                    continue
                elif removed < qty:
                    take = qty - removed
                    it["qty"] = have - take
                    removed += take
                new_items.append(it)
            else:
                new_items.append(it)
        comp.tags["items"] = json.dumps(new_items, ensure_ascii=False)
        component_mod.attach(tag_store, entity_id, comp)
        return removed

    @staticmethod
    def list_crafted_items(
        tag_store: TagStore, entity_id: str
    ) -> list[dict]:
        """Lista todos os items crafted (incluindo os que estão em containers)."""
        import json
        from yggdrasil import component as component_mod

        comp = component_mod.get(tag_store, entity_id, "CraftedItems")
        if comp is None:
            return []
        try:
            return json.loads(comp.tags.get("items", "") or "[]")
        except (json.JSONDecodeError, TypeError):
            return []

    @staticmethod
    def _inv(tag_store: TagStore, entity_id: str) -> dict[str, Any] | None:
        from yggdrasil import component as component_mod
        inv = component_mod.get(tag_store, entity_id, "Inventory")
        if inv is None:
            return None
        data = dict(inv.tags)
        # Deserializa listas/dicts aninhados (tag_store so aceita primitivos, _save JSON-encodea)
        import json as _json
        for key in ("items", "containers"):
            v = data.get(key, "")
            if isinstance(v, str) and v:
                try:
                    data[key] = _json.loads(v)
                except (ValueError, TypeError):
                    data[key] = [] if key == "items" else {}
            elif v == "":
                data[key] = [] if key == "items" else {}
        return data

    @staticmethod
    def _save(tag_store: TagStore, entity_id: str, data: dict[str, Any]) -> None:
        from yggdrasil.component import Component
        from yggdrasil import component as component_mod
        # Serializa listas/dicts nested como JSON string (tag_store so aceita primitivos)
        import json as _json
        safe: dict[str, Any] = {}
        for k, v in data.items():
            if isinstance(v, (list, dict)):
                safe[k] = _json.dumps(v, ensure_ascii=False)
            else:
                safe[k] = v
        component_mod.attach(
            tag_store, entity_id,
            Component(name="Inventory", tags=safe),
        )

    @staticmethod
    def get_items(
        tag_store: TagStore, entity_id: str, container: str | None = None
    ) -> list[dict[str, Any]]:
        """Retorna items do body (container=None) ou de um container específico."""
        inv = Inventory._inv(tag_store, entity_id)
        if inv is None:
            return []
        return [it for it in inv.get("items", []) if it.get("container") == container]

    @staticmethod
    def list_containers_in(
        tag_store: TagStore, entity_id: str, parent_container: str | None = None
    ) -> list[dict[str, Any]]:
        """Retorna containers que estão no body (parent_container=None) ou dentro de outro container."""
        inv = Inventory._inv(tag_store, entity_id)
        if inv is None:
            return []
        return [
            c for c in inv.get("containers", [])
            if c.get("parent_container") == parent_container
        ]

    @staticmethod
    def get_container(
        tag_store: TagStore, entity_id: str, container_id: str
    ) -> dict[str, Any] | None:
        """Retorna info do container (vnum, slot_count, parent_container) por entity_id, ou None."""
        inv = Inventory._inv(tag_store, entity_id)
        if inv is None:
            return None
        for c in inv.get("containers", []):
            if c.get("entity_id") == container_id:
                return c
        return None

    @staticmethod
    def body_used_slots(tag_store: TagStore, entity_id: str) -> int:
        """Total de slots usados no body (items + containers no body)."""
        inv = Inventory._inv(tag_store, entity_id)
        if inv is None:
            return 0
        items = [it for it in inv.get("items", []) if it.get("container") is None]
        containers = Inventory.list_containers_in(tag_store, entity_id, None)
        return len(items) + len(containers)

    @staticmethod
    def body_total_slots(
        tag_store: TagStore, entity_id: str, object_loader=None
    ) -> int:
        """Total de slots disponíveis: body_slots + slot_bonus dos containers ativos.

        Container é "ativo" se:
          - Está no body (parent_container=None)
          - Tem slot_count > 0
          - NÃO tem um CONTAINER dentro (senão vira "passivo" = 0)
        """
        inv = Inventory._inv(tag_store, entity_id)
        if inv is None:
            return 0
        base = int(inv.get("body_slots", DEFAULT_BODY_SLOTS))
        bonus = 0
        for c in Inventory.list_containers_in(tag_store, entity_id, None):
            parent = c.get("entity_id")
            # Container dentro do body. Se não tem outro container dentro dele, é ativo.
            inner = Inventory.list_containers_in(tag_store, entity_id, parent)
            if not inner:
                bonus += int(c.get("slot_count", 0))
        return base + bonus

    @staticmethod
    def body_used_weight(
        tag_store: TagStore, entity_id: str, object_loader=None
    ) -> float:
        """Soma do peso de todos os items (body + containers), respeitando qty stackable."""
        if object_loader is None:
            return 0.0
        inv = Inventory._inv(tag_store, entity_id)
        if inv is None:
            return 0.0
        total = 0.0
        for it in inv.get("items", []):
            bp = object_loader.get(it["vnum"])
            if bp is None:
                continue
            w = float(bp.get("weight", 0))
            total += w * int(it.get("qty", 1))
        return total

    @staticmethod
    def body_max_weight(tag_store: TagStore, entity_id: str) -> float:
        inv = Inventory._inv(tag_store, entity_id)
        if inv is None:
            return 0.0
        return float(inv.get("body_weight", DEFAULT_BODY_WEIGHT))

    @staticmethod
    def can_fit(
        tag_store: TagStore,
        entity_id: str,
        vnum: str,
        qty: int = 1,
        *,
        is_stackable: bool,
        target_container: str | None = None,
        object_loader=None,
    ) -> tuple[bool, str]:
        """Retorna (ok, motivo). Verifica se item cabe no body/container alvo."""
        inv = Inventory._inv(tag_store, entity_id)
        if inv is None:
            return False, "sem inventário"

        # 1. Stackable: tenta empilhar em stack existente
        if is_stackable:
            if target_container is None:
                existing = [
                    it for it in inv.get("items", [])
                    if it.get("vnum") == vnum and it.get("container") is None
                ]
            else:
                existing = [
                    it for it in inv.get("items", [])
                    if it.get("vnum") == vnum and it.get("container") == target_container
                ]
            if existing:
                return True, "stack"

        # 2. Não-stackable ou novo stack: precisa de slot
        # Determina limite do container alvo
        if target_container is None:
            max_slots = Inventory.body_total_slots(tag_store, entity_id, object_loader)
            used_slots = Inventory.body_used_slots(tag_store, entity_id)
        else:
            cont = Inventory.get_container(tag_store, entity_id, target_container)
            if cont is None:
                return False, "container não existe"
            max_slots = int(cont.get("slot_count", 0))
            used_slots = len(Inventory.get_items(tag_store, entity_id, target_container))

        if used_slots >= max_slots:
            return False, "sem espaço"

        # 3. Verifica peso (se tiver loader)
        if object_loader is not None:
            bp = object_loader.get(vnum)
            if bp is not None:
                w = float(bp.get("weight", 0)) * qty
                if Inventory.body_used_weight(tag_store, entity_id, object_loader) + w > Inventory.body_max_weight(tag_store, entity_id):
                    return False, "peso excedido"

        return True, "ok"

    @staticmethod
    def add_item(
        tag_store: TagStore,
        entity_id: str,
        vnum: str,
        qty: int = 1,
        *,
        is_stackable: bool,
        target_container: str | None = None,
        object_loader=None,
        crafted_id: str | None = None,
    ) -> bool:
        """Adiciona item. Retorna True se sucesso, False se não coube.

        Se crafted_id for passado, o item é marcado como crafted e NÃO empilha
        com outros (cada craft tem ID único). O caller deve ter chamado
        `add_crafted_item` ANTES para registrar a metadata.
        """
        ok, _ = Inventory.can_fit(
            tag_store, entity_id, vnum, qty,
            is_stackable=is_stackable, target_container=target_container,
            object_loader=object_loader,
        )
        if not ok:
            return False
        inv = Inventory._inv(tag_store, entity_id)
        if inv is None:
            return False
        items = list(inv.get("items", []))
        # Se crafted, nunca empilha (cada craft é único)
        if is_stackable and not crafted_id:
            for it in items:
                if it["vnum"] == vnum and it.get("container") == target_container:
                    it["qty"] = int(it.get("qty", 1)) + qty
                    inv["items"] = items
                    Inventory._save(tag_store, entity_id, inv)
                    return True
        # Novo item
        new_item: dict = {"vnum": vnum, "qty": qty, "container": target_container}
        if crafted_id:
            new_item["crafted_id"] = crafted_id
        items.append(new_item)
        inv["items"] = items
        Inventory._save(tag_store, entity_id, inv)
        return True

    @staticmethod
    def transfer_crafted_item(
        tag_store: TagStore,
        source_id: str,
        target_id: str,
        crafted_id: str,
        *,
        object_loader=None,
    ) -> bool:
        """Move uma instância fabricada preservando autoria, qualidade e ingredientes.

        O item só deixa o artesão depois de validar a capacidade do comprador;
        nenhuma loja recria o blueprint durante a venda.
        """
        source = Inventory._inv(tag_store, source_id)
        crafted = Inventory.get_crafted_item(tag_store, source_id, crafted_id)
        if source is None or not isinstance(crafted, dict):
            return False
        entry = next((item for item in source.get("items", []) if item.get("crafted_id") == crafted_id), None)
        if not isinstance(entry, dict):
            return False
        vnum = str(entry.get("vnum", ""))
        quantity = int(entry.get("qty", 1))
        can_fit, _ = Inventory.can_fit(
            tag_store, target_id, vnum, quantity, is_stackable=False,
            object_loader=object_loader,
        )
        if not can_fit:
            return False
        Inventory.add_crafted_item(
            tag_store, target_id, crafted_id, vnum,
            str(crafted.get("name", vnum)), str(crafted.get("description", "")),
            dict(crafted.get("effects", {})), quantity,
            metadata=dict(crafted.get("metadata", {})),
        )
        if not Inventory.add_item(
            tag_store, target_id, vnum, quantity, is_stackable=False,
            object_loader=object_loader, crafted_id=crafted_id,
        ):
            Inventory.remove_crafted_item(tag_store, target_id, crafted_id, quantity)
            return False
        source["items"] = [item for item in source.get("items", []) if item.get("crafted_id") != crafted_id]
        Inventory._save(tag_store, source_id, source)
        Inventory.remove_crafted_item(tag_store, source_id, crafted_id, quantity)
        return True

    @staticmethod
    def remove_item(
        tag_store: TagStore,
        entity_id: str,
        vnum: str,
        qty: int = 1,
        container: str | None = None,
    ) -> int:
        """Remove item. Retorna qty realmente removida (0 se não tem)."""
        inv = Inventory._inv(tag_store, entity_id)
        if inv is None:
            return 0
        items = list(inv.get("items", []))
        removed = 0
        new_items = []
        for it in items:
            if it["vnum"] == vnum and it.get("container") == container:
                have = int(it.get("qty", 0))
                if have <= qty - removed:
                    removed += have
                    continue
                elif removed < qty:
                    take = qty - removed
                    it["qty"] = have - take
                    removed += take
                new_items.append(it)
            else:
                new_items.append(it)
        inv["items"] = new_items
        Inventory._save(tag_store, entity_id, inv)
        return removed

    @staticmethod
    def remove_entry(
        tag_store: TagStore, entity_id: str, entry: dict[str, Any], qty: int = 1,
    ) -> int:
        """Remove uma entrada exata, sem confundir uma peça fabricada com seu blueprint comum."""
        inv = Inventory._inv(tag_store, entity_id)
        if inv is None:
            return 0
        wanted_vnum = str(entry.get("vnum", ""))
        wanted_crafted = str(entry.get("crafted_id", "") or "")
        wanted_container = entry.get("container")
        remaining = max(1, int(qty))
        removed = 0
        rewritten: list[dict[str, Any]] = []
        for current in inv.get("items", []):
            same = (
                str(current.get("vnum", "")) == wanted_vnum
                and str(current.get("crafted_id", "") or "") == wanted_crafted
                and current.get("container") == wanted_container
            )
            if not same or remaining <= 0:
                rewritten.append(current)
                continue
            have = max(0, int(current.get("qty", 0)))
            take = min(have, remaining)
            remaining -= take
            removed += take
            if have > take:
                revised = dict(current)
                revised["qty"] = have - take
                rewritten.append(revised)
        inv["items"] = rewritten
        Inventory._save(tag_store, entity_id, inv)
        return removed

    @staticmethod
    def count_item(
        tag_store: TagStore, entity_id: str, vnum: str, container: str | None = None
    ) -> int:
        """Quantos do item o player tem (no body OU container específico)."""
        inv = Inventory._inv(tag_store, entity_id)
        if inv is None:
            return 0
        total = 0
        for it in inv.get("items", []):
            if it["vnum"] == vnum and (container is None or it.get("container") == container):
                total += int(it.get("qty", 0))
        return total

    @staticmethod
    def list_all_by_category(
        tag_store: TagStore, entity_id: str, category: str,
        object_loader=None, material_loader=None,
    ) -> list[dict[str, Any]]:
        """Lista items do inventário (body + containers) que pertencem a uma categoria.

        Retorna lista de {vnum, qty, name_pt, name_en, name_plural_pt, name_plural_en, ...}
        """
        inv = Inventory._inv(tag_store, entity_id)
        if inv is None:
            return []
        result: dict[str, dict[str, Any]] = {}
        for it in inv.get("items", []):
            vnum = it["vnum"]
            qty = int(it.get("qty", 1))
            # Acha o blueprint
            bp = None
            cat = None
            name = None
            name_plural = None
            if object_loader is not None:
                bp = object_loader.get(vnum)
            if bp is not None:
                cat = bp.get("category")
                name = bp.get("name")
                name_plural = bp.get("name_plural")
            else:
                # Pode ser material
                if material_loader is not None:
                    bp = material_loader.get(vnum)
                    if bp is not None:
                        cat = bp.get("category")
                        name = bp.get("name")
                        name_plural = bp.get("name_plural")
            if bp is None or cat != category:
                continue
            if vnum in result:
                result[vnum]["qty"] += qty
            else:
                result[vnum] = {
                    "vnum": vnum,
                    "qty": qty,
                    "name": name,
                    "name_plural": name_plural,
                }
        return list(result.values())

    @staticmethod
    def add_container(
        tag_store: TagStore, entity_id: str, vnum: str, slot_count: int,
        parent_container: str | None = None, object_loader=None,
    ) -> str | None:
        """Adiciona um container ao inventário. Retorna entity_id do container ou None."""
        inv = Inventory._inv(tag_store, entity_id)
        if inv is None:
            return None
        # Verifica slot
        if parent_container is None:
            used = Inventory.body_used_slots(tag_store, entity_id)
            base = int(inv.get("body_slots", DEFAULT_BODY_SLOTS))
            # Containers dentro do body contam 1 slot
            if used >= base + sum(
                c.get("slot_count", 0) for c in Inventory.list_containers_in(tag_store, entity_id, None)
            ):
                return None
        else:
            cont = Inventory.get_container(tag_store, entity_id, parent_container)
            if cont is None:
                return None
            used = len(Inventory.get_items(tag_store, entity_id, parent_container))
            if used >= int(cont.get("slot_count", 0)):
                return None
        entity_id_cont = _container_id(vnum)
        containers = list(inv.get("containers", []))
        # Idempotente: se já existe, retorna
        for c in containers:
            if c.get("entity_id") == entity_id_cont and c.get("parent_container") == parent_container:
                return entity_id_cont
        containers.append({
            "entity_id": entity_id_cont,
            "vnum": vnum,
            "slot_count": slot_count,
            "parent_container": parent_container,
        })
        inv["containers"] = containers
        # Container no body conta como 1 slot (item)
        if parent_container is None:
            items = list(inv.get("items", []))
            items.append({"vnum": vnum, "qty": 1, "container": None, "_is_container": True})
            inv["items"] = items
        else:
            # Container dentro de outro container: conta como item dentro
            items = list(inv.get("items", []))
            items.append({"vnum": vnum, "qty": 1, "container": parent_container, "_is_container": True})
            inv["items"] = items
        Inventory._save(tag_store, entity_id, inv)
        return entity_id_cont

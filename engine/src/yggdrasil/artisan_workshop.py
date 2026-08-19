"""Operações canônicas para oficinas NPC.

Este módulo não materializa mercadorias. Ele apenas transfere matérias-primas
das reservas cívicas ao inventário do artesão e delega a peça final ao Angra,
preservando qualidade, autoria e proveniência da fabricação normal.
"""
from __future__ import annotations

from typing import Any


def artisan_stock(tag_store: Any, artisan_id: str, output_vnum: str) -> list[dict[str, Any]]:
    """Retorna somente as instâncias fabricadas concretas da oficina."""
    from yggdrasil.inventory import Inventory

    inventory = Inventory._inv(tag_store, artisan_id) or {}
    crafted = {str(item.get("crafted_id", "")): item for item in Inventory.list_crafted_items(tag_store, artisan_id)}
    return [
        {**entry, "crafted": crafted.get(str(entry.get("crafted_id", "")), {})}
        for entry in inventory.get("items", [])
        if str(entry.get("vnum", "")) == output_vnum and str(entry.get("crafted_id", "")) in crafted
    ]


def find_artisan_entity(tag_store: Any, artisan_vnum: str) -> str | None:
    """Localiza a instância viva de um artesão pelo VNUM do seu blueprint."""
    from yggdrasil import component
    from yggdrasil.mob_spawn import is_mob_alive

    for entity_id in sorted(tag_store.entities()):
        mob = component.get(tag_store, entity_id, "Mob")
        if mob is not None and str(mob.get("vnum", "")) == artisan_vnum and is_mob_alive(tag_store, entity_id):
            return entity_id
    return None


def craft_from_citadel(
    tag_store: Any,
    host: Any,
    citadel: Any,
    artisan_id: str,
    production: dict[str, Any],
) -> dict[str, Any]:
    """Fabrica uma peça pelo Angra após debitar reservas urbanas reais.

    Cada retirada entra antes no inventário do NPC. Se Angra não puder
    finalizar a receita, todos os materiais são removidos do artesão e voltam
    à reserva da cidade, deixando o ciclo idempotente para a próxima tentativa.
    """
    from yggdrasil.inventory import Inventory

    angra = host.get("angra") if host else None
    if angra is None or citadel is None:
        return {"ok": False, "reason": "Oficina sem ligação com Angra ou com os armazéns cívicos."}
    withdrawn: list[dict[str, Any]] = []
    for supply in production.get("supplies", []):
        if not isinstance(supply, dict):
            continue
        vnum = str(supply.get("vnum", ""))
        quantity = max(1, int(supply.get("quantity", 0) or 0))
        category = str(supply.get("category", ""))
        ok, reason = citadel.withdraw(category, quantity, artisan_id)
        if not ok or not Inventory.add_item(tag_store, artisan_id, vnum, quantity, is_stackable=True):
            if ok:
                citadel.deposit(category, quantity, artisan_id)
            for previous in withdrawn:
                Inventory.remove_item(tag_store, artisan_id, previous["vnum"], qty=previous["quantity"])
                citadel.deposit(previous["category"], previous["quantity"], artisan_id)
            return {"ok": False, "reason": reason if not ok else "O inventário da oficina está indisponível."}
        withdrawn.append({"vnum": vnum, "quantity": quantity, "category": category})

    result = angra.craft(
        artisan_id,
        str(production.get("recipe", "")),
        dict(production.get("slot_choices", {})),
        str(production.get("room", "")),
    )
    if result.get("ok"):
        return result
    for previous in withdrawn:
        Inventory.remove_item(tag_store, artisan_id, previous["vnum"], qty=previous["quantity"])
        citadel.deposit(previous["category"], previous["quantity"], artisan_id)
    return result

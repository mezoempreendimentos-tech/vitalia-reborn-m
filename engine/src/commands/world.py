"""Comandos dos motores de expansão: economia, destino, política e mutação."""
from __future__ import annotations

from typing import Any


def register(registry: Any, host: Any = None) -> None:
    async def wallet(session: Any, args: list[str]) -> None:
        midas = host.get("midas") if host else None
        if not midas:
            await session.write_line("A balança de Midas ainda não desperta.")
            return
        await session.write_line(f"Você carrega {midas.balance(session.entity_id)} cobres.")

    async def buy(session: Any, args: list[str]) -> None:
        from yggdrasil.inventory import Inventory
        midas = host.get("midas") if host else None
        if not midas or session._object_loader is None:
            await session.write_line("Nenhum comerciante consegue te atender agora.")
            return
        local_vnum = f"O{session.current_room[1:9]}0001"
        item = session._object_loader.get(local_vnum)
        if item is None:
            await session.write_line("Não há mercadoria catalogada nesta zona.")
            return
        query = " ".join(args).lower()
        item_name = session.pick(item.get("name", {}), session.lang) or local_vnum
        if query and query not in {local_vnum.lower(), item_name.lower()}:
            await session.write_line(f"O comerciante só oferece {item_name}.")
            return
        price = midas.quote(int(item.get("value", 1)))
        if not midas.debit(session.entity_id, price):
            await session.write_line(f"Você precisa de {price} cobres para {item_name}.")
            return
        added = Inventory.add_item(session._tag_store, session.entity_id, local_vnum, is_stackable=bool(item.get("stackable", False)), object_loader=session._object_loader)
        if not added:
            midas.credit(session.entity_id, price)
            await session.write_line("Seu inventário não comporta a compra.")
            return
        await session.write_line(f"Você compra {item_name} por {price} cobres.")

    async def sell(session: Any, args: list[str]) -> None:
        from yggdrasil.inventory import Inventory
        midas = host.get("midas") if host else None
        if not midas or session._object_loader is None or not args:
            await session.write_line("Uso: vender <VNUM do item>.")
            return
        target = args[0]
        item = session._object_loader.get(target)
        if item is None or Inventory.remove_item(session._tag_store, session.entity_id, target, qty=1) != 1:
            await session.write_line("Você não possui esse item para vender.")
            return
        value = max(1, midas.quote(int(item.get("value", 1))) // 2)
        midas.credit(session.entity_id, value)
        await session.write_line(f"Você vende {session.pick(item.get('name', {}), session.lang) or target} por {value} cobres.")

    async def quests(session: Any, args: list[str]) -> None:
        moiras = host.get("moiras") if host else None
        if not moiras:
            await session.write_line("As Moiras ainda não tecem destinos.")
            return
        state = moiras.list_for(session.entity_id)
        if not state:
            await session.write_line("Nenhuma quest aceita. Use 'aceitar first_steps'.")
            return
        for quest_id, value in state.items():
            await session.write_line(f"{quest_id}: {value.get('progress', 0)} progresso{' · concluída' if value.get('done') else ''}")

    async def accept(session: Any, args: list[str]) -> None:
        if not args:
            await session.write_line("Uso: aceitar <first_steps|witness_of_steel|hands_of_the_land>.")
            return
        moiras = host.get("moiras") if host else None
        if not moiras:
            return
        ok, value = moiras.accept(session.entity_id, args[0])
        await session.write_line(f"{'Destino aceito: ' if ok else ''}{value}")

    async def factions(session: Any, args: list[str]) -> None:
        tyr = host.get("tyr") if host else None
        if not tyr:
            return
        rows = tyr.standings(session.entity_id)
        await session.write_line(" · ".join(f"{name}: {score:+d}" for name, score in rows.items()))

    async def pledge(session: Any, args: list[str]) -> None:
        if not args:
            await session.write_line("Uso: jurar <dawnwardens|saltbound|whispered>.")
            return
        tyr = host.get("tyr") if host else None
        if not tyr:
            return
        ok, value = tyr.pledge(session.entity_id, args[0])
        await session.write_line(f"{'Juramento firmado com ' if ok else ''}{value}.")

    async def mutations(session: Any, args: list[str]) -> None:
        kali = host.get("kali") if host else None
        details = kali.describe(session.entity_id) if kali else {}
        await session.write_line(f"Mutação: {details.get('name', 'nenhuma')}.")

    async def world_time(session: Any, args: list[str]) -> None:
        phase = session._tag_store.get("WORLD", "kairos.phase", "dawn")
        labels = {"dawn": "aurora", "day": "dia", "dusk": "crepúsculo", "night": "noite"}
        await session.write_line(f"Kairós marca {labels.get(str(phase), str(phase))} sobre Aethernus.")

    async def choose_class(session: Any, args: list[str]) -> None:
        archetype = (args[0].lower() if args else "wanderer")[:32]
        from yggdrasil.component import Component, attach
        attach(session._tag_store, session.entity_id, Component(name="Archetype", tags={"name": archetype, "wisdom": 10 if archetype == "wanderer" else 12}))
        await session.write_line(f"Arquétipo definido: {archetype}.")

    registry.register("wallet", wallet, aliases=["carteira", "gold", "ouro", "moedas"], domain="world")
    registry.register("buy", buy, aliases=["comprar", "loja"], domain="world")
    registry.register("sell", sell, aliases=["vender"], domain="world")
    registry.register("quests", quests, aliases=["quests", "missões", "missoes"], domain="world")
    registry.register("accept", accept, aliases=["aceitar"], domain="world")
    registry.register("factions", factions, aliases=["facções", "faccoes", "facções"], domain="world")
    registry.register("pledge", pledge, aliases=["jurar", "juramento"], domain="world")
    registry.register("mutations", mutations, aliases=["mutações", "mutacoes"], domain="world")
    registry.register("time", world_time, aliases=["hora", "tempo", "kairos"], domain="world")
    registry.register("class", choose_class, aliases=["classe", "arquétipo", "arquetipo"], domain="world")

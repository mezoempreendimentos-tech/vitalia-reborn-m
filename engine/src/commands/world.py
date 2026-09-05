"""Comandos dos motores de expansão: economia, destino, política e mutação."""
from __future__ import annotations

import json
from typing import Any


def _speech_for_target(session: Any, target: str) -> tuple[dict[str, Any], dict[str, Any]] | None:
    """Resolve a instância local e a fala referenciada pelo seu blueprint.

    Slice 3 (2026-09-05): tenta MOB primeiro, depois NPC. NPC e MOB têm
    o mesmo shape de blueprint (vnum, name, speech) — só o caminho de
    spawn difere. A fala é resolvida pelo VNUM em ambos os casos.
    """
    from commands._helpers import find_mob_in_room, find_npc_in_room

    mob = find_mob_in_room(session, session.current_room, target)
    if mob is None:
        mob = find_npc_in_room(session, session.current_room, target)
    if mob is None:
        return None
    speech_vnum = str(mob.get("speech", ""))
    loader = getattr(session, "_speech_loader", None)
    speech = loader.get(speech_vnum) if loader is not None and speech_vnum else None
    if not isinstance(speech, dict):
        return None
    return mob, speech


def _pick(session: Any, value: Any) -> str:
    return session.pick(value, session.lang) if isinstance(value, dict) else str(value or "")


def _shop_from_context(session: Any) -> tuple[dict[str, Any], dict[str, Any]] | None:
    context = getattr(session, "dialogue_context", None)
    loader = getattr(session, "_speech_loader", None)
    if not isinstance(context, dict) or loader is None:
        return None
    speech = loader.get(str(context.get("speech_vnum", "")))
    service_id = str(context.get("service", ""))
    services = speech.get("services", {}) if isinstance(speech, dict) else {}
    service = services.get(service_id) if isinstance(services, dict) else None
    if isinstance(speech, dict) and isinstance(service, dict) and service.get("kind") in {"shop", "crafted_shop"}:
        return speech, service
    return None


def _artisan_stock(session: Any, artisan_id: str, output_vnum: str, citadel: Any = None) -> list[dict[str, Any]]:
    """Lista apenas instâncias crafted que pertencem ao artesão concreto."""
    from yggdrasil.artisan_workshop import artisan_stock

    reserved = citadel.reserved_crafted_ids(artisan_id) if citadel is not None and hasattr(citadel, "reserved_crafted_ids") else set()
    return [row for row in artisan_stock(session._tag_store, artisan_id, output_vnum) if str(row.get("crafted_id", "")) not in reserved]


def _ensure_artisan_stock(session: Any, host: Any, service: dict[str, Any], output_vnum: str) -> bool:
    """Produz uma unidade no artesão quando o balcão está vazio.

    As matérias-primas são debitadas dos armazéns de Valedouro, entram no
    inventário do NPC e passam por Angra.craft. Falhas devolvem a reserva.
    """
    from yggdrasil.artisan_workshop import craft_from_citadel

    context = getattr(session, "dialogue_context", {})
    artisan_id = str(context.get("mob_entity", "")) if isinstance(context, dict) else ""
    if not artisan_id or _artisan_stock(session, artisan_id, output_vnum):
        return bool(artisan_id)
    production = next(
        (row for row in service.get("production", []) if isinstance(row, dict) and str(row.get("output", "")) == output_vnum),
        None,
    )
    citadel = host.get("citadel") if host else None
    if not isinstance(production, dict) or citadel is None:
        return False
    result = craft_from_citadel(session._tag_store, host, citadel, artisan_id, production)
    return bool(result.get("ok"))


def register(registry: Any, host: Any = None) -> None:
    async def talk(session: Any, args: list[str]) -> None:
        if not args:
            await session.write_line("Uso: falar <morador> [opção].")
            return
        option_id = ""
        target_parts = list(args)
        resolved = _speech_for_target(session, " ".join(target_parts))
        # Tenta o maior nome de morador possível e deixa o sufixo como a
        # resposta. Assim o catálogo pode introduzir aliases sem alterar o
        # parser (ex.: "falar mercador ambulante comércio").
        if resolved is None and len(args) > 1:
            for split_at in range(len(args) - 1, 0, -1):
                candidate = _speech_for_target(session, " ".join(args[:split_at]))
                if candidate is not None:
                    resolved = candidate
                    target_parts = args[:split_at]
                    option_id = " ".join(args[split_at:]).casefold()
                    break
        if resolved is None:
            await session.write_line("Essa pessoa não parece disponível para conversar aqui.")
            return
        mob, speech = resolved
        options = speech.get("options", [])
        if not isinstance(options, list):
            options = []
        if not option_id:
            opening = _pick(session, speech.get("opening", {}))
            if opening:
                await session.write_line(opening)
            for index, option in enumerate(options, start=1):
                if isinstance(option, dict):
                    await session.write_line(f"[{index}] {_pick(session, option.get('label', {}))}")
            await session.write_line("Use 'falar <morador> <número>' para responder.")
            return
        selected: dict[str, Any] | None = None
        if option_id.isdigit():
            index = int(option_id) - 1
            if 0 <= index < len(options) and isinstance(options[index], dict):
                selected = options[index]
        else:
            for option in options:
                aliases = option.get("aliases", []) if isinstance(option, dict) else []
                candidates = [str(option.get("id", "")).casefold(), *[str(alias).casefold() for alias in aliases]] if isinstance(option, dict) else []
                if option_id in candidates:
                    selected = option
                    break
        if selected is None:
            await session.write_line("A pessoa não entende essa resposta. Escolha uma das opções apresentadas.")
            return
        reply = _pick(session, selected.get("reply", {}))
        if reply:
            await session.write_line(reply)
        service_id = str(selected.get("service", ""))
        session.dialogue_context = {
            "speech_vnum": str(speech.get("vnum", "")),
            "mob_vnum": str(mob.get("vnum", "")),
            "mob_entity": str(mob.get("entity_id", "")),
            "service": service_id,
        }
        if service_id:
            await shop(session, [])

    async def shop(session: Any, args: list[str]) -> None:
        midas = host.get("midas") if host else None
        context = _shop_from_context(session)
        if midas is None or context is None or session._object_loader is None:
            await session.write_line("Converse primeiro com um comerciante que ofereça esse serviço.")
            return
        _, service = context
        offers = service.get("offers", [])
        if not isinstance(offers, list):
            offers = []
        title = _pick(session, service.get("title", {}))
        if title:
            await session.write_line(title)
        for index, offer in enumerate(offers, start=1):
            if not isinstance(offer, dict):
                continue
            item = session._object_loader.get(str(offer.get("object", "")))
            if item is None:
                continue
            output_vnum = str(offer.get("object", ""))
            if service.get("kind") == "crafted_shop":
                _ensure_artisan_stock(session, host, service, output_vnum)
                artisan_id = str(getattr(session, "dialogue_context", {}).get("mob_entity", ""))
                citadel = host.get("citadel") if host else None
                stock = len(_artisan_stock(session, artisan_id, output_vnum, citadel))
            else:
                stock = midas.shop_stock(str(service.get("id", "")), output_vnum, offer.get("quantity"))
            suffix = "esgotado" if stock == 0 else (f"{stock} disponível(is)" if stock is not None else "disponível")
            price = midas.quote(int(offer.get("price", item.get("value", 1))))
            await session.write_line(f"[{index}] {_pick(session, item.get('name', {}))} · {price} cobres · {suffix}")
        await session.write_line("Use 'comprar <número ou nome>' ou 'vender <item>'.")

    async def wallet(session: Any, args: list[str]) -> None:
        midas = host.get("midas") if host else None
        if not midas:
            await session.write_line("A balança de Midas ainda não desperta.")
            return
        await session.write_line(f"Você carrega {midas.balance(session.entity_id)} cobres.")

    async def buy(session: Any, args: list[str]) -> None:
        from yggdrasil.inventory import Inventory
        midas = host.get("midas") if host else None
        context = _shop_from_context(session)
        if not midas or session._object_loader is None or context is None:
            await session.write_line("Converse primeiro com um comerciante que ofereça esse serviço.")
            return
        if not args:
            await shop(session, [])
            return
        _, service = context
        offers = [offer for offer in service.get("offers", []) if isinstance(offer, dict)]
        query = " ".join(args).casefold()
        offer: dict[str, Any] | None = None
        if query.isdigit() and 0 < int(query) <= len(offers):
            offer = offers[int(query) - 1]
        else:
            for candidate in offers:
                item = session._object_loader.get(str(candidate.get("object", "")))
                if item is None:
                    continue
                names = [_pick(session, item.get("name", {})).casefold(), str(candidate.get("object", "")).casefold(), *[str(alias).casefold() for alias in item.get("aliases", [])]]
                if query in names or any(query and query in name for name in names):
                    offer = candidate
                    break
        if offer is None:
            await session.write_line("Essa mercadoria não consta no balcão atual.")
            return
        item_vnum = str(offer.get("object", ""))
        item = session._object_loader.get(item_vnum)
        if item is None:
            await session.write_line("A mercadoria declarada não está disponível.")
            return
        item_name = _pick(session, item.get("name", {})) or item_vnum
        crafted_id = ""
        shop_id = str(service.get("id", ""))
        artisan_id = str(getattr(session, "dialogue_context", {}).get("mob_entity", ""))
        if service.get("kind") == "crafted_shop":
            _ensure_artisan_stock(session, host, service, item_vnum)
            citadel = host.get("citadel") if host else None
            stock = _artisan_stock(session, artisan_id, item_vnum, citadel)
            if not stock:
                await session.write_line(f"{item_name} está esgotado; o artesão aguarda insumos reais.")
                return
            crafted_id = str(stock[0].get("crafted_id", ""))
        elif not midas.take_shop_stock(shop_id, item_vnum, offer.get("quantity")):
            await session.write_line(f"{item_name} está esgotado.")
            return
        price = midas.quote(int(offer.get("price", item.get("value", 1))))
        if not midas.debit(session.entity_id, price):
            if service.get("kind") != "crafted_shop":
                midas.restore_shop_stock(shop_id, item_vnum, offer.get("quantity"))
            await session.write_line(f"Você precisa de {price} cobres para {item_name}.")
            return
        added = (
            Inventory.transfer_crafted_item(
                session._tag_store, artisan_id, session.entity_id, crafted_id,
                object_loader=session._object_loader,
            ) if service.get("kind") == "crafted_shop" else Inventory.add_item(
                session._tag_store, session.entity_id, item_vnum,
                is_stackable=bool(item.get("is_stackable", False)), object_loader=session._object_loader,
            )
        )
        if not added:
            midas.credit(session.entity_id, price)
            if service.get("kind") != "crafted_shop":
                midas.restore_shop_stock(shop_id, item_vnum, offer.get("quantity"))
            await session.write_line("Seu inventário não comporta a compra.")
            return
        await session.write_line(f"Você compra {item_name} por {price} cobres.")

    def _offer_from_args(session: Any, service: dict[str, Any], args: list[str]) -> tuple[dict[str, Any] | None, dict[str, Any] | None]:
        """Resolve uma oferta declarada por índice, nome, alias ou VNUM."""
        offers = [offer for offer in service.get("offers", []) if isinstance(offer, dict)]
        if not args:
            return None, None
        query = " ".join(args).casefold()
        if query.isdigit() and 0 < int(query) <= len(offers):
            offer = offers[int(query) - 1]
            return offer, session._object_loader.get(str(offer.get("object", ""))) if session._object_loader else None
        for offer in offers:
            item = session._object_loader.get(str(offer.get("object", ""))) if session._object_loader else None
            if item is None:
                continue
            names = [_pick(session, item.get("name", {})).casefold(), str(offer.get("object", "")).casefold(), *[str(alias).casefold() for alias in item.get("aliases", [])]]
            if query in names or any(query and query in name for name in names):
                return offer, item
        return None, None

    async def order_item(session: Any, args: list[str]) -> None:
        midas = host.get("midas") if host else None
        citadel = host.get("citadel") if host else None
        context = _shop_from_context(session)
        if not midas or not citadel or context is None or session._object_loader is None:
            await session.write_line("Converse primeiro com um ferreiro ou boticário que aceite encomendas.")
            return
        _, service = context
        if service.get("kind") != "crafted_shop":
            await session.write_line("Esse balcão não aceita encomendas artesanais.")
            return
        offer, item = _offer_from_args(session, service, args)
        if offer is None or item is None:
            await session.write_line("Uso: encomendar <número ou nome do item no balcão atual>.")
            return
        context_data = getattr(session, "dialogue_context", {})
        workshop_key = f"{context_data.get('mob_vnum', '')}:{service.get('id', '')}:{offer.get('object', '')}"
        price = midas.quote(int(offer.get("price", item.get("value", 1))))
        if not midas.debit(session.entity_id, price):
            await session.write_line(f"Você precisa de {price} cobres para registrar essa encomenda.")
            return
        ok, value = citadel.place_artisan_order(session.entity_id, workshop_key, str(offer.get("object", "")), price)
        if not ok:
            midas.credit(session.entity_id, price)
            await session.write_line(str(value))
            return
        record = value if isinstance(value, dict) else {}
        item_name = _pick(session, item.get("name", {})) or str(offer.get("object", ""))
        await session.write_line(f"Encomenda {record.get('id')} registrada: {item_name}. {price} cobres ficam reservados até a retirada.")
        await session.write_line(f"Previsão mínima: ciclo urbano {record.get('earliest_cycle')}. Use 'encomendas' para acompanhar e 'retirar encomenda {record.get('id')}' no balcão.")

    async def orders(session: Any, args: list[str]) -> None:
        citadel = host.get("citadel") if host else None
        if not citadel:
            await session.write_line("Os registros de encomenda ainda não respondem.")
            return
        rows = citadel.order_summary(session.entity_id).get("records", [])
        if not rows:
            await session.write_line("Você não possui encomendas registradas.")
            return
        for row in rows:
            await session.write_line(f"{row.get('id')} · {row.get('status')} · {row.get('output')} · pedido no ciclo {row.get('created_cycle')}" + (f" · pronto no ciclo {row.get('ready_cycle')}" if row.get("ready_cycle") is not None else ""))

    async def claim_order(session: Any, args: list[str]) -> None:
        from yggdrasil.inventory import Inventory
        citadel = host.get("citadel") if host else None
        context = _shop_from_context(session)
        if not citadel or context is None or session._object_loader is None or len(args) < 2 or args[0].casefold() not in {"encomenda", "pedido"}:
            await session.write_line("Uso: retirar encomenda <EC000000> no balcão do artesão responsável.")
            return
        order_id = args[1].upper()
        ok, value = citadel.claim_artisan_order(session.entity_id, order_id)
        if not ok or not isinstance(value, dict):
            await session.write_line(str(value))
            return
        _, service = context
        dialogue = getattr(session, "dialogue_context", {})
        if str(value.get("artisan_vnum", "")) != str(dialogue.get("mob_vnum", "")) or str(value.get("service", "")) != str(service.get("id", "")):
            await session.write_line("A peça deve ser retirada no balcão do artesão que recebeu a encomenda.")
            return
        artisan_id, crafted_id = str(value.get("artisan_id", "")), str(value.get("crafted_id", ""))
        if not Inventory.transfer_crafted_item(session._tag_store, artisan_id, session.entity_id, crafted_id, object_loader=session._object_loader):
            await session.write_line("Seu inventário não comporta a encomenda; a peça continua guardada pela oficina.")
            return
        citadel.mark_order_claimed(session.entity_id, order_id)
        await session.write_line(f"Você retira a encomenda {order_id}. A autoria, qualidade e ingredientes da peça permanecem registrados.")

    async def cancel_order(session: Any, args: list[str]) -> None:
        citadel = host.get("citadel") if host else None
        midas = host.get("midas") if host else None
        if not citadel or not midas or not args:
            await session.write_line("Uso: cancelar encomenda <EC000000>.")
            return
        order_id = args[-1].upper()
        ok, value = citadel.cancel_artisan_order(session.entity_id, order_id)
        if not ok or not isinstance(value, dict):
            await session.write_line(str(value))
            return
        midas.credit(session.entity_id, int(value.get("price", 0)))
        await session.write_line(f"Encomenda {order_id} cancelada. {value.get('price', 0)} cobres foram devolvidos.")

    async def sell(session: Any, args: list[str]) -> None:
        from yggdrasil.inventory import Inventory
        midas = host.get("midas") if host else None
        context = _shop_from_context(session)
        if not midas or session._object_loader is None or context is None:
            await session.write_line("Converse primeiro com um comerciante que compre mercadorias.")
            return
        if not args:
            await session.write_line("Uso: vender <VNUM ou nome do item>.")
            return
        _, service = context
        if not bool(service.get("buyback", False)):
            await session.write_line("Esse comerciante não compra mercadorias.")
            return
        target = " ".join(args).casefold()
        from commands._helpers import describe_target
        found = describe_target(session, session.current_room, target)
        item_vnum = str(found.get("vnum", "")) if isinstance(found, dict) and found.get("type") == "item" else target
        item = session._object_loader.get(item_vnum)
        if item is None or Inventory.remove_item(session._tag_store, session.entity_id, item_vnum, qty=1) != 1:
            await session.write_line("Você não possui esse item para vender.")
            return
        multiplier = float(service.get("buyback_multiplier", 0.5))
        value = max(1, round(midas.quote(int(item.get("value", 1))) * max(0.0, min(1.0, multiplier))))
        midas.credit(session.entity_id, value)
        await session.write_line(f"Você vende {_pick(session, item.get('name', {})) or item_vnum} por {value} cobres.")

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
        raw_calendar = session._tag_store.get("WORLD", "jordh.calendar", "{}")
        try:
            calendar = json.loads(raw_calendar) if isinstance(raw_calendar, str) else {}
        except json.JSONDecodeError:
            calendar = {}
        if not isinstance(calendar, dict) or not calendar:
            await session.write_line(f"Kairós marca {labels.get(str(phase), str(phase))} sobre Aethernus.")
            return
        moons = calendar.get("moons", {}) if isinstance(calendar.get("moons"), dict) else {}
        vael, dusca = moons.get("vael", {}), moons.get("dusca", {})
        await session.write_line(
            f"Ano {calendar.get('year', 1)}, dia {calendar.get('day', 1)} de {calendar.get('month', 'Elarin')} "
            f"({calendar.get('monthEpithet', '')}). Kairós marca {labels.get(str(phase), str(phase))}."
        )
        await session.write_line(
            f"Estação: {calendar.get('seasonName', calendar.get('season', ''))} — {calendar.get('seasonClimate', '')}. "
            f"Vael está {vael.get('phaseName', 'oculta')}; Dusca está {dusca.get('phaseName', 'oculta')}."
        )

    async def whisper(session: Any, args: list[str]) -> None:
        """Experimenta uma senha em passagens adjacentes declaradas no mapa."""
        phrase = " ".join(args).strip().casefold()
        if not phrase:
            await session.write_line("Uso: sussurrar <frase>. Algumas pedras de Valedouro escutam melhor do que portas.")
            return
        room = session._room_loader.get(session.current_room) or {}
        for target in room.get("exits", {}).values():
            target_room = session._room_loader.get(target) or {}
            access = target_room.get("access", {})
            expected = str(access.get("passphrase", "")).casefold() if isinstance(access, dict) else ""
            if expected and phrase == expected:
                unlocked = getattr(session, "_secret_passages", None)
                if unlocked is None:
                    unlocked = set()
                    session._secret_passages = unlocked
                unlocked.add(target)
                await session.write_line("A pedra responde com um estalo baixo. Uma passagem antes invisível aceita seus passos.")
                return
        await session.write_line("Nada responde. Talvez a frase pertença a outra pedra — ou a outro tempo.")

    async def city(session: Any, args: list[str]) -> None:
        from yggdrasil.inventory import Inventory
        citadel = host.get("citadel") if host else None
        if not citadel:
            await session.write_line("A Cidadela ainda não organizou seus registros.")
            return
        action = args[0].lower() if args else "status"
        if action in {"status", "estado", "resumo"}:
            state = citadel.summary()
            mayor = state["mayor"]
            population = state["population"]
            defense = state["defense"]
            await session.write_line(f"{state['name']} · ciclo {state['cycle']} · prefeita: {mayor['name']} ({mayor['legitimacy']} de legitimidade).")
            await session.write_line(f"População: {population['citizens']} · moral: {population['morale']} · escassez: {state['market']['scarcity']:.2f} · guarda: {defense['garrison']}.")
            campaign = state.get("campaign", {})
            if campaign.get("status") != "idle":
                await session.write_line(f"Campanha: {campaign.get('status')} contra {campaign.get('target')} · {campaign.get('committed_units', 0)} coortes agregadas.")
            return
        if action in {"recursos", "estoque", "stocks"}:
            rows = citadel.stocks()
            await session.write_line(" · ".join(f"{category}: {value['amount']}/{value['target']}" for category, value in rows.items()))
            return
        if action in {"lideres", "líderes", "alphas"}:
            await session.write_line(" · ".join(f"{role}: {leader['name']}" for role, leader in citadel.leaders().items()))
            return
        if action in {"obras", "obra", "projetos"}:
            rows = citadel.summary()["projects"]
            await session.write_line(" · ".join(f"{project['name']}: {project['status']} ({project['progress']}%)" for project in rows.values()))
            return
        if action in {"governo", "prefeitura", "plano"}:
            state = citadel.summary()
            policy = getattr(citadel, "_state", {}).get("policy", {})
            await session.write_line(f"A prefeitura prioriza: {policy.get('priority', 'nenhuma')} desde o ciclo {policy.get('last_decision_cycle', 0)}.")
            await session.write_line("Lideranças Alpha: " + " · ".join(f"{role}: {leader['name']}" for role, leader in citadel.leaders().items()))
            return
        if action in {"rotas", "comercio", "comércio"}:
            routes = getattr(citadel, "_state", {}).get("trade_routes", {})
            await session.write_line(" · ".join(f"{route.get('origin', name)}: compra {route.get('cargo', 0)} {route.get('resource')} ({route.get('mode', 'compra')})" for name, route in routes.items() if route.get("active")) or "Nenhuma rota ativa.")
            caravans = citadel.caravan_summary()
            if caravans.get("in_transit"):
                await session.write_line("Em trânsito: " + " · ".join(f"{cargo.get('id')} {cargo.get('resource')}×{cargo.get('quantity')} chega no ciclo {cargo.get('arrival_cycle')}" for cargo in caravans["in_transit"]))
            return
        if action in {"entregar", "doar"}:
            if len(args) < 2 or session._material_loader is None:
                await session.write_line("Uso: cidade entregar <VNUM do material> [quantidade].")
                return
            material_vnum = args[1]
            quantity = max(1, int(args[2])) if len(args) > 2 and args[2].isdigit() else 1
            material = session._material_loader.get(material_vnum)
            category = material.get("category") if isinstance(material, dict) else None
            if not isinstance(category, str):
                await session.write_line("A tesouraria só recebe materiais catalogados.")
                return
            removed = Inventory.remove_item(session._tag_store, session.entity_id, material_vnum, qty=quantity)
            if removed != quantity:
                if removed:
                    Inventory.add_item(
                        session._tag_store, session.entity_id, material_vnum, qty=removed,
                        is_stackable=bool(material.get("is_stackable", False)), object_loader=session._object_loader,
                    )
                await session.write_line("Você não possui essa quantidade para entregar.")
                return
            origin = material.get("origin", {})
            source = str(origin.get("zone", "origem desconhecida")) if isinstance(origin, dict) else "origem desconhecida"
            ok, text = citadel.deposit(category, quantity, source)
            if not ok:
                Inventory.add_item(
                    session._tag_store, session.entity_id, material_vnum, qty=quantity,
                    is_stackable=bool(material.get("is_stackable", False)), object_loader=session._object_loader,
                )
            await session.write_line(text)
            return
        await session.write_line("Uso: cidade [status|recursos|lideres|obras|governo|rotas|entregar <VNUM> [quantidade]].")

    async def soul_status(session: Any, args: list[str]) -> None:
        from engines.izanami.ghost import get_ghost_expires_at, is_ghost
        from engines.izanami.spheres import get_sphere_bonuses
        if not is_ghost(session._tag_store, session.entity_id):
            await session.write_line("Sua alma permanece unida ao corpo. Nenhum limiar está aberto.")
            return
        expires_at = get_ghost_expires_at(session._tag_store, session.entity_id)
        tick = int(getattr(session, "current_tick", 0) or 0)
        remaining = max(0, expires_at - tick)
        bonuses = get_sphere_bonuses(session.entity_id)
        await session.write_line(f"Você vaga como alma em {session.current_room}. Retorno automático em {remaining} ciclo(s).")
        await session.write_line("Legado da próxima vida: " + (" · ".join(f"{effect} +{value:.0%}" for effect, value in bonuses.items()) if bonuses else "nenhuma esfera vinculada."))

    async def spheres(session: Any, args: list[str]) -> None:
        from engines.izanami.ghost import is_ghost
        from engines.izanami.spheres import list_spheres
        rows = list_spheres(session.entity_id)
        state = "aguarda o próximo ressurgimento" if is_ghost(session._tag_store, session.entity_id) else "está ativo nos motores do mundo"
        await session.write_line(f"Legado espiritual: {state}.")
        for index, sphere in enumerate(rows, start=1):
            if sphere is None:
                await session.write_line(f"Espaço {index}: vazio.")
                continue
            await session.write_line(f"Espaço {index}: {sphere['name']} · grau {sphere['level']}/3 · {sphere['effect']} +{sphere['value']:.0%}.")

    async def resurrect(session: Any, args: list[str]) -> None:
        hecate = host.get("hecate") if host else None
        if not hecate:
            await session.write_line("O rito de retorno ainda não responde às chamas de Hécate.")
            return
        if not args:
            await session.write_line("Uso: ressuscitar <nome ou id da personagem online>.")
            return
        rites = [
            (verb, element) for verb, element in hecate.effects.known_effects()
            if (hecate.effects.get(verb, element) or {}).get("spiritual_effect") == "resurrection"
        ]
        if len(rites) != 1 or session._bus is None:
            await session.write_line("Nenhum rito de retorno inequívoco foi declarado no catálogo de Hécate.")
            return
        verb, element = rites[0]
        target = args[0]
        await session._bus.emit({
            "type": "cast_attempt", "source": session.entity_id, "target": session.entity_id,
            "tick": int(getattr(session, "current_tick", 0) or 0),
            "payload": {
                "caster": session.entity_id,
                "raw_input": f"{verb} {element} no alvo {target}",
                "codex_fusions": list(session.codex.get("known_fusions", set())),
            },
        })
        await session.write_line(f"Você invoca o rito declarado de Hécate: {verb} {element}. O catálogo decide custo, alcance e resultado.")

    registry.register("wallet", wallet, aliases=["carteira", "gold", "ouro", "moedas"], domain="world")
    registry.register("talk", talk, aliases=["falar", "conversar", "dialogar"], domain="world")
    registry.register("shop", shop, aliases=["loja", "mercadorias"], domain="world")
    registry.register("buy", buy, aliases=["comprar"], domain="world")
    registry.register("sell", sell, aliases=["vender"], domain="world")
    registry.register("order", order_item, aliases=["encomendar", "encomenda", "pedir"], domain="world")
    registry.register("orders", orders, aliases=["encomendas", "pedidos"], domain="world")
    registry.register("claim", claim_order, aliases=["retirar", "recolher"], domain="world")
    registry.register("cancel", cancel_order, aliases=["cancelar"], domain="world")
    registry.register("quests", quests, aliases=["quests", "missões", "missoes"], domain="world")
    registry.register("accept", accept, aliases=["aceitar"], domain="world")
    registry.register("factions", factions, aliases=["facções", "faccoes", "facções"], domain="world")
    registry.register("pledge", pledge, aliases=["jurar", "juramento"], domain="world")
    registry.register("mutations", mutations, aliases=["mutações", "mutacoes"], domain="world")
    registry.register("time", world_time, aliases=["hora", "tempo", "kairos"], domain="world")
    registry.register("whisper", whisper, aliases=["sussurrar", "sussurra", "senha", "dizer baixo"], domain="world")
    registry.register("city", city, aliases=["cidade", "cidadela", "sarn"], domain="world")
    registry.register("soul", soul_status, aliases=["alma"], domain="world")
    registry.register("spheres", spheres, aliases=["esferas"], domain="world")
    registry.register("resurrect", resurrect, aliases=["ressuscitar"], domain="world")

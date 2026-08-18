"""Comandos dos motores de expansão: economia, destino, política e mutação."""
from __future__ import annotations

import json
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
            await session.write_line(" · ".join(f"{route.get('origin', name)}: {route.get('resource')} +{route.get('per_cycle')}/ciclo" for name, route in routes.items() if route.get("active")) or "Nenhuma rota ativa.")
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
    registry.register("buy", buy, aliases=["comprar", "loja"], domain="world")
    registry.register("sell", sell, aliases=["vender"], domain="world")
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

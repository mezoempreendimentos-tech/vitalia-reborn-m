from __future__ import annotations

"""Simulação agregada e persistente de Valedouro, a cidade do dique.

O motor não cria milhares de entidades de combate. Ele mantém população, estoques,
obras e forças como unidades agregadas; NPCs individuais continuam sob Athena.
"""

from copy import deepcopy
from datetime import datetime, timezone
import json
import math
from typing import Any

from shared.live_state import load_json, save_json


DEFAULT_STATE: dict[str, Any] = {
    "schema_version": 2,
    "city_id": "omphalia",
    "name": "Valedouro",
    "last_processed_at": 0,
    "last_world_tick": 0,
    "cycle": 0,
    "population": {"citizens": 360, "workers": 96, "refugees": 0, "morale": 62},
    "stocks": {
        "grain": {"amount": 420, "target": 520, "origins": {"Campos de Vey": 210, "Feira das Sete Amarras": 210}},
        "food": {"amount": 260, "target": 340, "origins": {"Bosque de Tior": 80, "Rio das Sete Amarras": 180}},
        "wood": {"amount": 180, "target": 220, "origins": {"Bosque de Tior": 180}},
        "metal": {"amount": 145, "target": 190, "origins": {"Colinas de Sarn": 145}},
        "leather": {"amount": 92, "target": 120, "origins": {"Pântano das Corças": 92}},
        "gem": {"amount": 38, "target": 55, "origins": {"Cratera de Khar": 38}},
        "reagent": {"amount": 76, "target": 100, "origins": {"Feira das Sete Amarras": 76}},
    },
    "leaders": {
        "mayor": {"npc_vnum": "M010101020003", "name": "Livia Marro", "institution": "prefeitura", "term_until": 48, "legitimacy": 63},
        "market": {"npc_vnum": "M010101020004", "name": "Orsino das Balanças", "institution": "mercado", "term_until": 72, "legitimacy": 58},
        "guild": {"npc_vnum": "M010101020005", "name": "Maela Ferralta", "institution": "guildas", "term_until": 72, "legitimacy": 55},
        "guard": {"npc_vnum": "M010101020006", "name": "Capitão Varo", "institution": "guarda", "term_until": 96, "legitimacy": 67},
    },
    "alpha_candidates": {
        "mayor": [
            {"npc_vnum": "M010101020003", "name": "Livia Marro", "institution": "prefeitura", "civic_weight": 65},
            {"npc_vnum": "M010101020007", "name": "Iria dos Celeiros", "institution": "prefeitura", "civic_weight": 42},
        ],
        "market": [
            {"npc_vnum": "M010101020004", "name": "Orsino das Balanças", "institution": "mercado", "civic_weight": 58},
            {"npc_vnum": "M010101020009", "name": "Nessa das Amarras", "institution": "mercado", "civic_weight": 51},
        ],
        "guild": [
            {"npc_vnum": "M010101020005", "name": "Maela Ferralta", "institution": "guildas", "civic_weight": 55},
            {"npc_vnum": "M010101020012", "name": "Davo, mestre carroceiro", "institution": "guildas", "civic_weight": 47},
        ],
        "guard": [
            {"npc_vnum": "M010101020006", "name": "Capitão Varo", "institution": "guarda", "civic_weight": 67},
            {"npc_vnum": "M010101020010", "name": "Patrulheira Sera", "institution": "guarda", "civic_weight": 52},
        ],
    },
    "policy": {"priority": "second_forge", "last_decision_cycle": 0},
    "trade_routes": {
        "feira_das_sete_amarras": {"active": True, "resource": "food", "per_cycle": 2, "origin": "Feira das Sete Amarras"},
        "campos_de_vey": {"active": True, "resource": "grain", "per_cycle": 3, "origin": "Campos de Vey"},
        "bosque_de_tior": {"active": True, "resource": "wood", "per_cycle": 1, "origin": "Bosque de Tior"},
    },
    "projects": {
        "second_forge": {"name": "Segunda forja comunal", "status": "planned", "progress": 0, "required": {"metal": 80, "wood": 55, "reagent": 20}, "crew": 12, "unlocks_room": "R010101020021", "service": "forja_comunal"},
        "granary_annex": {"name": "Anexo dos celeiros", "status": "planned", "progress": 0, "required": {"wood": 70, "metal": 25, "reagent": 10}, "crew": 10, "unlocks_room": "R010101020022", "service": "reserva_de_graos"},
        "north_watch": {"name": "Torre da Vigília Norte", "status": "planned", "progress": 0, "required": {"wood": 55, "metal": 65, "leather": 30}, "crew": 14, "unlocks_room": "R010101020023", "service": "vigia_norte"},
        "route_archive": {"name": "Arquivo das Rotas", "status": "planned", "progress": 0, "required": {"wood": 45, "reagent": 20, "food": 30}, "crew": 8, "unlocks_room": "R010101020024", "service": "mapas_de_caravana"},
    },
    "facilities": {},
    "civic_routines": {"cycle": 0, "patrol": "", "market": "", "guild": "", "last_response": ""},
    "relations": {
        "omphalia": {"stance": "home", "trust": 100, "trade": 0, "tension": 0},
        "feira_das_sete_amarras": {"stance": "trade", "trust": 54, "trade": 46, "tension": 8},
        "campos_de_vey": {"stance": "trade", "trust": 62, "trade": 38, "tension": 4},
        "bosque_de_tior": {"stance": "trade", "trust": 56, "trade": 31, "tension": 7},
        "cratera_de_khar": {"stance": "watch", "trust": 12, "trade": 8, "tension": 45},
    },
    "defense": {"garrison": 48, "horde_units": 0, "readiness": 61, "last_muster_cycle": 0},
    "campaign": {"status": "idle", "target": None, "objective": None, "committed_units": 0, "started_cycle": 0},
    "market": {"scarcity": 1.0, "prices": {"grain": 1.0, "food": 1.0, "wood": 1.0, "metal": 1.0, "leather": 1.0, "gem": 1.0, "reagent": 1.0}},
    "recent_events": [],
}


class Engine:
    name = "citadel"

    def __init__(self, config: dict[str, Any], bus: Any, tag_store: Any, room_loader: Any = None, object_loader: Any = None) -> None:
        self._config, self._bus, self._tag_store = config, bus, tag_store
        self._room_loader, self._object_loader = room_loader, object_loader
        self.interval = max(1, int(config.get("civil_interval_ticks", 12)))
        self.offline_cycle_seconds = max(60, int(config.get("offline_cycle_seconds", 300)))
        self.max_offline_cycles = max(1, int(config.get("max_offline_cycles", 4032)))
        self.election_interval = max(12, int(config.get("election_interval_cycles", 96)))
        self._state: dict[str, Any] = deepcopy(DEFAULT_STATE)

    async def on_start(self) -> None:
        saved = load_json("citadel/sarn.json", {})
        if isinstance(saved, dict):
            self._merge(self._state, saved)
        self._migrate_legacy_identity()
        now = self._now()
        last = int(self._state.get("last_processed_at", now) or now)
        elapsed_cycles = min(self.max_offline_cycles, max(0, (now - last) // self.offline_cycle_seconds))
        if elapsed_cycles:
            for _ in range(elapsed_cycles):
                self._advance_cycle(offline=True)
            self._event("offline_recovery", f"Valedouro recompôs {elapsed_cycles} ciclo(s) locais enquanto o mundo esteve desligado.")
        self._state["last_processed_at"] = now
        self._persist()

    async def on_tick(self, tick_number: int) -> None:
        self._state["last_world_tick"] = tick_number
        if tick_number % self.interval:
            return
        self._advance_cycle(offline=False)
        self._state["last_processed_at"] = self._now()
        self._persist()
        await self._emit("citadel_cycle", {"cycle": self._state["cycle"], "summary": self.summary()})

    async def on_event(self, event: dict[str, Any]) -> None:
        """Converte acontecimentos locais em respostas cívicas agregadas.

        Athena continua controlando indivíduos, mas Valedouro registra qual
        autoridade reagiu e ajusta o estado coletivo. O filtro de origem evita
        que os eventos emitidos pelo próprio motor realimentem a cidade.
        """
        if event.get("source") == self.name:
            return
        kind = str(event.get("type", ""))
        payload = event.get("payload", {})
        payload = payload if isinstance(payload, dict) else {}
        response = ""
        if kind == "resource_delivered":
            category = str(payload.get("category", ""))
            quantity = int(payload.get("quantity", 0) or 0)
            origin = str(payload.get("origin", "entrega sem origem declarada"))
            if category in self._state["stocks"] and quantity > 0:
                stock = self._state["stocks"][category]
                stock["amount"] = int(stock.get("amount", 0)) + quantity
                origins = stock.setdefault("origins", {})
                origins[origin] = int(origins.get(origin, 0)) + quantity
                response = f"Os armazéns confirmaram a entrega de {quantity} unidade(s) de {category}; Orsino atualizou a cotação."
        elif kind in {"attack", "death"} and self._is_omphalia_event(payload):
            defense = self._state["defense"]
            defense["readiness"] = min(100, int(defense.get("readiness", 0)) + (4 if kind == "attack" else 2))
            self._state["relations"]["cratera_de_khar"]["tension"] = min(100, int(self._state["relations"]["cratera_de_khar"]["tension"]) + 1)
            response = "Capitão Varo reorganizou a patrulha da muralha após o incidente urbano."
        elif kind == "quest_completed" and self._is_omphalia_event(payload):
            self._state["population"]["morale"] = min(100, int(self._state["population"]["morale"]) + 2)
            response = "O Fórum registrou o serviço prestado; a confiança cívica cresceu."
        if response:
            routines = self._state.setdefault("civic_routines", {})
            routines["last_response"] = response
            self._event("civic_response", response)
            self._persist()
            await self._emit("citadel_response", {"trigger": kind, "response": response, "summary": self.summary()})

    async def on_stop(self) -> None:
        self._state["last_processed_at"] = self._now()
        self._persist()

    def summary(self) -> dict[str, Any]:
        return {
            "name": self._state["name"],
            "cycle": self._state["cycle"],
            "population": dict(self._state["population"]),
            "mayor": dict(self._state["leaders"]["mayor"]),
            "market": dict(self._state["market"]),
            "defense": dict(self._state["defense"]),
            "campaign": dict(self._state["campaign"]),
            "projects": {key: {field: value for field, value in project.items() if field != "required"} for key, project in self._state["projects"].items()},
            "relations": deepcopy(self._state["relations"]),
        }

    def stocks(self) -> dict[str, dict[str, Any]]:
        return deepcopy(self._state["stocks"])

    def leaders(self) -> dict[str, dict[str, Any]]:
        return deepcopy(self._state["leaders"])

    def deposit(self, category: str, quantity: int, source: str) -> tuple[bool, str]:
        if quantity <= 0 or category not in self._state["stocks"]:
            return False, "Valedouro não possui armazém para esse tipo de recurso."
        stock = self._state["stocks"][category]
        stock["amount"] = int(stock.get("amount", 0)) + quantity
        origins = stock.setdefault("origins", {})
        origins[source] = int(origins.get(source, 0)) + quantity
        self._event("delivery", f"Os armazéns de Valedouro receberam {quantity} unidade(s) de {category} de {source}.")
        self._persist()
        return True, f"Valedouro registra {quantity} unidade(s) de {category} vindas de {source}."

    def withdraw(self, category: str, quantity: int, consumer: str) -> tuple[bool, str]:
        """Debita uma reserva urbana antes que um ofício a transforme em item."""
        if quantity <= 0 or category not in self._state["stocks"]:
            return False, "Reserva urbana inválida."
        stock = self._state["stocks"][category]
        if int(stock.get("amount", 0)) < quantity:
            return False, f"Valedouro não possui {category} suficiente para esse trabalho."
        stock["amount"] = int(stock.get("amount", 0)) - quantity
        self._event("artisan_withdrawal", f"{consumer} retirou {quantity} unidade(s) de {category} dos armazéns.")
        self._persist()
        return True, f"Reserva de {category} debitada para {consumer}."

    def _advance_cycle(self, offline: bool) -> None:
        state = self._state
        state["cycle"] = int(state.get("cycle", 0)) + 1
        cycle = state["cycle"]
        citizens = int(state["population"].get("citizens", 0))
        raw_calendar = self._tag_store.get("WORLD", "jordh.calendar", "{}")
        try:
            calendar = json.loads(raw_calendar) if isinstance(raw_calendar, str) else {}
            influences = calendar.get("influences", {}) if isinstance(calendar, dict) else {}
            food_multiplier = float(influences.get("food_consumption_multiplier", 1.0))
            harvest_multiplier = float(influences.get("harvest_multiplier", 1.0))
        except (TypeError, ValueError, json.JSONDecodeError):
            food_multiplier, harvest_multiplier = 1.0, 1.0
        food_need = max(1, math.ceil((citizens // 90) * food_multiplier))
        state["seasonal_pressure"] = {
            "season": str(calendar.get("season", "unknown")) if isinstance(calendar, dict) else "unknown",
            "food_multiplier": round(food_multiplier, 3),
            "harvest_multiplier": round(harvest_multiplier, 3),
        }
        grain = state["stocks"]["grain"]
        food = state["stocks"]["food"]
        consumed_grain = min(food_need, int(grain["amount"]))
        grain["amount"] -= consumed_grain
        remaining = food_need - consumed_grain
        consumed_food = min(remaining, int(food["amount"]))
        food["amount"] -= consumed_food
        if consumed_grain + consumed_food < food_need:
            state["population"]["morale"] = max(0, int(state["population"]["morale"]) - 3)
            self._event("shortage", "Os celeiros não cobriram a ração cívica; o humor da cidade caiu.")
        else:
            state["population"]["morale"] = min(100, int(state["population"]["morale"]) + 1)
        self._advance_logistics()
        self._price_market()
        self._choose_and_progress_project()
        self._advance_relations()
        self._advance_defense()
        if not offline:
            self._advance_civic_routines()
        if cycle % self.election_interval == 0:
            self._hold_election()
        if not offline and cycle % 6 == 0:
            self._event("civic_routine", "Patrulhas trocaram turno, mercadores recalcularam preços e as guildas publicaram as encomendas do dia.")

    def _price_market(self) -> None:
        pressures: list[float] = []
        for category, stock in self._state["stocks"].items():
            target = max(1, int(stock.get("target", 1)))
            ratio = max(0.0, min(2.5, 1 - (int(stock.get("amount", 0)) / target)))
            price = round(1.0 + ratio * 1.6, 2)
            self._state["market"]["prices"][category] = price
            pressures.append(price)
        self._state["market"]["scarcity"] = round(sum(pressures) / max(1, len(pressures)), 2)

    def _advance_logistics(self) -> None:
        """Faz rotas comerciais entregarem carga agregada, sem criar NPCs individuais de caravana."""
        for route_name, route in self._state.get("trade_routes", {}).items():
            if not route.get("active"):
                continue
            resource = str(route.get("resource", ""))
            stock = self._state["stocks"].get(resource)
            relation = self._state["relations"].get(route_name)
            if stock is None or relation is None:
                continue
            trust = int(relation.get("trust", 50))
            delivery = max(0, int(route.get("per_cycle", 0)) + (1 if trust >= 65 else 0))
            if not delivery:
                continue
            stock["amount"] = int(stock.get("amount", 0)) + delivery
            origin = str(route.get("origin", route_name))
            origins = stock.setdefault("origins", {})
            origins[origin] = int(origins.get(origin, 0)) + delivery
            relation["trade"] = min(100, int(relation.get("trade", 0)) + 1)
        if self._state["cycle"] % 8 == 0:
            self._event("caravans", "Caravanas civis entregaram suprimentos de zonas aliadas; cada carga foi registrada por origem.")

    def _choose_and_progress_project(self) -> None:
        projects = self._state["projects"]
        active = next((project for project in projects.values() if project["status"] == "building"), None)
        if active is None:
            candidates = [(key, project) for key, project in projects.items() if project["status"] == "planned"]
            if not candidates:
                return
            priority = self._choose_civic_priority(candidates)
            candidates.sort(key=lambda pair: (0 if pair[0] == priority else 1, pair[0]))
            chosen_key, chosen = candidates[0]
            if all(int(self._state["stocks"][resource]["amount"]) >= int(amount) for resource, amount in chosen["required"].items()):
                for resource, amount in chosen["required"].items():
                    self._state["stocks"][resource]["amount"] -= int(amount)
                chosen["status"] = "building"
                self._state["policy"] = {"priority": chosen_key, "last_decision_cycle": self._state["cycle"]}
                self._event("project_started", f"A prefeitura destinou recursos para {chosen['name']}.")
                active = chosen
        if active is not None:
            active["progress"] = min(100, int(active["progress"]) + max(1, int(active["crew"]) // 3))
            if active["progress"] >= 100:
                active["status"] = "complete"
                self._state.setdefault("facilities", {})[self._project_key(active)] = {
                    "room": active["unlocks_room"], "service": active.get("service", "urban_service"), "opened_cycle": self._state["cycle"],
                }
                self._event("project_complete", f"{active['name']} foi concluída; {active['unlocks_room']} passa a servir a Cidadela.")

    def _choose_civic_priority(self, candidates: list[tuple[str, dict[str, Any]]]) -> str:
        stocks = self._state["stocks"]
        morale = int(self._state["population"]["morale"])
        tension = max((int(value.get("tension", 0)) for value in self._state["relations"].values()), default=0)
        food_gap = max(0, int(stocks["grain"]["target"]) - int(stocks["grain"]["amount"]))
        food_gap += max(0, int(stocks["food"]["target"]) - int(stocks["food"]["amount"]))
        scores = {
            "second_forge": max(0, int(stocks["metal"]["amount"]) - int(stocks["metal"]["target"]) // 2) + int(self._state["leaders"]["guild"]["legitimacy"]),
            "granary_annex": food_gap * 2 + max(0, 70 - morale),
            "north_watch": tension * 2 + max(0, 60 - int(self._state["defense"]["readiness"])),
            "route_archive": int(self._state["relations"]["feira_das_sete_amarras"]["trade"]) + int(self._state["leaders"]["market"]["legitimacy"]),
        }
        available = {key for key, _ in candidates}
        return max(available, key=lambda key: (scores.get(key, 0), key))

    def _advance_relations(self) -> None:
        for city, relation in self._state["relations"].items():
            if city == "omphalia":
                continue
            if relation["stance"] == "trade":
                relation["trade"] = min(100, int(relation["trade"]) + 1)
                relation["trust"] = min(100, int(relation["trust"]) + 1)
            elif relation["stance"] == "watch":
                relation["tension"] = min(100, int(relation["tension"]) + (1 if self._state["market"]["scarcity"] > 1.8 else 0))

    def _advance_defense(self) -> None:
        defense = self._state["defense"]
        hostile_relations = [(city, relation) for city, relation in self._state["relations"].items() if city != "omphalia"]
        target, target_relation = max(hostile_relations, key=lambda pair: (int(pair[1].get("tension", 0)), pair[0]))
        tension = int(target_relation.get("tension", 0))
        defense["readiness"] = max(0, min(100, int(defense["readiness"]) + (1 if self._state["stocks"]["metal"]["amount"] > 30 else -1)))
        if tension >= 70 and int(defense["horde_units"]) == 0:
            units = max(3, min(18, int(defense["garrison"]) // 4))
            defense["horde_units"] = units
            defense["last_muster_cycle"] = self._state["cycle"]
            self._event("horde_mustered", f"A guarda reuniu uma horda de {units} coortes agregadas, sem materializar milhares de soldados individuais.")
        campaign = self._state["campaign"]
        if tension >= 85 and int(defense["horde_units"]) >= 10 and campaign.get("status") == "idle":
            campaign.update({
                "status": "mobilized", "target": target, "objective": "coercive_trade_or_siege",
                "committed_units": int(defense["horde_units"]), "started_cycle": self._state["cycle"],
            })
            self._event("campaign_mobilized", f"O conselho autorizou {campaign['committed_units']} coortes contra {target}; a cidade tentará impor comércio ou preparar cerco conforme a diplomacia evoluir.")
        elif campaign.get("status") == "mobilized" and tension < 55:
            campaign.update({"status": "withdrawn", "objective": "diplomatic_settlement", "committed_units": 0})
            defense["horde_units"] = 0
            self._event("campaign_withdrawn", f"A tensão com {target} cedeu; a horda retornou a Valedouro sem iniciar cerco.")

    def _hold_election(self) -> None:
        morale = int(self._state["population"]["morale"])
        scarcity = int(float(self._state["market"]["scarcity"]) * 10)
        tension = max((int(value.get("tension", 0)) for value in self._state["relations"].values()), default=0)
        for role, candidates in self._state.get("alpha_candidates", {}).items():
            def score(candidate: dict[str, Any]) -> int:
                base = int(candidate.get("civic_weight", 0))
                if role == "mayor":
                    return base + morale - scarcity
                if role == "market":
                    return base + int(self._state["relations"]["feira_das_sete_amarras"]["trade"]) - scarcity
                if role == "guild":
                    return base + int(self._state["stocks"]["metal"]["amount"]) // 10
                return base + int(self._state["defense"]["readiness"]) - tension // 4
            winner = max(candidates, key=lambda candidate: (score(candidate), candidate["npc_vnum"]))
            previous = self._state["leaders"].get(role, {})
            legitimacy = max(10, min(100, score(winner)))
            self._state["leaders"][role] = {
                "npc_vnum": winner["npc_vnum"], "name": winner["name"], "institution": winner["institution"],
                "term_until": self._state["cycle"] + self.election_interval, "legitimacy": legitimacy,
            }
            if previous.get("npc_vnum") != winner["npc_vnum"]:
                self._event("alpha_succession", f"{winner['name']} assumiu a liderança de {winner['institution']} após deliberação do Fórum.")
        mayor = self._state["leaders"]["mayor"]
        self._event("election", f"O Fórum das Lanternas confirmou {mayor['name']} na prefeitura; legitimidade atual: {mayor['legitimacy']}.")

    def _advance_civic_routines(self) -> None:
        """Registra agendas públicas sem mover milhares de NPCs a cada pulso."""
        routines = self._state.setdefault("civic_routines", {})
        cycle = int(self._state["cycle"])
        guard = self._state["leaders"]["guard"]["name"]
        market = self._state["leaders"]["market"]["name"]
        guild = self._state["leaders"]["guild"]["name"]
        patrols = ("Portão do Eixo → Muralha Norte", "Muralha Norte → Doca das Amarras", "Doca das Amarras → Portão do Eixo")
        routines.update({
            "cycle": cycle,
            "patrol": f"{guard}: {patrols[cycle % len(patrols)]}",
            "market": f"{market}: revisão de escassez e rotas de carga.",
            "guild": f"{guild}: distribuição de encomendas e aprendizes.",
        })

    @staticmethod
    def _project_key(project: dict[str, Any]) -> str:
        return next((key for key, value in DEFAULT_STATE["projects"].items() if value["unlocks_room"] == project.get("unlocks_room")), str(project.get("unlocks_room", "urban_service")))

    @staticmethod
    def _is_omphalia_event(payload: dict[str, Any]) -> bool:
        room = str(payload.get("room", payload.get("room_vnum", "")))
        return room.startswith("R01010102")

    def _event(self, kind: str, text: str) -> None:
        events = self._state.setdefault("recent_events", [])
        events.append({"cycle": self._state.get("cycle", 0), "kind": kind, "text": text, "at": self._now()})
        self._state["recent_events"] = events[-80:]

    async def _emit(self, kind: str, payload: dict[str, Any]) -> None:
        await self._bus.emit({"type": kind, "source": self.name, "target": "WORLD", "tick": self._state.get("last_world_tick", 0), "timestamp": datetime.now(timezone.utc).isoformat(), "priority": "low", "payload": payload})

    def _persist(self) -> None:
        save_json("citadel/sarn.json", self._state)

    def _migrate_legacy_identity(self) -> None:
        """Preserva o salvamento local anterior, trocando somente os rótulos públicos."""
        self._state["city_id"] = "omphalia"
        self._state["name"] = "Valedouro"
        relations = self._state.setdefault("relations", {})
        legacy_home = relations.pop("cidadela_de_sarn", None)
        relations["omphalia"] = legacy_home or {"stance": "home", "trust": 100, "trade": 0, "tension": 0}

    @staticmethod
    def _merge(base: dict[str, Any], saved: dict[str, Any]) -> None:
        for key, value in saved.items():
            if isinstance(value, dict) and isinstance(base.get(key), dict):
                Engine._merge(base[key], value)
            else:
                base[key] = value

    @staticmethod
    def _now() -> int:
        return int(datetime.now(timezone.utc).timestamp())

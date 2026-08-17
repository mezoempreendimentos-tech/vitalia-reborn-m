"""Comandos de herança, vocação e proficiências da personagem."""
from __future__ import annotations

import time
from typing import Any

from yggdrasil import character, heritage, skills


def register(registry: Any, host: Any = None) -> None:
    async def lineage(session: Any, args: list[str]) -> None:
        if not args:
            choices = ", ".join(f"{key} ({data['label']})" for key, data in heritage.HERITAGES.items())
            await session.write_line(f"Heranças: {choices}. Uso: herança <nome>.")
            return
        ok, result = heritage.choose_heritage(session._tag_store, session.entity_id, args[0].lower())
        await session.write_line(f"{'Herança selada: ' if ok else ''}{result}")

    async def vocation(session: Any, args: list[str]) -> None:
        if not args:
            choices = ", ".join(f"{key} ({data['label']})" for key, data in heritage.VOCATIONS.items())
            await session.write_line(f"Vocações: {choices}. Uso: vocação <nome>.")
            return
        ok, result = heritage.choose_vocation(session._tag_store, session.entity_id, args[0].lower())
        await session.write_line(f"{'Vocação assumida: ' if ok else ''}{result}")

    async def skill_list(session: Any, args: list[str]) -> None:
        identity = heritage.describe(session._tag_store, session.entity_id)
        rows = [f"{skill_name}: {skills.get_level(session._tag_store, session.entity_id, skill_name)}" for skill_name in skills.ALL_SKILLS]
        await session.write_line(f"Herança: {identity['heritage']} · Vocação: {identity['vocation']}")
        await session.write_line("Skills: " + " · ".join(rows))
        await session.write_line("Técnicas despertas: " + (", ".join(identity["abilities"]) or "nenhuma"))

    async def score(session: Any, args: list[str]) -> None:
        identity = heritage.describe(session._tag_store, session.entity_id)
        level = character.get_level(session._tag_store, session.entity_id)
        xp = int(character.get_xp(session._tag_store, session.entity_id))
        await session.write_line(f"{identity['heritage']} {identity['vocation']} · nível {level} · {xp}/{character.get_xp_to_next(session._tag_store, session.entity_id)} XP")

    async def train(session: Any, args: list[str]) -> None:
        identity = heritage.describe(session._tag_store, session.entity_id)
        available = identity["abilities"]
        if not args:
            await session.write_line("Técnicas treináveis: " + (", ".join(available) or "nenhuma") + ". Uso: treinar <técnica>.")
            return
        skill_name = args[0].lower()
        if skill_name not in available:
            await session.write_line("Essa técnica não pertence à sua herança ou vocação.")
            return
        cooldown_key = f"progression.train_until.{skill_name}"
        now = time.monotonic()
        ready_at = float(session._tag_store.get(session.entity_id, cooldown_key) or 0.0)
        if now < ready_at:
            await session.write_line("Você ainda está assimilando o último treino dessa técnica.")
            return
        previous = skills.get_level(session._tag_store, session.entity_id, skill_name)
        leveled = skills.add_xp(session._tag_store, session.entity_id, skill_name, 5)
        unlocked_nodes = heritage.refresh_vocation_progress(session._tag_store, session.entity_id)
        session._tag_store.set(session.entity_id, cooldown_key, now + 3.0)
        current = skills.get_level(session._tag_store, session.entity_id, skill_name)
        if leveled:
            await session.write_line(f"Seu treino em {skill_name} amadurece: {previous} → {current}.")
        else:
            await session.write_line(f"Você treina {skill_name}. Proficiência atual: {current}.")
        if unlocked_nodes:
            labels = {node["key"]: node["title"] for node in heritage.vocation_tree(session._tag_store, session.entity_id)}
            await session.write_line("Novo nó de vocação: " + ", ".join(labels.get(key, key) for key in unlocked_nodes) + ".")

    registry.register("heritage", lineage, aliases=["herança", "heranca", "race", "raça", "raca"], domain="progression")
    registry.register("vocation", vocation, aliases=["vocação", "vocacao", "class", "classe"], domain="progression")
    registry.register("skills", skill_list, aliases=["skill", "perícias", "pericias", "habilidades"], domain="progression")
    registry.register("score", score, aliases=["status", "ficha"], domain="progression")
    registry.register("train", train, aliases=["treinar", "treina", "practice", "praticar"], domain="progression")

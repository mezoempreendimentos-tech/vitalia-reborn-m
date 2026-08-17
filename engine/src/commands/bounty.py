"""Comandos textuais de orientação para contratos de recompensa."""
from __future__ import annotations

from typing import Any


async def contracts(session: Any, args: list[str]) -> None:
    await session.write("&cContratos de recompensa&0 vivem no painel &wContratos&0 da interface web. Derrote um caçador de recompensa e resgate a prova por lá.\r\n")


async def leaderboard(session: Any, args: list[str]) -> None:
    await session.write("&cPlacar de caçadas&0 disponível na aba &wContratos&0 do terminal web.\r\n")


def register(registry: Any, host: Any = None, **_: Any) -> None:
    registry.register("bounties", contracts, aliases=["contratos", "recompensas"], domain="bounty")
    registry.register("leaderboard", leaderboard, aliases=["placar", "ranking", "rankingcaçadas"], domain="bounty")

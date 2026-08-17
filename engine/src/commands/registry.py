"""Sistema de comandos — registry, parser, e dispatcher.

Comandos têm um nome canônico (inglês) e uma lista de aliases bilíngues.
Ex: 'look' (canônico) com aliases ['olhar', 'olha', 'l', 'examinar', 'exam', 'exa'].

Os aliases são carregados do command_aliases.toml na v0.1.
"""
from __future__ import annotations

import logging
from pathlib import Path
from typing import Any, Awaitable, Callable

import tomllib

log = logging.getLogger("yggdrasil.commands.registry")

# Tipo do handler de comando: recebe a sessão e a lista de args.
CommandHandler = Callable[[Any, list[str]], Awaitable[None]]


class CommandRegistry:
    """Registro de comandos com aliases bilíngues."""

    def __init__(self) -> None:
        self._handlers: dict[str, CommandHandler] = {}
        self._aliases: dict[str, str] = {}
        self._direction_aliases: dict[str, str] = {}  # alias → direção canônica (north, south, ...)
        self._domain: dict[str, str] = {}  # command_name → domain name

    def register(
        self,
        name: str,
        handler: CommandHandler,
        aliases: list[str] | None = None,
        domain: str | None = None,
    ) -> None:
        """Registra um comando e seus aliases."""
        name = name.lower()
        self._handlers[name] = handler
        for alias in aliases or []:
            self._aliases[alias.lower()] = name
        if domain is not None:
            self._domain[name] = domain
        log.debug("comando registrado: '%s' (domain=%s) com aliases %s", name, domain, aliases or [])

    def load_aliases_from_toml(self, path: Path) -> None:
        """Carrega aliases adicionais de um arquivo TOML.

        O TOML tem o formato:
            [commands]
            quit = ["sair", "q", "bye", "tchau"]
            help = ["ajuda", "h", "?"]
            [directions]
            north = ["north", "n", "norte"]
        """
        if not path.exists():
            log.debug("aliases toml não existe: %s", path)
            return
        with open(path, "rb") as f:
            data = tomllib.load(f)
        for cmd, aliases in data.get("commands", {}).items():
            cmd = cmd.lower()
            if cmd in self._handlers:
                for alias in aliases:
                    self._aliases[alias.lower()] = cmd
                log.debug("aliases carregados para '%s': %s", cmd, aliases)
        # Direções
        for canonical, aliases in data.get("directions", {}).items():
            canonical = canonical.lower()
            for alias in aliases:
                self._direction_aliases[alias.lower()] = canonical
            log.debug("aliases de direção para '%s': %s", canonical, aliases)

    def resolve(self, input_str: str) -> tuple[str | None, list[str]]:
        """Resolve input para (command_name, args).

        Tenta match da frase mais longa (até 4 palavras) pra mais curta (1
        palavra). Suporta aliases multi-palavra tipo "definir casa" → sethome.
        """
        parts = input_str.strip().lower().split()
        if not parts:
            return None, []
        # Tenta match de frase mais longa pra mais curta (até 4 palavras)
        for n in range(min(len(parts), 4), 0, -1):
            phrase = " ".join(parts[:n])
            if phrase in self._aliases:
                return self._aliases[phrase], parts[n:]
        # Sem match de alias — vê se a primeira palavra é um comando canônico
        if parts[0] in self._handlers:
            return parts[0], parts[1:]
        return None, parts

    async def dispatch(self, session: Any, input_str: str) -> None:
        """Despacha o input para o handler registrado.

        Se o input for uma direção conhecida (ex: 'norte', 'n'), chama
        o handler de 'go' com a direção normalizada como argumento.
        Se o comando não existir, envia 'commands.unknown'.
        Se houver craft_state ativo, redireciona o input pra cmd_craft
        (comandos stateful como craft assumem o controle do input).
        """
        # Craft stateful: se há craft_state ativo, qualquer input vai pro craft
        # (exceto 'cancelar' / 'sair' / Ctrl+C-like que precisam de escape)
        if getattr(session, "craft_state", None) is not None:
            low = input_str.strip().lower()
            if low in ("cancelar", "cancel"):
                await self._try_call("craft", session, ["cancelar"])
                return
            await self._try_call("craft", session, input_str.strip().split())
            return
        canonical, args = self.resolve(input_str)
        if canonical is None:
            # Tenta resolver como direção
            parts = input_str.strip().lower().split()
            if parts and parts[0] in self._direction_aliases:
                direction = self._direction_aliases[parts[0]]
                if "go" in self._handlers:
                    await self._try_call("go", session, [direction])
                    return
            await session.write_line(session.t("commands.unknown"))
            return
        await self._try_call(canonical, session, args)

    async def _try_call(self, name: str, session: Any, args: list[str]) -> None:
        """Chama um handler isolando exceções."""
        try:
            await self._handlers[name](session, args)
        except Exception as e:  # noqa: BLE001
            log.exception("handler '%s' falhou: %s", name, e)
            await session.write_line(session.t("commands.error"))

    def list_commands(self) -> list[str]:
        """Retorna os nomes canônicos registrados."""
        return sorted(self._handlers.keys())

    def domain_of(self, name: str) -> str | None:
        """Retorna o domínio de um comando, ou None."""
        return self._domain.get(name.lower())

    def commands_by_domain(self) -> dict[str, list[str]]:
        """Retorna mapeamento domain → [commands]."""
        result: dict[str, list[str]] = {}
        for cmd, domain in self._domain.items():
            result.setdefault(domain, []).append(cmd)
        for k in result:
            result[k].sort()
        return result

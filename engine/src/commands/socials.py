"""Comandos de sociais — emote + 104 sociais PT-BR.

Os sociais são carregados de data/i18n/socials_pt.json no boot e cada um
vira um comando individual no registry. Funciona em 4 modos:
  - sem-alvo
  - com-alvo
  - alvo=self
  - alvo-inexistente

Placeholders: {actor}, {target}, {actor_subj}, {target_subj},
{actor_pos}, {target_pos}.
"""
from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from yggdrasil.engine_host import EngineHost

log = logging.getLogger("yggdrasil.commands.socials")

_DEFAULT_SOCIALS_JSON = Path("data/i18n/socials_pt.json")

_SOCIALS: dict[str, dict[str, dict]] = {}


def load_socials(path: Path | None = None, lang: str = "pt") -> int:
    """Carrega sociais do JSON. Retorna a quantidade carregada."""
    p = path or _DEFAULT_SOCIALS_JSON
    if not p.exists():
        log.warning("socials: arquivo não existe: %s", p)
        return 0
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as e:
        log.error("socials: falha ao ler %s: %s", p, e)
        return 0
    socials = data.get("socials", [])
    _SOCIALS.setdefault(lang, {})
    for s in socials:
        _SOCIALS[lang][s["name"]] = s
    log.info("socials: %d carregado(s) de %s (lang=%s)", len(socials), p, lang)
    return len(socials)


# Mapeamento manual de alguns sociais EN → PT-BR.
_SOCIAL_PT_DICT: dict[str, list[str]] = {
    "accuse": ["acusar", "acusa"],
    "applaud": ["aplaudir", "aplaude", "palma", "palmas"],
    "beg": ["suplicar", "implorar", "suplica", "implora"],
    "bleed": ["sangrar", "sangra"],
    "blush": ["ruborizar", "corar", "ruboriza", "cora"],
    "bounce": ["saltar", "saltita"],
    "bow": ["reverenciar", "curvar", "reverencia", "curva"],
    "brb": ["voltar", "volta logo"],
    "burp": ["arrotar", "arrota"],
    "cackle": ["gargalhar", "gargalha"],
    "chuckle": ["rir", "ri"],
    "clap": ["bater palma", "bater palmas"],
    "comb": ["pentear", "penteia"],
    "comfort": ["consolar", "consola"],
    "cough": ["tossir", "tosse"],
    "cringe": ["encolher", "encolhe"],
    "cry": ["chorar", "chora"],
    "cuddle": ["acariciar", "aconchegar", "acaricia", "aconchega"],
    "curse": ["xingar", "amaldiçoar", "xinga", "amaldiçoa"],
    "curtsey": ["reverência feminina", "mesura"],
    "dance": ["dançar", "dança"],
    "daydream": ["sonhar acordado", "devanear", "devaneia"],
    "drool": ["babar", "baba"],
    "embrace": ["abraçar", "abraça"],
    "fart": ["peidar", "peida", "soltar pum"],
    "flip": ["cambalhotar", "cambalhota"],
    "flirt": ["flertar", "flerta", "paquerar", "paquera"],
    "fondle": ["acariciar (de leve)", "afagar", "afaga"],
    "french": ["beijar (francês)", "beijo francês", "beijo frances"],
    "frown": ["franzir a testa", "franze"],
    "gasp": ["arfar", "sufocar", "arfa"],
    "giggle": ["rir (tonto)", "risonho"],
    "glare": ["encarar", "encara", "fulgurar"],
    "grin": ["sorrir (malicioso)", "sorriso malicioso"],
    "groan": ["gemido", "gemer", "geme"],
    "grope": ["apalpar", "apalpa"],
    "grovel": ["humilhar", "rastejar", "humilha", "rasteja"],
    "growl": ["rosnar", "rosna"],
    "grumble": ["reclamar", "reclama", "murmurar"],
    "halt": ["parar", "para"],
    "hand": ["mão", "dar a mão"],
    "happy": ["alegre", "feliz"],
    "hello": ["olá", "oi", "ola"],
    "highfive": ["toca aqui", "batida de mãos"],
    "hug": ["abraçar (forte)", "abraço"],
    "hungry": ["faminto", "com fome"],
    "kick": ["chutar", "chute", "pontapear"],
    "kiss": ["beijar", "beija", "beijo"],
    "laugh": ["rir (alto)", "riso"],
    "lick": ["lamber", "lambe"],
    "listen": ["ouvir", "ouve", "escuta"],
    "love": ["amar", "ama", "amor"],
    "massage": ["massagear", "massagem", "massageia"],
    "moan": ["gemido (baixo)", "geme"],
    "mohawk": ["moicano", "cabelo moicano"],
    "mourn": ["lamentar", "lamenta", "chorar (luto)"],
    "nibble": ["mordiscar", "mordisca"],
    "nod": ["acenou (com a cabeça)", "acenar com a cabeça"],
    "nudge": ["cutucar (leve)", "cutuca"],
    "pat": ["tapinha", "dar tapinha"],
    "peer": ["olhar (de perto)", "encarar", "olhar fixamente"],
    "point": ["apontar", "aponta"],
    "poke": ["cutucar", "cutuca"],
    "ponder": ["ponderar", "pondera", "refletir"],
    "pout": ["fazer bico", "faz bico"],
    "puke": ["vomitar", "vomita"],
    "punch": ["socar", "soco", "soca"],
    "purr": ["ronronar", "ronrona"],
    "raise": ["levantar", "eleva"],
    "roar": ["rugir", "ruge"],
    "rofl": ["rindo (rolando)", "rir muito"],
    "roll": ["rolar", "rola"],
    "ruffle": ["bagunçar", "bagunça"],
    "scratch": ["arranhar", "coçar", "arranha", "coça"],
    "scream": ["gritar (alto)", "grito", "berrar"],
    "shake": ["sacudir", "sacode", "tremer"],
    "shiver": ["arrepiar", "tremer (frio)", "arrepio"],
    "shrug": ["dar de ombros", "encolher ombros"],
    "sigh": ["suspirar", "suspiro", "suspira"],
    "sing": ["cantar", "canta"],
    "slap": ["estapear", "tapa", "estapea"],
    "smirk": ["sorrir (sorrateiro)", "sorriso de lado"],
    "snap": ["estalar (dedos)", "estalido"],
    "snarl": ["rosnar (mostrar dentes)", "rosna feroz"],
    "sneeze": ["espirrar", "espirro"],
    "snicker": ["rir (malicioso)", "risinho"],
    "sniff": ["fungar", "funga", "cheirar"],
    "snore": ["roncar", "ronco", "ronca"],
    "snort": ["fungar (desdenho)", "bufar", "bufa"],
    "sob": ["soluçar", "soluço", "soluça"],
    "spank": ["dar palmada", "palmada"],
    "spit": ["cuspir", "cospe", "cuspida"],
    "squeeze": ["apertar", "aperto", "aperta"],
    "stare": ["olhar (fixo)", "encarar (fixo)"],
    "steam": ["soltar vapor", "soltar pressão"],
    "strut": ["andar (empavonado)", "empavonar"],
    "sulk": ["amuar", "amua", "fazer cara feia"],
    "swat": ["esbofetear", "tapa forte"],
    "swoon": ["desmaiar", "desmaia"],
    "tackle": ["derrubar (com tudo)", "tacklear"],
    "tap": ["bater (leve)", "tapinha"],
    "taunt": ["provocar", "provoca", "zombar", "zomba"],
    "thank": ["agradecer", "agradece", "obrigado", "obrigada"],
    "think": ["pensar", "pensa", "refletir"],
    "thumb": ["polegar (cochichar)", "polegar"],
    "tickle": ["fazer cócegas", "cócegas"],
    "tongue": ["língua (mostrar)", "mostrar a língua"],
    "twiddle": ["rodar (polegar)", "mexer polegares"],
    "wave": ["acenou (tchau)", "acenar", "acenou"],
    "whine": ["choramingar", "choraminga", "reclamar"],
    "whistle": ["assobiar", "assobia"],
    "wiggle": ["menear", "meneio", "meneia"],
    "wink": ["piscadela", "piscar (olho)"],
    "yawn": ["bocejar", "bocejo", "boceja"],
    "yodel": ["cantar (tirolês)", "tirolirar"],
}


def _social_pt_aliases(name: str) -> list[str]:
    """Gera aliases PT-BR a partir do nome do social EN."""
    if name in _SOCIAL_PT_DICT:
        return [name] + _SOCIAL_PT_DICT[name]
    aliases = [name, name + "ar"]
    seen = set()
    result = []
    for a in aliases:
        if a not in seen:
            seen.add(a)
            result.append(a)
    return result


def _find_target(session: Any, name: str) -> Any | None:
    room = session.current_room
    if session._mob_loader is not None:
        mob = session._mob_loader.find_by_name(room, name)
        if mob is not None:
            from yggdrasil.mob_spawn import is_mob_alive
            if is_mob_alive(session._tag_store, mob.get("vnum", "")):
                return ("mob", mob)
    if session._node_loader is not None:
        node = session._node_loader.find_by_name(room, name)
        if node is not None:
            return ("node", node)
    return None


def _actor_name(session: Any) -> str:
    name = getattr(session, "player_name", None) or getattr(session, "_player_name", None)
    if name:
        return name
    return "alguém"


def _target_name(target: tuple[str, dict]) -> str:
    from yggdrasil.i18n import pick
    kind, data = target
    name = data.get("name", {})
    if isinstance(name, dict):
        return pick(name, "pt")
    return str(name)


def _render(template: str, actor: str, target: str | None) -> str:
    if not template:
        return ""
    s = template
    s = s.replace("{actor}", actor)
    if target is not None:
        s = s.replace("{target}", target)
        s = s.replace("{target_subj}", target)
        s = s.replace("{target_pos}", target)
    s = s.replace("{actor_subj}", actor)
    s = s.replace("{actor_pos}", actor)
    s = s.replace("{actor_rel}", actor)
    return s


def _make_social_handler(name: str) -> Any:
    async def handler(session: Any, args: list[str]) -> None:
        """Handler de um social individual (sorriso, acenar, etc.) — gerencia no_arg/auto/found/not_found."""
        s = _SOCIALS.get("pt", {}).get(name)
        if s is None:
            await session.write_line(session.t("socials.not_found", name=name))
            return
        actor = _actor_name(session)
        target = None
        if args:
            t = _find_target(session, args[0])
            if t is not None:
                target = _target_name(t)
        if not args:
            msg = _render(s.get("char_no_arg", ""), actor, None)
            if msg:
                await session.write_line(msg)
            return
        if target and target.lower() == actor.lower():
            msg = _render(s.get("char_auto", ""), actor, target)
            if msg:
                await session.write_line(msg)
            return
        if target is not None:
            msg = _render(s.get("char_found", ""), actor, target)
            if msg:
                await session.write_line(msg)
            return
        not_found = s.get("not_found", "")
        if not_found:
            await session.write_line(not_found)
        else:
            await session.write_line(session.t("socials.nothing_here", name=args[0]))
    return handler


def register(registry: Any, host: "EngineHost | None") -> None:
    """Registra os 104 sociais + emote, socials, : como comandos."""
    loaded = load_socials()
    if loaded == 0:
        log.warning("socials: nenhum social carregado")

    async def cmd_emote(session: Any, args: list[str]) -> None:
        """Emote livre (`/sorriso`) — broadcast na sala."""
        if not args:
            await session.write_line(session.t("socials.usage"))
            return
        actor = _actor_name(session)
        await session.write_line(
            session.t("socials.room_sees_emote", actor=actor, action=args[0])
        )

    registry.register("emote", cmd_emote, aliases=["emote", "em", "pose", "expressar"], domain="socials")

    async def cmd_colon(session: Any, args: list[str]) -> None:
        return await cmd_emote(session, args)

    registry.register(":", cmd_colon, aliases=[":"], domain="socials")

    # Lista de sociais (dinâmico)
    async def cmd_socials_list(session: Any, args: list[str]) -> None:
        """Lista os socials disponíveis (de `socials.toml`)."""
        socials = sorted(_SOCIALS.get("pt", {}).keys())
        if not socials:
            await session.write_line(session.t("socials.none_loaded"))
            return
        await session.write_line(session.t("socials.header", count=len(socials)))
        for i in range(0, len(socials), 5):
            await session.write_line("  " + "  ".join(socials[i:i + 5]))

    registry.register("socials", cmd_socials_list, aliases=["sociais", "emotes", "socials", "lista sociais"], domain="socials")

    # Cada social individual
    for sname in _SOCIALS.get("pt", {}):
        handler = _make_social_handler(sname)
        registry.register(sname, handler, aliases=_social_pt_aliases(sname), domain="socials")

    log.info("socials: %d comando(s) social(is) registrado(s)", len(_SOCIALS.get("pt", {})))

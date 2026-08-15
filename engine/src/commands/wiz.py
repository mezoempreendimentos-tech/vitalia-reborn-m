"""Comandos wiz — OLC + admin. Aguarda motor de Permissões + OLC."""
from __future__ import annotations

from typing import TYPE_CHECKING, Any

from commands._base import stub

if TYPE_CHECKING:
    from yggdrasil.engine_host import EngineHost


# 18.1 Gestão de mundo
_WIZ_MGMT_ALIASES: dict[str, list[str]] = {
    "goto": ["ir para", "goto", "teleportar para", "ir até"],
    "transfer": ["transferir", "transfer", "trans", "puxar jogador"],
    "teleport": ["teleportar", "teleport", "tp"],
    "at": ["em", "at", "executar em"],
    "force": ["forçar", "force", "obrigar"],
    "load": ["carregar", "load", "instanciar"],
    "purge": ["purgar", "purge", "limpar"],
    "peace": ["paz", "peace", "acalmar"],
    "stat": ["estat", "stat", "status imortal"],
    "vstat": ["vstat", "estat por vnum"],
    "vnum": ["vnum", "listar vnums"],
    "links": ["links", "listar exits"],
    "show": ["mostrar", "show", "exibir"],
    "set": ["definir", "set", "editar"],
    "vdelete": ["vdeletar", "vdelete", "deletar vnum"],
    "find": ["buscar", "localizar", "procurar", "find", "search", "locate"],
    "tunnel": ["tunelar", "tunnel", "tun"],
}

_OLC_ALIASES: dict[str, list[str]] = {
    "aedit": ["aedit", "editar social"],
    "cedit": ["cedit", "editar config"],
    "hedit": ["hedit", "editar help"],
    "medit": ["medit", "editar mob"],
    "oedit": ["oedit", "editar objeto"],
    "redit": ["redit", "editar sala"],
    "sedit": ["sedit", "editar loja"],
    "zedit": ["zedit", "editar zona"],
    "qedit": ["qedit", "editar quest"],
    "trigedit": ["trigedit", "editar trigger"],
    "gedit": ["gedit"],
    "spedit": ["spedit", "editar magia"],
    "tedit": ["tedit", "editar texto"],
    "msgedit": ["msgedit", "editar mensagem"],
    "olc": ["olc", "menu olc"],
    "olist": ["olist", "listar objetos"],
    "mlist": ["mlist", "listar mobs"],
    "rlist": ["rlist", "listar salas"],
    "zlist": ["zlist", "listar zonas"],
    "qlist": ["qlist", "listar quests"],
    "slist": ["slist", "listar lojas"],
    "tlist": ["tlist", "listar triggers"],
    "ocopy": ["ocopy", "copiar objeto"],
    "mcopy": ["mcopy", "copiar mob"],
    "rcopy": ["rcopy", "copiar sala"],
    "scopy": ["scopy", "copiar loja"],
    "tcopy": ["tcopy", "copiar trigger"],
    "oset": ["oset", "definir objeto"],
    "zlock": ["zlock", "trancar zona"],
    "zunlock": ["zunlock", "destrancar zona"],
    "zreset": ["zreset", "resetar zona"],
    "zcheck": ["zcheck", "verificar zona"],
    "zpurge": ["zpurge", "purgar zona"],
    "zoneresets": ["zoneresets", "ver resets"],
}

_WIZ_ACTION_ALIASES: dict[str, list[str]] = {
    "echo": ["eco", "echo", "falar em sala"],
    "gecho": ["gecho", "eco global"],
    "send": ["enviar", "send", "mandar msg"],
    "holylight": ["luz santa", "holylight", "luz divina"],
    "invis": ["invisibilidade", "invis", "ficar invisível", "ficar invisivel"],
    "visible": ["visível", "visible", "aparecer"],
    "snoop": ["espionar", "snoop", "escutar sessão"],
    "switch": ["trocar", "switch", "entrar em mob"],
    "dc": ["desconectar", "dc", "disconnect"],
    "wizlock": ["wizlock", "trancar entrada"],
    "wiznet": ["wiznet", "rede imortal"],
    "wizhelp": ["wizhelp", "ajuda imortal"],
    "nohassle": ["nohassle", "sem importunação"],
    "nowiz": ["nowiz", "calar wiznet"],
    "roomflags": ["roomflags", "ver vnums em salas"],
    "buildwalk": ["buildwalk", "criar andando"],
    "dig": ["cavar", "dig", "@dig", "criar exit"],
    "attach": ["anexar", "attach", "atrelar trigger"],
    "detach": ["desanexar", "detach", "soltar trigger"],
    "tstat": ["tstat", "status trigger"],
    "portal": ["portal", "criar portal"],
}

_WIZ_DISC_ALIASES: dict[str, list[str]] = {
    "ban": ["banir", "ban", "bloquear"],
    "unban": ["desbanir", "unban", "liberar"],
    "freeze": ["congelar", "freeze"],
    "thaw": ["descongelar", "thaw"],
    "mute": ["calar", "mute", "silenciar"],
    "notitle": ["sem título", "notitle", "remover título"],
    "pardon": ["perdoar", "pardon"],
    "reroll": ["rerolar", "reroll", "refazer stats"],
    "advance": ["avançar", "advance", "subir nível"],
    "restore": ["restaurar", "restore", "curar"],
    "skillset": ["skillset", "definir skill"],
    "rskill": ["rskill", "remover skill"],
    "rstats": ["rstats", "resetar stats"],
    "gstats": ["gstats", "stats por grupo"],
    "mwishlist": ["mwishlist", "wishlist de mob"],
    "mwant": ["mwant", "mob desejado"],
    "plrload": ["plrload", "carregar player"],
    "plist": ["plist", "listar players"],
    "recent": ["recent", "conexões recentes"],
    "last": ["last", "último login"],
    "users": ["usuários", "usuarios", "users"],
    "checkload": ["checkload", "verificar load"],
    "file": ["file", "mostrar arquivo"],
    "changelog": ["changelog", "log de mudanças"],
    "wizupdate": ["wizupdate", "atualizar wizlist"],
    "copyover": ["copyover", "hot reboot"],
    "reload": ["reload", "recarregar"],
    "shutdown": ["shutdown", "desligar"],
    "uptime": ["uptime", "tempo ligada"],
    "date": ["date", "data"],
    "unaffect": ["unaffect", "remover efeitos"],
}

_WIZ_TICKET_ALIASES: dict[str, list[str]] = {
    "bug": ["bug", "reportar bug"],
    "idea": ["ideia", "idea", "sugestão", "sugestao"],
    "typo": ["typo", "erro de digitação", "erro de digitacao"],
    "imotd": ["imotd", "motd imortal"],
    "handbook": ["handbook", "manual imortal"],
}

_TAG_ALIASES: dict[str, list[str]] = {
    "tag": ["tag", "etiqueta", "marcador", "tags"],
}

_DIAG_ALIASES: dict[str, list[str]] = {
    "tickers": ["tickers", "listar tickers"],
    "tasks": ["tasks", "listar tasks", "tarefas"],
}


def register(registry: Any, host: "EngineHost | None") -> None:
    """Registra todos os comandos de wiz no registry."""
    DOMAIN = "wiz"
    for cmd_name in (
        list(_WIZ_MGMT_ALIASES) + list(_OLC_ALIASES) + list(_WIZ_ACTION_ALIASES)
        + list(_WIZ_DISC_ALIASES) + list(_WIZ_TICKET_ALIASES) + list(_TAG_ALIASES)
        + list(_DIAG_ALIASES)
    ):
        aliases = (
            _WIZ_MGMT_ALIASES.get(cmd_name) or _OLC_ALIASES.get(cmd_name)
            or _WIZ_ACTION_ALIASES.get(cmd_name) or _WIZ_DISC_ALIASES.get(cmd_name)
            or _WIZ_TICKET_ALIASES.get(cmd_name) or _TAG_ALIASES.get(cmd_name)
            or _DIAG_ALIASES.get(cmd_name)
        )
        registry.register(
            cmd_name,
            stub(
                cmd_name, motor="yggdrasil",
                pending_pt=f"O comando '{cmd_name}' é wiz. Aguarda OLC + Permissões.",
                pending_en=f"The '{cmd_name}' command is wiz. Awaits OLC + Permissions.",
            ),
            aliases=aliases,
            domain=DOMAIN,
        )

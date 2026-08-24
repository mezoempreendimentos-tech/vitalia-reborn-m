"""HermesEngine — motor de comunicação nomeado em honra a Hermes, deus grego
mensageiro.

Slice v0.2.0:
    - `say` (room-local): todos os players na mesma sala recebem.
    - `tell` / `reply` (direct): 1-para-1.
    - `gossip` (world): broadcast global pra todos os players online.
    - Mantém `last_tell_to[entity_id]` pra `reply` funcionar.
    - Eventos do bus: escuta `player_message` (canal + payload),
      emite `message_delivered` (target + mensagem formatada) e
      `message_blocked` (target não encontrado, notell, etc).

Slice v0.2.0 2a (2026-08-11):
    - 6 canais adicionais (whisper/shout/holler/grats/gemote/ask)
    - 8 toggles (notell/nogossip/noshout/nograts/noauction/nosummon/away/norepeat)

Slice v0.2.0 2b (2026-08-11):
    - `mail.py` — correio offline com expiração. Persiste em
      `live/hermes/mail/<entity_id>.json` (path-mirrored).
    - API: send_mail, list_mail, read_mail, delete_mail, count_unread.
    - Tick: expira mail velho automaticamente.

Slice v0.2.0 2c (2026-08-11):
    - Sistema de línguas e barreiras de compreensão (PlayerSession.languages).
    - Hermes.garble() e Hermes._deliver_to() aplicam garble per-listener.
    - Comando `language` (list, speak, learn).

Slice v0.2.0 2d (2026-08-11):
    - `messenger.py` — courier NPC (modelo abstrato, v0.2.0).
    - Persiste entregas pendentes em `live/hermes/deliveries.json`.
    - API: schedule, tick (processa due), get_pending.
    - Comando: `mail <user> = <subject> / <body> via courier`.
    - Mail entregue por courier tem flag `via_courier=True`.

Fora do v0.2.0 (planejado pra v0.3+):
    - Courier como entidade NPC real (mob, AI, roubos por bandits).
    - `group` channel (depende de sistema de party — futuro).
    - auction, gsay/gtell, qsay/qecho, pray, page, write, eavesdrop.
"""
from __future__ import annotations

import logging
from datetime import datetime, timezone
from pathlib import Path
from typing import TYPE_CHECKING, Any

from yggdrasil.bus import EventBus
from yggdrasil.tag_store import TagStore

from .channels import Channel, DEFAULT_CHANNELS, ChannelScope
from .mail import Mail, MailStore, make_mail
from .messenger import ArrivedDelivery, Messenger, PendingDelivery
from .sessions import SessionRegistry

if TYPE_CHECKING:
    from session.player import PlayerSession

log = logging.getLogger("yggdrasil.engines.hermes")


# Constantes
MAX_MESSAGE_LEN = 500


class Hermes:
    """Motor de comunicação — say, tell, reply, gossip, whisper, shout, holler, grats, gemote, ask.

    Acesso:
        host.get("hermes")  →  instância
    """

    name = "hermes"

    def __init__(
        self,
        config: dict[str, Any],
        bus: EventBus,
        tag_store: TagStore,
        *,
        session_registry: SessionRegistry | None = None,
        mail_dir: Path | None = None,
        messenger_path: Path | None = None,
    ) -> None:
        self._bus = bus
        self._tag_store = tag_store
        self._sessions: SessionRegistry = session_registry or SessionRegistry()

        self.max_message_len: int = int(config.get("max_message_len", MAX_MESSAGE_LEN))
        self.allow_gossip: bool = bool(config.get("allow_gossip", True))
        self.mail_expiry_days: int = int(config.get("mail_expiry_days", 30))
        self.courier_delivery_ticks: int = int(
            config.get("courier_delivery_ticks", 5)
        )
        # Anti-spam: janela deslizante por (sender, channel)
        self.rate_limit_window_ticks: int = max(
            0, int(config.get("rate_limit_window_ticks", 0))
        )
        self.rate_limit_max_messages: int = max(
            0, int(config.get("rate_limit_max_messages", 0))
        )
        self._rate_history: dict[tuple[str, str], list[int]] = {}
        # Ignore list por entidade
        self._ignore_list: dict[str, set[str]] = {}

        # Canais carregados do config (ou defaults)
        self._channels: dict[str, Channel] = {}
        self._load_channels(config.get("channels", []))

        # Memória do último tell (pra `reply`)
        # entity_id -> entity_id do último remetente que mandou tell
        self._last_tell_to: dict[str, str] = {}

        # Mail store (slice 2b) — lazy load do disco
        # Default dir: <data_root>/../live/hermes/mail/ (espelhamento path-mirrored)
        if mail_dir is None:
            # Tenta achar data_root do config; se não, usa path relativo
            default = Path("live") / "hermes" / "mail"
            mail_dir = default
        self._mail_dir: Path = Path(mail_dir)
        self._mail_store: MailStore = MailStore(mail_dir=self._mail_dir)

        # Messenger (slice 2d) — courier scheduler
        if messenger_path is None:
            messenger_path = Path("live") / "hermes" / "deliveries.json"
        self._messenger: Messenger = Messenger(
            deliveries_path=messenger_path,
            mail_store=self._mail_store,
            session_registry=self._sessions,
            bus=self._bus,
            delivery_ticks=self.courier_delivery_ticks,
        )

        self._listening = False

    def _load_channels(self, raw_channels: list[dict[str, Any]]) -> None:
        """Carrega canais do config. Se vazio, usa DEFAULT_CHANNELS."""
        if not raw_channels:
            for ch in DEFAULT_CHANNELS:
                self._channels[ch.name] = ch
            return
        for raw in raw_channels:
            try:
                ch = Channel.from_dict(raw)
                self._channels[ch.name] = ch
            except KeyError as e:
                log.warning("canal sem campo obrigatório %r — pulando", e)

    # ─────── Lifecycle ───────

    async def on_start(self) -> None:
        self._bus.subscribe("player_message", self._on_player_message)
        self._bus.subscribe("system_zone_broadcast", self._on_system_zone_broadcast)
        self._listening = True
        log.info(
            "Hermes iniciado (canais: %s, max_msg=%d, gossip=%s)",
            sorted(self._channels.keys()),
            self.max_message_len,
            self.allow_gossip,
        )

    async def _on_system_zone_broadcast(self, event: dict[str, Any]) -> None:
        """Entrega anúncios de mundo sem atribuí-los a um personagem."""
        payload = event.get("payload", {})
        if not isinstance(payload, dict):
            return
        zone = str(payload.get("zone", ""))
        text = str(payload.get("text", "")).strip()
        if not zone or not text:
            return
        for session in self._sessions.in_zone(zone):
            if session.alive:
                await session.write_line(f"[MUNDO] {text}")

    async def on_stop(self) -> None:
        log.info("Hermes parando")
        self._listening = False

    async def on_tick(self, tick_number: int) -> None:
        """A cada tick: processa entregas do courier + limpa mail expirado.

        - Sempre: chama `messenger.tick()` pra processar entregas due.
          Notifica recipient (se online) e sender (se online) de cada
          entrega chegada. Emite `courier_arrived` no bus.
        - A cada 100 ticks: limpa mail expirado do MailStore.
        """
        # 1. Processa entregas do courier
        arrived = self._messenger.tick(tick_number)
        for ad in arrived:
            await self._on_courier_arrived(ad, tick_number)

        # 2. Limpa mail expirado (a cada 100 ticks = ~5 min de jogo)
        if tick_number % 100 == 0:
            removed = self._mail_store.tick_expiration()
            if removed:
                log.info("Hermes tick=%d: removed %d expired mail", tick_number, removed)

    async def on_event(self, event: dict) -> None:
        # Já roteado via on_start(). No-op.
        pass

    async def _on_player_message(self, event: dict) -> None:
        """Handler do evento `player_message` do bus.

        Payload: {
            "channel": "say" | "tell" | "gossip" | ...,
            "sender": entity_id,
            "sender_name": str (display name),
            "text": str,
            "target_name": str (opcional, só pra tell/reply),
        }
        """
        payload = event.get("payload", {})
        channel = payload.get("channel", "")
        sender_id = payload.get("sender", "")
        sender_name = payload.get("sender_name", "?")
        text = payload.get("text", "")
        target_name = payload.get("target_name", "")

        if not sender_id or not text:
            log.warning("player_message incompleto: %r", event)
            return

        sender = self._sessions.get(sender_id)
        if sender is None:
            log.warning("player_message de sessão não registrada: %s", sender_id)
            return

        # Anti-spam: rate limit por (sender, channel) com janela deslizante
        tick = int(event.get("tick", 0))
        allowed, reason = self._rate_limit_check(sender_id, channel, tick)
        if not allowed:
            await sender.write_line(sender.t("comms.rate_limited", channel=channel))
            await self._emit_blocked(event, sender_id, channel, reason)
            log.info("hermes: %s rate-limited em %s (tick=%d)", sender_id, channel, tick)
            return

        # Trunca mensagem
        text = text[: self.max_message_len]

        if channel == "say":
            await self._route_say(sender, sender_name, text, event)
        elif channel == "tell":
            await self._route_tell(sender, sender_name, target_name, text, event)
        elif channel == "reply":
            await self._route_reply(sender, sender_name, text, event)
        elif channel == "gossip":
            await self._route_gossip(sender, sender_name, text, event)
        elif channel == "whisper":
            await self._route_whisper(sender, sender_name, target_name, text, event)
        elif channel == "shout":
            await self._route_shout(sender, sender_name, text, event)
        elif channel == "holler":
            await self._route_holler(sender, sender_name, text, event)
        elif channel == "grats":
            await self._route_grats(sender, sender_name, text, event)
        elif channel == "gemote":
            await self._route_gemote(sender, sender_name, text, event)
        elif channel == "ask":
            await self._route_ask(sender, sender_name, text, event)
        else:
            log.warning("canal desconhecido no player_message: %r", channel)
            await sender.write_line(
                sender.t("comms.unknown_channel", channel=channel)
            )

    # ─────── Roteamento por canal ───────

    async def _route_say(
        self, sender: PlayerSession, sender_name: str, text: str, event: dict
    ) -> None:
        """say — broadcast pra todos na mesma sala do sender.

        Sender recebe 'Você disse: {text}' (auto-echo), outros recebem
        '{name} diz: {text}'. Toggle `norepeat` suprime o auto-echo.
        """
        room = sender.current_room
        listeners = self._sessions.in_room(room)
        sender_no_repeat = self._has_toggle(sender, "norepeat")
        for s in listeners:
            if sender_no_repeat and s is sender:
                continue
            if s is sender:
                # Auto-echo: 2a pessoa (você disse)
                formatted_self = sender.t("comms.say_self", text=text)
                await self._deliver_to(s, formatted_self, sender)
            else:
                # 3a pessoa: "{name} diz"
                formatted_other = sender.t(
                    "comms.say_other", name=sender_name, text=text
                )
                await self._deliver_to(s, formatted_other, sender)
        log.debug(
            "say: %s em %s (%d ouvintes)", sender.entity_id, room, len(listeners)
        )

    async def _route_tell(
        self,
        sender: PlayerSession,
        sender_name: str,
        target_name: str,
        text: str,
        event: dict,
    ) -> None:
        """tell — mensagem 1-para-1. target_name é display name (PT/EN)."""
        if not target_name:
            await sender.write_line(sender.t("comms.no_target"))
            return
        target = self._find_session_by_name(target_name)
        if target is None:
            await sender.write_line(sender.t("comms.no_such_player", name=target_name))
            await self._emit_blocked(event, sender.entity_id, "tell", "no_such_player", target_name=target_name)
            return
        if target is sender:
            await sender.write_line(sender.t("comms.tell_self"))
            return
        if self._has_toggle(target, "notell"):
            await sender.write_line(sender.t("comms.target_notell", name=self._display_name(target)))
            await self._emit_blocked(event, sender.entity_id, "tell", "notell", target_name=target_name)
            return
        # Entrega
        target_msg = f"{sender_name} diz (tell): {text}"
        sender_msg = f"Você diz pra {target_name}: {text}"
        await target.write_line(target_msg)
        await sender.write_line(sender_msg)
        # Memória de reply
        self._last_tell_to[target.entity_id] = sender.entity_id
        log.debug("tell: %s → %s", sender.entity_id, target.entity_id)

    async def _route_reply(
        self, sender: PlayerSession, sender_name: str, text: str, event: dict
    ) -> None:
        """reply — manda tell de volta pro último player que mandou tell."""
        last_sender_id = self._last_tell_to.get(sender.entity_id)
        if last_sender_id is None:
            await sender.write_line(sender.t("comms.no_reply_target"))
            return
        last = self._sessions.get(last_sender_id)
        if last is None:
            await sender.write_line(sender.t("comms.no_reply_target"))
            return
        last_name = self._display_name(last)
        # Reusa o roteamento de tell
        await self._route_tell(sender, sender_name, last_name, text, event)
        # Memória inversa também
        self._last_tell_to[last.entity_id] = sender.entity_id

    async def _route_gossip(
        self, sender: PlayerSession, sender_name: str, text: str, event: dict
    ) -> None:
        """gossip — broadcast pra todos os players online (excluindo o sender)."""
        if not self.allow_gossip:
            await sender.write_line(sender.t("comms.gossip_disabled"))
            return
        formatted = f"[gossip] {sender_name}: {text}"
        delivered = 0
        for s in self._sessions.all():
            if s is sender or not s.alive:
                continue
            if self._has_toggle(s, "nogossip"):
                continue
            await self._deliver_to(s, formatted, sender)
            delivered += 1
        # Sender também vê a confirmação
        await self._deliver_to(sender, formatted, sender)
        log.debug("gossip: %s → %d ouvintes", sender.entity_id, delivered)

    async def _route_whisper(
        self,
        sender: PlayerSession,
        sender_name: str,
        target_name: str,
        text: str,
        event: dict,
    ) -> None:
        """whisper — fala baixo pra um alvo na mesma sala."""
        if not target_name:
            await sender.write_line(sender.t("comms.whisper_usage"))
            return
        target = self._find_session_by_name(target_name)
        if target is None:
            await sender.write_line(sender.t("comms.no_such_player", name=target_name))
            return
        if target is sender:
            await sender.write_line(sender.t("comms.tell_self"))
            return
        if target.current_room != sender.current_room:
            await sender.write_line(sender.t("comms.not_in_room", name=target_name))
            return
        # Entrega (whisper é discreto — só o alvo vê)
        target_msg = f"{sender_name} sussurra: {text}"
        sender_msg = f"Você sussurra pra {target_name}: {text}"
        await target.write_line(target_msg)
        await sender.write_line(sender_msg)
        log.debug("whisper: %s → %s (room=%s)", sender.entity_id, target.entity_id, target.current_room)

    async def _route_shout(
        self, sender: PlayerSession, sender_name: str, text: str, event: dict
    ) -> None:
        """shout — broadcast pra todos na mesma ZONA do sender (prefixo do R)."""
        room = sender.current_room
        # Extrai o prefixo da zona (R + 8 dígitos = RXXXXXXXX, primeiros 9 chars)
        zone_prefix = room[:9] if len(room) >= 9 else room
        listeners = [
            s for s in self._sessions.in_zone(zone_prefix)
            if s is not sender and s.alive
            and not self._has_toggle(s, "noshout")
        ]
        formatted = f"{sender_name} grita: {text}"
        for s in listeners:
            await self._deliver_to(s, formatted, sender)
        # Sender também vê (com echo)
        await self._deliver_to(sender, formatted, sender)
        log.debug("shout: %s em %s (%d ouvintes)", sender.entity_id, zone_prefix, len(listeners))

    async def _route_holler(
        self, sender: PlayerSession, sender_name: str, text: str, event: dict
    ) -> None:
        """holler — broadcast global (todos online, similar a shout sem zona)."""
        listeners = [
            s for s in self._sessions.all()
            if s is not sender and s.alive
            and not self._has_toggle(s, "noshout")
        ]
        formatted = f"{sender_name} BERRA: {text}"
        for s in listeners:
            await self._deliver_to(s, formatted, sender)
        await self._deliver_to(sender, formatted, sender)
        log.debug("holler: %s → %d ouvintes", sender.entity_id, len(listeners))

    async def _route_grats(
        self, sender: PlayerSession, sender_name: str, text: str, event: dict
    ) -> None:
        """grats — broadcast global (parabéns, similar a gossip)."""
        listeners = [
            s for s in self._sessions.all()
            if s is not sender and s.alive
            and not self._has_toggle(s, "nograts")
        ]
        formatted = f"[grats] {sender_name}: {text}"
        for s in listeners:
            await self._deliver_to(s, formatted, sender)
        await self._deliver_to(sender, formatted, sender)
        log.debug("grats: %s → %d ouvintes", sender.entity_id, len(listeners))

    async def _route_gemote(
        self, sender: PlayerSession, sender_name: str, text: str, event: dict
    ) -> None:
        """gemote — emote global (sem toggle bloqueador por enquanto)."""
        listeners = [s for s in self._sessions.all() if s is not sender and s.alive]
        formatted = f"[gemote] {sender_name} {text}"
        for s in listeners:
            await self._deliver_to(s, formatted, sender)
        await self._deliver_to(sender, formatted, sender)
        log.debug("gemote: %s → %d ouvintes", sender.entity_id, len(listeners))

    async def _route_ask(
        self, sender: PlayerSession, sender_name: str, text: str, event: dict
    ) -> None:
        """ask — broadcast na mesma sala com prefixo de pergunta."""
        room = sender.current_room
        listeners = self._sessions.in_room(room)
        formatted = f"{sender_name} pergunta: {text}"
        sender_no_repeat = self._has_toggle(sender, "norepeat")
        for s in listeners:
            if sender_no_repeat and s is sender:
                continue
            await self._deliver_to(s, formatted, sender)
        log.debug("ask: %s em %s (%d ouvintes)", sender.entity_id, room, len(listeners))

    # ─────── Helpers ───────

    # Rate limiting: janela deslizante por (sender, channel). Cada entrada
    # guarda os ticks em que mensagens foram enviadas; ao receber novo tick,
    # removemos os que caíram fora da janela e bloqueamos se a contagem
    # ultrapassar o limite. A escolha de janela deslizante (em vez de
    # buckets fixos) preserva a suavidade do "anti-spam" sem permitir
    # rajadas concentradas.
    def _rate_limit_check(
        self, sender_id: str, channel: str, tick: int
    ) -> tuple[bool, str]:
        window = max(0, int(self.rate_limit_window_ticks))
        max_msgs = max(0, int(self.rate_limit_max_messages))
        if window <= 0 or max_msgs <= 0:
            return True, "ok"
        key = (str(sender_id), str(channel))
        history = self._rate_history.setdefault(key, [])
        # Descarta entradas fora da janela
        cutoff = tick - window
        self._rate_history[key] = [t for t in history if t >= cutoff]
        if len(self._rate_history[key]) >= max_msgs:
            return False, "rate_limited"
        self._rate_history[key].append(tick)
        return True, "ok"

    def add_ignore(self, entity_id: str, other_id: str) -> None:
        """Adiciona ``other_id`` à lista de ignorados de ``entity_id``."""
        bucket = self._ignore_list.setdefault(str(entity_id), set())
        bucket.add(str(other_id))

    def remove_ignore(self, entity_id: str, other_id: str) -> None:
        bucket = self._ignore_list.get(str(entity_id))
        if bucket is not None:
            bucket.discard(str(other_id))

    def is_ignored(self, entity_id: str, other_id: str) -> bool:
        bucket = self._ignore_list.get(str(entity_id))
        if not bucket:
            return False
        return str(other_id) in bucket

    def list_ignored(self, entity_id: str) -> list[str]:
        return sorted(self._ignore_list.get(str(entity_id), set()))

    @staticmethod
    def garble(text: str, comprehension: int) -> str:
        """Garble um texto baseado no nível de compreensão do listener (0-100).

        100% → texto original.
        50%  → primeira metade + "..." (cortado).
        25%  → primeira palavra + "???".
        0%   → só "???" (não compreende nada).

        Implementação simples — sem tradução real (slice 2c). Quando vier
        tradução (slice 2c+ ou futuro), garble vira placeholder.
        """
        if comprehension >= 100 or not text:
            return text
        if comprehension <= 0:
            return "???"
        if comprehension < 25:
            # primeira palavra só
            first_word = text.split(maxsplit=1)[0] if text else ""
            return f"{first_word} ???"
        if comprehension < 50:
            words = text.split()
            keep = max(1, len(words) // 2)
            return " ".join(words[:keep]) + " ..."
        # 50-99% → trunca no meio
        cut = int(len(text) * comprehension / 100)
        return text[:cut] + "..."

    async def _deliver_to(
        self,
        listener: PlayerSession,
        formatted_text: str,
        sender: PlayerSession,
    ) -> None:
        """Entrega uma mensagem formatada ao listener, aplicando garble por lang.

        Se o listener fala a língua do sender, recebe o texto limpo.
        Caso contrário, recebe versão garbled baseada no nível de compreensão
        (Hermes slice 2c). Sender é excluído (echo só com no_repeat off).
        """
        sender_lang = getattr(sender, "lang", "en")
        languages = getattr(listener, "languages", None) or {sender_lang: 100}
        comprehension = languages.get(sender_lang, 0)
        if comprehension >= 100:
            await listener.write_line(formatted_text)
        else:
            # Garble: substitui o TEXT apenas, mantém o prefix (sender_name)
            # Ex: "alice diz: oi galera" → "alice diz: oi ..." (se comp 60%)
            prefix_end = formatted_text.find(": ")
            if prefix_end == -1:
                # sem prefix, garble tudo
                await listener.write_line(self.garble(formatted_text, comprehension))
            else:
                prefix = formatted_text[:prefix_end + 2]
                body = formatted_text[prefix_end + 2:]
                garbled_body = self.garble(body, comprehension)
                await listener.write_line(prefix + garbled_body)

    def _has_toggle(self, session: PlayerSession, toggle_name: str) -> bool:
        """True se a sessão tem o toggle ativo (bloqueia mensagens)."""
        toggles = getattr(session, "toggles", None) or {}
        return bool(toggles.get(toggle_name, False))

    async def _emit_blocked(
        self,
        event: dict,
        target_id: str,
        channel: str,
        reason: str,
        target_name: str = "",
    ) -> None:
        """Emite um evento `message_blocked` no bus (auditoria/UI)."""
        await self._bus.emit({
            "type": "message_blocked",
            "source": self.name,
            "target": target_id,
            "tick": event.get("tick", 0),
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "priority": "normal",
            "payload": {
                "channel": channel,
                "reason": reason,
                "target_name": target_name,
            },
        })

    def _find_session_by_name(self, name: str) -> PlayerSession | None:
        """Acha uma sessão pelo display name (case-insensitive, partial match)."""
        name_lc = name.lower()
        for s in self._sessions.all():
            dname = self._display_name(s)
            if dname.lower() == name_lc or name_lc in dname.lower():
                return s
        return None

    def _display_name(self, session: PlayerSession) -> str:
        """Extrai o display name do session (pega do lang do player)."""
        # Heurística simples: o display name é o peer ou um atributo name
        # O PlayerSession não tem `name` ainda; usamos peer como fallback.
        # (futuro: integrar com sistema de character/name)
        return getattr(session, "name", None) or getattr(session, "peer", "?")

    def register_session(self, entity_id: str, session: PlayerSession) -> None:
        """API pública — registra uma sessão (chamado pelo Yggdrasil server)."""
        self._sessions.register(entity_id, session)

    def unregister_session(self, entity_id: str) -> None:
        """API pública — desregistra sessão (chamado pelo Yggdrasil server)."""
        self._sessions.unregister(entity_id)
        # Limpa last_tell_to dessa sessão
        self._last_tell_to.pop(entity_id, None)
        # Flush mailbox do recipient (não perdemos nada)
        self._mail_store.flush()
        # Flush pending deliveries (se há em trânsito, persistir)
        self._messenger.flush()

    # ─────── Mail (slice 2b) ───────

    def send_mail(
        self,
        sender_id: str,
        sender_name: str,
        recipient_id: str,
        subject: str,
        body: str,
    ) -> dict[str, Any]:
        """Envia uma mensagem de correio offline.

        Retorna `{"ok": bool, "reason"?: str, "mail_id"?: str}`.
        Reasons: "no_recipient" (recipient_id vazio), "empty_subject",
        "empty_body", "self_mail" (não pode mandar pra si mesmo).
        """
        if not recipient_id:
            return {"ok": False, "reason": "no_recipient"}
        if recipient_id == sender_id:
            return {"ok": False, "reason": "self_mail"}
        subject = (subject or "").strip()
        body = (body or "").strip()
        if not subject:
            return {"ok": False, "reason": "empty_subject"}
        if not body:
            return {"ok": False, "reason": "empty_body"}
        mail = make_mail(
            sender_id=sender_id,
            sender_name=sender_name,
            recipient_id=recipient_id,
            subject=subject,
            body=body,
            expiry_days=self.mail_expiry_days,
        )
        self._mail_store.add_mail(mail)
        self._mail_store.flush()
        log.info("mail: %s → %s (id=%s)", sender_id, recipient_id, mail.id)
        return {"ok": True, "mail_id": mail.id}

    def list_mail(self, recipient_id: str) -> list[Mail]:
        """Retorna a inbox do recipient (Mail objects)."""
        return self._mail_store.list_mail(recipient_id)

    def read_mail(self, recipient_id: str, mail_id: str) -> dict[str, Any]:
        """Lê um mail específico (marca como lido).

        Retorna `{"ok": bool, "reason"?: str, "mail"?: Mail}`.
        Detecta tentativas cross-inbox (recipient tentando ler mail de outro).
        """
        # Primeiro: procura na inbox do recipient (caminho normal)
        mail = self._mail_store.get_mail(recipient_id, mail_id)
        if mail is not None:
            self._mail_store.mark_read(recipient_id, mail_id)
            self._mail_store.flush()
            return {"ok": True, "mail": mail}
        # Se não achou: pode ser mail existe mas é de outro (cross-inbox tentativa)
        # Faz lookup em todas as inboxes carregadas no cache
        for rid, mails in self._mail_store._cache.items():
            for m in mails:
                if m.id == mail_id:
                    if m.recipient != recipient_id:
                        return {"ok": False, "reason": "not_your_mail"}
                    return {"ok": False, "reason": "no_such_mail"}  # inbox não carregada
        return {"ok": False, "reason": "no_such_mail"}

    def delete_mail(self, recipient_id: str, mail_id: str) -> bool:
        """Remove um mail do inbox. Retorna True se removeu."""
        result = self._mail_store.delete_mail(recipient_id, mail_id)
        if result:
            self._mail_store.flush()
        return result

    def count_unread_mail(self, recipient_id: str) -> int:
        """Quantas mail não-lidas (não expiradas) o recipient tem."""
        return self._mail_store.count_unread(recipient_id)

    def notify_pending_mail(self, recipient_id: str) -> int:
        """Retorna o número de mail não-lidas (chamado no login pra notificar)."""
        return self._mail_store.count_unread(recipient_id)

    @property
    def mail_store(self) -> MailStore:
        return self._mail_store

    # ─────── Messenger (slice 2d) ───────

    def send_mail_via_courier(
        self,
        sender_id: str,
        sender_name: str,
        recipient_id: str,
        subject: str,
        body: str,
        current_tick: int,
    ) -> dict[str, Any]:
        """Agenda uma entrega via courier NPC.

        Retorna:
            {ok: True, delivery_id, arrival_tick, mail_id} em sucesso
            {ok: False, reason} em falha

        Reasons: no_recipient, self_mail, empty_subject, empty_body.

        Diferente de `send_mail` (que escreve na inbox imediatamente),
        esta versão agenda a entrega. Quando o courier chegar, o mail
        aparece na inbox com `via_courier=True`.
        """
        return self._messenger.schedule(
            sender_id=sender_id,
            sender_name=sender_name,
            recipient_id=recipient_id,
            subject=subject,
            body=body,
            current_tick=current_tick,
        )

    def get_pending_deliveries(
        self, entity_id: str | None = None
    ) -> list[PendingDelivery]:
        """Lista entregas pendentes.

        Args:
            entity_id: se fornecido, filtra por sender ou recipient.
        """
        return self._messenger.get_pending(entity_id)

    def count_pending_deliveries(self) -> int:
        """Quantas entregas estão em trânsito no courier."""
        return self._messenger.count_pending()

    @property
    def messenger(self) -> Messenger:
        return self._messenger

    async def _on_courier_arrived(
        self, ad: ArrivedDelivery, tick_number: int
    ) -> None:
        """Notifica recipient (e sender) sobre chegada do courier.

        Chamado por `on_tick` quando o Messenger processa uma entrega.
        - Emite `courier_arrived` no bus (auditoria/UI).
        - Se recipient está online: write_line com i18n.
        - Se sender está online: write_line confirmando entrega.
        - Offline: mail já tá na inbox, login notifica normalmente.
        """
        pd = ad.delivery
        # Emite evento no bus
        await self._bus.emit({
            "type": "courier_arrived",
            "source": self.name,
            "target": pd.recipient,
            "tick": tick_number,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "priority": "normal",
            "payload": {
                "delivery_id": pd.id,
                "mail_id": ad.mail_id,
                "sender": pd.sender,
                "sender_name": pd.sender_name,
                "recipient": pd.recipient,
                "subject": pd.subject,
            },
        })

        # Notifica recipient (se online)
        recipient_session = self._sessions.get(pd.recipient)
        if recipient_session is not None:
            try:
                await recipient_session.write_line(
                    recipient_session.t(
                        "messenger.arrived_recipient",
                        name=pd.sender_name,
                        subject=pd.subject,
                    )
                )
            except Exception as e:
                log.debug("courier: failed to notify recipient %s: %s",
                          pd.recipient, e)

        # Notifica sender (se online) — opcional, mas dá feedback
        sender_session = self._sessions.get(pd.sender)
        if sender_session is not None and sender_session is not recipient_session:
            try:
                await sender_session.write_line(
                    sender_session.t(
                        "messenger.arrived_sender",
                        name=self._display_name(recipient_session) if recipient_session else "?",
                    )
                )
            except Exception as e:
                log.debug("courier: failed to notify sender %s: %s",
                          pd.sender, e)

    # ─────── API pra testes ───────

    @property
    def session_registry(self) -> SessionRegistry:
        return self._sessions

    @property
    def channels(self) -> dict[str, Channel]:
        return dict(self._channels)

    def get_last_tell_from(self, recipient_id: str) -> str | None:
        """Quem mandou o último tell pra esse recipient (pra debug)."""
        return self._last_tell_to.get(recipient_id)

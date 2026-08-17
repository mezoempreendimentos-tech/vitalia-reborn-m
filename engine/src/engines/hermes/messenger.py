"""Messenger — correio via courier NPC (slice 2d).

Modelo abstrato (v0.2.0): o courier NÃO é uma entidade NPC real. É um
state machine em memória + disco que agenda entregas e as processa a
cada tick. Quando due, deposita o mail na inbox do recipient (com
`via_courier=True`) e emite o evento `courier_arrived` no bus.

Para v0.3+, o courier pode virar um mob real com movimento próprio,
AI, e periculosidade (roubo por bandits em zonas selvagens). Por
enquanto, é só um timer persistido.

Persistência: `live/hermes/deliveries.json` (atômico, single-file).
"""
from __future__ import annotations

import json
import logging
import os
import time
import uuid
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from .mail import MailStore
    from .sessions import SessionRegistry
    from yggdrasil.bus import EventBus

log = logging.getLogger("yggdrasil.engines.hermes.messenger")


# Constantes
MESSENGER_DEFAULT_DELIVERY_TICKS = 5  # ~15 sec a 3s/tick — ajustável em config
MESSENGER_FILE = "deliveries.json"


@dataclass
class PendingDelivery:
    """Uma entrega agendada em trânsito.

    Atributos:
        id: ID único da entrega (D<ts>_<rand>)
        sender: entity_id do remetente
        sender_name: display name do remetente (snapshot no momento do envio)
        recipient: entity_id do destinatário
        subject: assunto do mail
        body: corpo do mail
        scheduled_at: ISO 8601 timestamp do agendamento
        scheduled_at_tick: tick do servidor quando foi agendado
        arrival_tick: tick do servidor quando o courier chega
        mail_id: ID do Mail criado (set quando entregue)
    """
    id: str
    sender: str
    sender_name: str
    recipient: str
    subject: str
    body: str
    scheduled_at: str
    scheduled_at_tick: int
    arrival_tick: int
    mail_id: str | None = None

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "PendingDelivery":
        return cls(
            id=d["id"],
            sender=d["sender"],
            sender_name=d.get("sender_name", "?"),
            recipient=d["recipient"],
            subject=d.get("subject", ""),
            body=d.get("body", ""),
            scheduled_at=d.get("scheduled_at", ""),
            scheduled_at_tick=int(d.get("scheduled_at_tick", 0)),
            arrival_tick=int(d.get("arrival_tick", 0)),
            mail_id=d.get("mail_id"),
        )

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class ArrivedDelivery:
    """Uma entrega que chegou (retornada por `tick()`).

    Inclui o `mail_id` final (link para o Mail criado no MailStore).
    """
    delivery: PendingDelivery
    mail_id: str
    arrived_at_tick: int


@dataclass
class Messenger:
    """Courier scheduler — gerencia entregas em trânsito.

    API:
        schedule(sender_id, sender_name, recipient_id, subject, body, current_tick)
            → {ok, reason?, delivery_id?, arrival_tick?}
        tick(current_tick) → list[ArrivedDelivery]
        flush() → None
        get_pending(entity_id?) → list[PendingDelivery]

    Reasons de falha: no_recipient, self_mail, empty_subject, empty_body.
    """
    deliveries_path: Path
    mail_store: Any  # MailStore (evita import circular)
    session_registry: Any  # SessionRegistry
    bus: Any  # EventBus
    delivery_ticks: int = MESSENGER_DEFAULT_DELIVERY_TICKS
    _pending: dict[str, PendingDelivery] = field(default_factory=dict)
    _dirty: bool = False

    def __post_init__(self) -> None:
        self.deliveries_path = Path(self.deliveries_path)
        self.deliveries_path.parent.mkdir(parents=True, exist_ok=True)
        self.delivery_ticks = max(1, int(self.delivery_ticks))
        self._load()

    def _load(self) -> None:
        """Carrega entregas pendentes do disco."""
        if not self.deliveries_path.exists():
            return
        try:
            data = json.loads(
                self.deliveries_path.read_text(encoding="utf-8")
            )
            for d in data.get("pending", []):
                pd = PendingDelivery.from_dict(d)
                # Só carrega entregas que ainda não foram entregues
                if pd.mail_id is None:
                    self._pending[pd.id] = pd
            log.info(
                "messenger: loaded %d pending deliveries de %s",
                len(self._pending), self.deliveries_path,
            )
        except (OSError, json.JSONDecodeError, KeyError) as e:
            log.warning("messenger: falha ao carregar %s: %s", self.deliveries_path, e)

    def _save(self) -> None:
        """Persiste entregas pendentes no disco (atomic write)."""
        data = {"pending": [pd.to_dict() for pd in self._pending.values()]}
        tmp = self.deliveries_path.with_suffix(
            self.deliveries_path.suffix + ".tmp"
        )
        try:
            tmp.write_text(
                json.dumps(data, ensure_ascii=False, indent=2),
                encoding="utf-8",
            )
            os.replace(tmp, self.deliveries_path)
        except OSError as e:
            log.error("messenger: falha ao salvar %s: %s", self.deliveries_path, e)
            if tmp.exists():
                try:
                    tmp.unlink()
                except OSError:
                    pass
        self._dirty = False

    def schedule(
        self,
        sender_id: str,
        sender_name: str,
        recipient_id: str,
        subject: str,
        body: str,
        current_tick: int,
    ) -> dict[str, Any]:
        """Agenda uma entrega via courier.

        Retorna:
            {ok: True, delivery_id, arrival_tick} em sucesso
            {ok: False, reason} em falha (no_recipient, self_mail,
                                       empty_subject, empty_body)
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

        now = datetime.now(timezone.utc)
        delivery_id = f"D{int(time.time())}_{uuid.uuid4().hex[:6]}"
        pd = PendingDelivery(
            id=delivery_id,
            sender=sender_id,
            sender_name=sender_name,
            recipient=recipient_id,
            subject=subject,
            body=body,
            scheduled_at=now.replace(microsecond=0).isoformat(),
            scheduled_at_tick=current_tick,
            arrival_tick=current_tick + self.delivery_ticks,
        )
        self._pending[delivery_id] = pd
        self._dirty = True
        log.info(
            "messenger: %s agendou entrega p/ %s (chega em tick %d, id=%s)",
            sender_id, recipient_id, pd.arrival_tick, delivery_id,
        )
        return {
            "ok": True,
            "delivery_id": delivery_id,
            "arrival_tick": pd.arrival_tick,
        }

    def tick(self, current_tick: int) -> list[ArrivedDelivery]:
        """Processa entregas devidas no tick atual.

        Para cada entrega due:
        1. Cria um Mail com `via_courier=True`
        2. Adiciona à inbox do recipient via MailStore
        3. Remove da lista de pendentes
        4. Retorna a ArrivedDelivery pro caller (Hermes) notificar

        Salva pendentes e flusha MailStore se houve mudança.
        """
        arrived: list[ArrivedDelivery] = []
        # Coleta IDs due (não modifica o dict durante iteração)
        due_ids = [
            did for did, pd in self._pending.items()
            if pd.arrival_tick <= current_tick and pd.mail_id is None
        ]
        for did in due_ids:
            pd = self._pending.pop(did)
            # Import local pra evitar circular
            from .mail import make_mail
            mail = make_mail(
                sender_id=pd.sender,
                sender_name=pd.sender_name,
                recipient_id=pd.recipient,
                subject=pd.subject,
                body=pd.body,
                via_courier=True,
            )
            self.mail_store.add_mail(mail)
            arrived.append(ArrivedDelivery(
                delivery=pd,
                mail_id=mail.id,
                arrived_at_tick=current_tick,
            ))
            log.info(
                "messenger: courier chegou (%s -> %s, mail_id=%s)",
                pd.sender, pd.recipient, mail.id,
            )
        if arrived or self._dirty:
            self._save()
            self.mail_store.flush()
        return arrived

    def flush(self) -> None:
        """Salva pendentes dirty e flusha MailStore."""
        if self._dirty:
            self._save()
        # MailStore flush é responsabilidade do caller (Hermes) — não fazemos aqui
        # pra evitar flush duplo

    def get_pending(
        self, entity_id: str | None = None
    ) -> list[PendingDelivery]:
        """Lista entregas pendentes.

        Args:
            entity_id: se fornecido, filtra por sender ou recipient.
        """
        if entity_id is None:
            return list(self._pending.values())
        return [
            pd for pd in self._pending.values()
            if pd.sender == entity_id or pd.recipient == entity_id
        ]

    def count_pending(self) -> int:
        """Quantas entregas estão em trânsito."""
        return len(self._pending)

"""Mail — correio offline do Hermes.

Slice 2b. Persiste no disco em `live/hermes/mail/<recipient_id>.json`
(espelhamento path-mirrored de data/, conforme planejado v0.2).

Modelo:
- 1 arquivo JSON por recipient (entity_id do player).
- Cada arquivo tem `owner` e `mail: list[Mail]`.
- MailStore gerencia o cache in-memory (lazy load + write-on-mutation).

API do Hermes (alta):
    send_mail(sender_id, sender_name, recipient_id, subject, body)
    list_mail(recipient_id) → list[Mail]
    read_mail(recipient_id, mail_id) → Mail | None
    delete_mail(recipient_id, mail_id) → bool
    notify_pending_mail(recipient_id) → int  (chamado no login)

Persistência (executado pelo Hermes on_tick):
    tick_expiration() — remove mail expirado, salva files dirty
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
from typing import Any

log = logging.getLogger("yggdrasil.engines.hermes.mail")


# Constantes
MAIL_EXPIRY_DAYS = 30   # mail expira após N dias
MAIL_MAX_PER_RECIPIENT = 100  # limite por inbox (FIFO eviction)
MAIL_MAX_SUBJECT_LEN = 100
MAIL_MAX_BODY_LEN = 2000


@dataclass
class Mail:
    """Uma mensagem de correio offline."""
    id: str
    sender: str           # entity_id
    sender_name: str
    recipient: str        # entity_id
    subject: str
    body: str
    sent_at: str          # ISO 8601
    read_at: str | None = None
    expires_at: str | None = None
    via_courier: bool = False  # True se entregue por courier NPC (slice 2d)

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "Mail":
        return cls(
            id=d["id"],
            sender=d["sender"],
            sender_name=d.get("sender_name", "?"),
            recipient=d["recipient"],
            subject=d.get("subject", ""),
            body=d.get("body", ""),
            sent_at=d.get("sent_at", ""),
            read_at=d.get("read_at"),
            expires_at=d.get("expires_at"),
            via_courier=bool(d.get("via_courier", False)),
        )

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    def is_read(self) -> bool:
        return self.read_at is not None


@dataclass
class MailStore:
    """Store per-recipient — lazy load do disco + cache in-memory.

    Cada recipient tem 1 arquivo JSON: `<mail_dir>/<entity_id>.json`.
    Estrutura:
        {
            "owner": "P010101010001",
            "mail": [<Mail>, <Mail>, ...]
        }
    """
    mail_dir: Path
    _cache: dict[str, list[Mail]] = field(default_factory=dict)
    _dirty: set[str] = field(default_factory=set)

    def __post_init__(self) -> None:
        self.mail_dir.mkdir(parents=True, exist_ok=True)

    def _file_for(self, recipient_id: str) -> Path:
        return self.mail_dir / f"{recipient_id}.json"

    def _load(self, recipient_id: str) -> list[Mail]:
        """Carrega inbox do recipient (lazy, cache)."""
        if recipient_id in self._cache:
            return self._cache[recipient_id]
        path = self._file_for(recipient_id)
        mails: list[Mail] = []
        if path.exists():
            try:
                data = json.loads(path.read_text(encoding="utf-8"))
                mails = [Mail.from_dict(m) for m in data.get("mail", [])]
            except (OSError, json.JSONDecodeError, KeyError) as e:
                log.warning("falha ao ler %s: %s — recriando", path, e)
                mails = []
        self._cache[recipient_id] = mails
        return mails

    def _save(self, recipient_id: str) -> None:
        """Persiste inbox do recipient no disco (atomic write)."""
        path = self._file_for(recipient_id)
        mails = self._cache.get(recipient_id, [])
        data = {
            "owner": recipient_id,
            "mail": [m.to_dict() for m in mails],
        }
        tmp = path.with_suffix(path.suffix + ".tmp")
        try:
            tmp.write_text(
                json.dumps(data, ensure_ascii=False, indent=2),
                encoding="utf-8",
            )
            os.replace(tmp, path)
        except OSError as e:
            log.error("falha ao salvar %s: %s", path, e)
            if tmp.exists():
                tmp.unlink()
        self._dirty.discard(recipient_id)

    def list_mail(self, recipient_id: str) -> list[Mail]:
        """Retorna a inbox do recipient (lazy load)."""
        return self._load(recipient_id)

    def add_mail(self, mail: Mail) -> None:
        """Adiciona mail na inbox do recipient. Aplica cap FIFO se exceder."""
        mails = self._load(mail.recipient)
        mails.append(mail)
        # Cap FIFO
        if len(mails) > MAIL_MAX_PER_RECIPIENT:
            mails[:] = mails[-MAIL_MAX_PER_RECIPIENT:]
        self._dirty.add(mail.recipient)

    def get_mail(self, recipient_id: str, mail_id: str) -> Mail | None:
        """Acha um mail por ID na inbox do recipient."""
        for m in self._load(recipient_id):
            if m.id == mail_id:
                return m
        return None

    def mark_read(self, recipient_id: str, mail_id: str) -> bool:
        """Marca mail como lido. Retorna False se não existe."""
        for m in self._load(recipient_id):
            if m.id == mail_id:
                if m.read_at is None:
                    m.read_at = datetime.now(timezone.utc).isoformat()
                    self._dirty.add(recipient_id)
                return True
        return False

    def delete_mail(self, recipient_id: str, mail_id: str) -> bool:
        """Remove um mail do inbox. Retorna False se não existe."""
        mails = self._load(recipient_id)
        for i, m in enumerate(mails):
            if m.id == mail_id:
                mails.pop(i)
                self._dirty.add(recipient_id)
                return True
        return False

    def count_unread(self, recipient_id: str) -> int:
        """Conta mail não-lido (não expirado)."""
        return sum(
            1 for m in self._load(recipient_id)
            if not m.is_read() and not self._is_expired(m)
        )

    def count_total(self, recipient_id: str) -> int:
        """Conta total de mail (lido + não-lido, não expirado)."""
        return sum(
            1 for m in self._load(recipient_id)
            if not self._is_expired(m)
        )

    def tick_expiration(self) -> int:
        """Remove mail expirado de TODAS as inboxes. Chamado pelo Hermes on_tick.

        Retorna o número de mail removido.
        """
        removed = 0
        recipients = list(self._cache.keys())
        for rid in recipients:
            mails = self._cache[rid]
            before = len(mails)
            mails[:] = [m for m in mails if not self._is_expired(m)]
            if len(mails) < before:
                removed += before - len(mails)
                self._dirty.add(rid)
        # Flush tudo que tá dirty
        for rid in list(self._dirty):
            self._save(rid)
        return removed

    def flush(self) -> None:
        """Salva todas as inboxes dirty no disco."""
        for rid in list(self._dirty):
            self._save(rid)

    def _is_expired(self, mail: Mail) -> bool:
        if not mail.expires_at:
            return False
        try:
            expires = datetime.fromisoformat(mail.expires_at)
        except ValueError:
            return False
        return datetime.now(timezone.utc) > expires


def make_mail(
    sender_id: str,
    sender_name: str,
    recipient_id: str,
    subject: str,
    body: str,
    expiry_days: int = MAIL_EXPIRY_DAYS,
    via_courier: bool = False,
) -> Mail:
    """Fábrica que gera Mail com id único e timestamp atual."""
    now = datetime.now(timezone.utc)
    expires = (
        now.replace(microsecond=0).isoformat()
        if expiry_days == 0
        else None
    )
    if expiry_days > 0:
        from datetime import timedelta
        expires_dt = now + timedelta(days=expiry_days)
        expires = expires_dt.replace(microsecond=0).isoformat()
    return Mail(
        id=f"M{int(time.time())}_{uuid.uuid4().hex[:6]}",
        sender=sender_id,
        sender_name=sender_name,
        recipient=recipient_id,
        subject=subject[:MAIL_MAX_SUBJECT_LEN],
        body=body[:MAIL_MAX_BODY_LEN],
        sent_at=now.replace(microsecond=0).isoformat(),
        expires_at=expires,
        via_courier=via_courier,
    )

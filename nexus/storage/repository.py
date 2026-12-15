"""Conversation store. Returns plain records so callers never hold ORM sessions."""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import UTC, datetime

from sqlalchemy import Engine, func, select
from sqlalchemy.orm import Session

from nexus.storage.models import Conversation, Message, ProviderUsage, User

LOCAL_USER_ID = "local-user"
DEFAULT_TITLE = "New chat"


def _new_id() -> str:
    return uuid.uuid4().hex


def _utcnow() -> datetime:
    # Stored as naive UTC; SQLite has no timezone type.
    return datetime.now(UTC).replace(tzinfo=None)


@dataclass(frozen=True)
class ConversationRecord:
    id: str
    title: str
    updated_at: datetime


@dataclass(frozen=True)
class MessageRecord:
    id: str
    conversation_id: str
    seq: int
    role: str
    content: str
    status: str
    stop_reason: str | None


class ConversationNotFound(Exception):
    pass


class ConversationStore:
    def __init__(self, engine: Engine) -> None:
        self._engine = engine
        with Session(engine) as session, session.begin():
            if session.get(User, LOCAL_USER_ID) is None:
                session.add(User(id=LOCAL_USER_ID, preferences={}, created_at=_utcnow()))

    def create_conversation(self, title: str = DEFAULT_TITLE) -> ConversationRecord:
        now = _utcnow()
        conversation_id = _new_id()
        with Session(self._engine) as session, session.begin():
            session.add(
                Conversation(
                    id=conversation_id,
                    user_id=LOCAL_USER_ID,
                    title=title[:200],
                    created_at=now,
                    updated_at=now,
                )
            )
        return ConversationRecord(id=conversation_id, title=title[:200], updated_at=now)

    def list_conversations(self) -> list[ConversationRecord]:
        with Session(self._engine) as session:
            rows = session.scalars(
                select(Conversation)
                .where(Conversation.user_id == LOCAL_USER_ID)
                .order_by(Conversation.updated_at.desc())
            ).all()
            return [ConversationRecord(r.id, r.title, r.updated_at) for r in rows]

    def get_messages(self, conversation_id: str) -> list[MessageRecord]:
        with Session(self._engine) as session:
            rows = session.scalars(
                select(Message)
                .where(Message.conversation_id == conversation_id)
                .order_by(Message.seq)
            ).all()
            return [_to_record(r) for r in rows]

    def add_message(
        self,
        conversation_id: str,
        role: str,
        content: str,
        *,
        status: str = "complete",
        stop_reason: str | None = None,
        device_id: str | None = None,
    ) -> MessageRecord:
        with Session(self._engine) as session, session.begin():
            conv = session.get(Conversation, conversation_id)
            if conv is None:
                raise ConversationNotFound(conversation_id)
            last_seq = session.scalar(
                select(func.max(Message.seq)).where(Message.conversation_id == conversation_id)
            )
            seq = (last_seq or 0) + 1
            now = _utcnow()
            msg = Message(
                id=_new_id(),
                conversation_id=conversation_id,
                seq=seq,
                role=role,
                content=content,
                status=status,
                stop_reason=stop_reason,
                device_id=device_id,
                created_at=now,
            )
            session.add(msg)
            conv.updated_at = now
            if seq == 1 and role == "user" and conv.title == DEFAULT_TITLE:
                conv.title = _title_from(content)
            session.flush()
            return _to_record(msg)

    def record_usage(
        self,
        message_id: str,
        *,
        provider: str,
        model: str,
        input_tokens: int | None,
        output_tokens: int | None,
    ) -> None:
        with Session(self._engine) as session, session.begin():
            session.add(
                ProviderUsage(
                    id=_new_id(),
                    message_id=message_id,
                    provider=provider,
                    model=model,
                    input_tokens=input_tokens,
                    output_tokens=output_tokens,
                    reported_cost=None,
                    created_at=_utcnow(),
                )
            )


def _title_from(text: str) -> str:
    first_line = " ".join(text.strip().split())
    return (first_line[:57] + "...") if len(first_line) > 60 else (first_line or DEFAULT_TITLE)


def _to_record(row: Message) -> MessageRecord:
    return MessageRecord(
        id=row.id,
        conversation_id=row.conversation_id,
        seq=row.seq,
        role=row.role,
        content=row.content,
        status=row.status,
        stop_reason=row.stop_reason,
    )

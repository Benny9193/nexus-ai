from __future__ import annotations

from pathlib import Path

import pytest
from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from sqlalchemy import Engine, text
from sqlalchemy.exc import IntegrityError

from nexus.storage.db import create_db_engine, run_migrations
from nexus.storage.models import Base
from nexus.storage.repository import ConversationNotFound, ConversationStore


def test_migrations_match_models(engine: Engine) -> None:
    with engine.connect() as connection:
        context = MigrationContext.configure(connection)
        assert compare_metadata(context, Base.metadata) == []


def test_wal_and_foreign_keys_enabled(engine: Engine) -> None:
    with engine.connect() as connection:
        assert connection.execute(text("PRAGMA journal_mode")).scalar() == "wal"
        assert connection.execute(text("PRAGMA foreign_keys")).scalar() == 1


def test_foreign_keys_are_enforced(engine: Engine, store: ConversationStore) -> None:
    with pytest.raises(IntegrityError), engine.begin() as connection:
        connection.execute(
            text(
                "INSERT INTO messages (id, conversation_id, seq, role, content, status, created_at)"
                " VALUES ('m1', 'missing', 1, 'user', 'x', 'complete', '2026-01-01 00:00:00')"
            )
        )


def test_migrations_are_idempotent(db_path: Path) -> None:
    engine = create_db_engine(db_path)
    run_migrations(engine)
    run_migrations(engine)
    engine.dispose()


def test_history_survives_restart(db_path: Path) -> None:
    first = create_db_engine(db_path)
    run_migrations(first)
    store = ConversationStore(first)
    conv = store.create_conversation()
    store.add_message(conv.id, "user", "What is WAL?")
    store.add_message(conv.id, "assistant", "A journal mode.")
    first.dispose()

    second = create_db_engine(db_path)
    run_migrations(second)
    reopened = ConversationStore(second)
    conversations = reopened.list_conversations()
    assert [c.title for c in conversations] == ["What is WAL?"]
    messages = reopened.get_messages(conversations[0].id)
    assert [(m.seq, m.role, m.content) for m in messages] == [
        (1, "user", "What is WAL?"),
        (2, "assistant", "A journal mode."),
    ]
    second.dispose()


def test_add_message_to_unknown_conversation(store: ConversationStore) -> None:
    with pytest.raises(ConversationNotFound):
        store.add_message("nope", "user", "hi")


def test_long_first_message_is_truncated_for_title(store: ConversationStore) -> None:
    conv = store.create_conversation()
    store.add_message(conv.id, "user", "word " * 50)
    title = store.list_conversations()[0].title
    assert len(title) <= 60
    assert title.endswith("...")

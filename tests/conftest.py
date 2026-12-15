from __future__ import annotations

import os
import sys
from collections.abc import Iterator
from pathlib import Path

import pytest
from sqlalchemy import Engine

# Qt must not need a display in tests/CI.
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).parent))

from nexus.storage.db import create_db_engine, run_migrations  # noqa: E402
from nexus.storage.repository import ConversationStore  # noqa: E402

REPO_ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def db_path(tmp_path: Path) -> Path:
    return tmp_path / "data" / "nexus.db"


@pytest.fixture
def engine(db_path: Path) -> Iterator[Engine]:
    eng = create_db_engine(db_path)
    run_migrations(eng)
    yield eng
    eng.dispose()


@pytest.fixture
def store(engine: Engine) -> ConversationStore:
    return ConversationStore(engine)

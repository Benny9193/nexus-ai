"""Desktop slice: type, stream, stop, and recover history after a restart (offscreen Qt)."""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

import pytest
from fakes import FakeProvider, InMemoryVault
from nexus_desktop.main_window import MainWindow
from nexus_desktop.runner import AsyncRunner
from nexus_desktop.settings_dialog import SettingsDialog
from PySide6.QtCore import Qt
from pytestqt.qtbot import QtBot

from nexus.config import Preferences
from nexus.core.chat import ChatService
from nexus.storage.db import create_db_engine, run_migrations
from nexus.storage.repository import ConversationStore


@pytest.fixture
def runner() -> Iterator[AsyncRunner]:
    instance = AsyncRunner()
    yield instance
    instance.stop()


def open_window(
    qtbot: QtBot, db_path: Path, runner: AsyncRunner, provider: FakeProvider
) -> tuple[MainWindow, ConversationStore]:
    engine = create_db_engine(db_path)
    run_migrations(engine)
    store = ConversationStore(engine)
    prefs = [Preferences()]
    window = MainWindow(
        store=store,
        chat=ChatService(store, lambda _p: provider, lambda: prefs[0]),
        runner=runner,
        vault=InMemoryVault(),
        load_prefs=lambda: prefs[0],
        save_prefs=lambda new: prefs.__setitem__(0, new),
    )
    qtbot.addWidget(window)
    return window, store


def test_send_streams_reply_and_history_survives_restart(
    qtbot: QtBot, db_path: Path, runner: AsyncRunner
) -> None:
    window, _ = open_window(qtbot, db_path, runner, FakeProvider(["Four", "."]))
    window.input.setPlainText("What is 2 + 2?")
    qtbot.mouseClick(window.send_button, Qt.MouseButton.LeftButton)
    assert window.is_busy
    assert window.stop_button.isEnabled()
    assert not window.send_button.isEnabled()

    qtbot.waitUntil(lambda: not window.is_busy, timeout=5000)

    text = window.transcript.toPlainText()
    assert "What is 2 + 2?" in text
    assert "Four." in text
    assert window.send_button.isEnabled()
    assert window.conversations.count() == 1
    window.close()

    # "Restart": a new window over the same database file.
    reopened, _ = open_window(qtbot, db_path, runner, FakeProvider())
    assert reopened.conversations.count() == 1
    assert reopened.conversations.item(0).text() == "What is 2 + 2?"
    restored = reopened.transcript.toPlainText()
    assert "What is 2 + 2?" in restored
    assert "Four." in restored


def test_stop_cancels_and_marks_reply_stopped(
    qtbot: QtBot, db_path: Path, runner: AsyncRunner
) -> None:
    provider = FakeProvider(["one ", "two ", "three ", "four"], delay=0.2)
    window, store = open_window(qtbot, db_path, runner, provider)
    window.input.setPlainText("count slowly")
    window.send()
    qtbot.waitUntil(lambda: "one " in window.transcript.toPlainText(), timeout=5000)

    qtbot.mouseClick(window.stop_button, Qt.MouseButton.LeftButton)
    qtbot.waitUntil(lambda: not window.is_busy, timeout=5000)

    text = window.transcript.toPlainText()
    assert "[stopped]" in text
    assert "four" not in text
    conversation = store.list_conversations()[0]
    saved = store.get_messages(conversation.id)
    assert saved[-1].status == "cancelled"
    assert "four" not in saved[-1].content


def test_provider_failure_is_shown_not_hidden(
    qtbot: QtBot, db_path: Path, runner: AsyncRunner
) -> None:
    window, _ = open_window(qtbot, db_path, runner, FakeProvider(["x"], fail_after=0))
    window.input.setPlainText("hello")
    window.send()
    qtbot.waitUntil(lambda: not window.is_busy, timeout=5000)
    assert "[fake provider failure]" in window.transcript.toPlainText()


def test_local_only_refusal_is_shown(qtbot: QtBot, db_path: Path, runner: AsyncRunner) -> None:
    provider = FakeProvider(local=False)
    window, _ = open_window(qtbot, db_path, runner, provider)
    window.input.setPlainText("hello")
    window.send()
    qtbot.waitUntil(lambda: not window.is_busy, timeout=5000)
    assert "Local-only mode is on" in window.transcript.toPlainText()
    assert provider.calls == []


def test_model_output_is_not_rendered_as_html(
    qtbot: QtBot, db_path: Path, runner: AsyncRunner
) -> None:
    window, _ = open_window(qtbot, db_path, runner, FakeProvider(["<b>bold</b><img src=x>"]))
    window.input.setPlainText("hi")
    window.send()
    qtbot.waitUntil(lambda: not window.is_busy, timeout=5000)
    assert "<b>bold</b><img src=x>" in window.transcript.toPlainText()


def test_settings_key_goes_to_vault_and_is_never_displayed(qtbot: QtBot) -> None:
    vault = InMemoryVault()
    dialog = SettingsDialog(Preferences(), vault)
    qtbot.addWidget(dialog)
    dialog.provider.setCurrentIndex(dialog.provider.findData("anthropic"))
    dialog.local_only.setChecked(False)
    dialog.key_input.setText("example-key-value")
    dialog._save()

    assert vault.values == {"anthropic_api_key": "example-key-value"}
    prefs = dialog.preferences()
    assert (prefs.provider, prefs.local_only) == ("anthropic", False)
    assert "example-key-value" not in prefs.model_dump_json()
    assert dialog.key_input.text() == ""

    again = SettingsDialog(prefs, vault)
    qtbot.addWidget(again)
    assert again.key_status.text() == "A key is stored."
    assert again.key_input.text() == ""

"""Main chat window: conversation list, streaming transcript, send and stop."""

from __future__ import annotations

import asyncio
import logging
from collections.abc import Callable
from concurrent.futures import Future

from PySide6.QtCore import QObject, Qt, Signal
from PySide6.QtGui import QCloseEvent, QKeyEvent, QTextCharFormat, QTextCursor
from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QPlainTextEdit,
    QPushButton,
    QSplitter,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from nexus.config import Preferences
from nexus.core.chat import ChatService, ReplyCompleted, ReplyDelta
from nexus.providers.base import ProviderError
from nexus.storage.repository import ConversationStore, MessageRecord
from nexus.vault import SecretVault
from nexus_desktop.runner import AsyncRunner
from nexus_desktop.settings_dialog import SettingsDialog

log = logging.getLogger(__name__)


class _Bridge(QObject):
    """Carries results from the worker thread to the UI thread (queued signals)."""

    delta = Signal(str)
    completed = Signal(str)  # stop_reason, or "" when the provider gave none
    failed = Signal(str)
    cancelled = Signal()


class _Input(QPlainTextEdit):
    submitted = Signal()

    def keyPressEvent(self, event: QKeyEvent) -> None:  # noqa: N802 (Qt override)
        is_enter = event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter)
        if is_enter and not event.modifiers() & Qt.KeyboardModifier.ShiftModifier:
            self.submitted.emit()
            return
        super().keyPressEvent(event)


class MainWindow(QMainWindow):
    def __init__(
        self,
        *,
        store: ConversationStore,
        chat: ChatService,
        runner: AsyncRunner,
        vault: SecretVault,
        load_prefs: Callable[[], Preferences],
        save_prefs: Callable[[Preferences], None],
    ) -> None:
        super().__init__()
        self._store = store
        self._chat = chat
        self._runner = runner
        self._vault = vault
        self._load_prefs = load_prefs
        self._save_prefs = save_prefs
        self._conversation_id: str | None = None
        self._future: Future[None] | None = None
        self._reply_has_text = False

        self._bridge = _Bridge()
        self._bridge.delta.connect(self._on_delta)
        self._bridge.completed.connect(self._on_completed)
        self._bridge.failed.connect(self._on_failed)
        self._bridge.cancelled.connect(self._on_cancelled)

        self.setWindowTitle("Nexus AI")
        self.resize(1000, 680)

        self.conversations = QListWidget()
        self.conversations.currentItemChanged.connect(self._on_conversation_selected)
        self.new_chat_button = QPushButton("New chat")
        self.new_chat_button.clicked.connect(self._new_chat)
        self.settings_button = QPushButton("Settings")
        self.settings_button.clicked.connect(self._open_settings)

        side = QWidget()
        side_layout = QVBoxLayout(side)
        side_layout.setContentsMargins(0, 0, 0, 0)
        side_layout.addWidget(self.new_chat_button)
        side_layout.addWidget(self.conversations, 1)
        side_layout.addWidget(self.settings_button)

        self.transcript = QTextEdit()
        self.transcript.setReadOnly(True)
        self.transcript.setAccessibleName("Conversation transcript")
        self.input = _Input()
        self.input.setPlaceholderText("Message Nexus (Enter to send, Shift+Enter for a new line)")
        self.input.setAccessibleName("Message")
        self.input.setFixedHeight(90)
        self.input.submitted.connect(self.send)
        self.send_button = QPushButton("Send")
        self.send_button.clicked.connect(self.send)
        self.stop_button = QPushButton("Stop")
        self.stop_button.clicked.connect(self.stop)
        self.stop_button.setEnabled(False)

        buttons = QVBoxLayout()
        buttons.addWidget(self.send_button)
        buttons.addWidget(self.stop_button)
        buttons.addStretch(1)
        entry = QHBoxLayout()
        entry.addWidget(self.input, 1)
        entry.addLayout(buttons)

        main = QWidget()
        main_layout = QVBoxLayout(main)
        main_layout.addWidget(self.transcript, 1)
        main_layout.addLayout(entry)

        splitter = QSplitter()
        splitter.addWidget(side)
        splitter.addWidget(main)
        splitter.setStretchFactor(1, 1)
        splitter.setSizes([240, 760])
        self.setCentralWidget(splitter)

        self.provider_label = QLabel()
        self.statusBar().addPermanentWidget(self.provider_label)
        self._refresh_provider_label()
        self._reload_conversations(select_first=True)

    # ---- state ---------------------------------------------------------------------

    @property
    def is_busy(self) -> bool:
        return self._future is not None

    def _set_busy(self, busy: bool) -> None:
        self.send_button.setEnabled(not busy)
        self.stop_button.setEnabled(busy)
        self.conversations.setEnabled(not busy)
        self.new_chat_button.setEnabled(not busy)
        self.settings_button.setEnabled(not busy)

    def _refresh_provider_label(self) -> None:
        prefs = self._load_prefs()
        where = "local only" if prefs.local_only else "cloud allowed"
        self.provider_label.setText(
            f"{prefs.provider} · {prefs.model_for(prefs.provider)} · {where}"
        )

    # ---- conversations -------------------------------------------------------------

    def _reload_conversations(self, *, select_first: bool = False) -> None:
        self.conversations.blockSignals(True)
        self.conversations.clear()
        for conv in self._store.list_conversations():
            item = QListWidgetItem(conv.title)
            item.setData(Qt.ItemDataRole.UserRole, conv.id)
            self.conversations.addItem(item)
            if conv.id == self._conversation_id:
                self.conversations.setCurrentItem(item)
        self.conversations.blockSignals(False)
        if select_first and self._conversation_id is None and self.conversations.count():
            self.conversations.setCurrentRow(0)

    def _on_conversation_selected(self, item: QListWidgetItem | None) -> None:
        if item is None:
            return
        self._conversation_id = item.data(Qt.ItemDataRole.UserRole)
        self.transcript.clear()
        for message in self._store.get_messages(self._conversation_id):
            self._render_saved(message)

    def _new_chat(self) -> None:
        self._conversation_id = None
        self.conversations.setCurrentRow(-1)
        self.transcript.clear()
        self.input.setFocus()

    # ---- transcript ----------------------------------------------------------------

    def _append(self, text: str, *, bold: bool = False, italic: bool = False) -> None:
        # Plain-text insertion only: model output is never interpreted as HTML.
        cursor = self.transcript.textCursor()
        cursor.movePosition(QTextCursor.MoveOperation.End)
        fmt = QTextCharFormat()
        fmt.setFontWeight(700 if bold else 400)
        fmt.setFontItalic(italic)
        cursor.insertText(text, fmt)
        self.transcript.setTextCursor(cursor)
        self.transcript.ensureCursorVisible()

    def _append_heading(self, who: str) -> None:
        if not self.transcript.document().isEmpty():
            self._append("\n\n")
        self._append(f"{who}\n", bold=True)

    def _render_saved(self, message: MessageRecord) -> None:
        self._append_heading("You" if message.role == "user" else "Nexus")
        self._append(message.content)
        if message.status == "cancelled":
            self._append("\n[stopped]", italic=True)
        elif message.status == "failed":
            self._append("\n[interrupted by an error]", italic=True)
        elif message.stop_reason and message.stop_reason not in _NORMAL_STOPS:
            self._append(f"\n[{_stop_note(message.stop_reason)}]", italic=True)

    # ---- send / stop ---------------------------------------------------------------

    def send(self) -> None:
        text = self.input.toPlainText().strip()
        if not text or self.is_busy:
            return
        if self._conversation_id is None:
            self._conversation_id = self._store.create_conversation().id
        conversation_id = self._conversation_id
        self.input.clear()
        self._append_heading("You")
        self._append(text)
        self._append_heading("Nexus")
        self._reply_has_text = False
        self._set_busy(True)
        self.statusBar().showMessage("Thinking...")
        self._future = self._runner.submit(self._consume(conversation_id, text))

    def stop(self) -> None:
        if self._future is not None:
            self._future.cancel()

    async def _consume(self, conversation_id: str, text: str) -> None:
        """Runs on the worker loop; only emits signals, never touches widgets."""
        try:
            async for event in self._chat.stream_reply(conversation_id, text):
                if isinstance(event, ReplyDelta):
                    self._bridge.delta.emit(event.text)
                elif isinstance(event, ReplyCompleted):
                    self._bridge.completed.emit(event.stop_reason or "")
        except asyncio.CancelledError:
            self._bridge.cancelled.emit()
            raise
        except ProviderError as exc:
            self._bridge.failed.emit(exc.user_message)
        except Exception:
            log.exception("unexpected error while generating a reply")
            self._bridge.failed.emit("Something went wrong. Details are in the Nexus log file.")

    def _finish(self, status: str) -> None:
        self._future = None
        self._set_busy(False)
        self.statusBar().showMessage(status, 5000)
        self._reload_conversations()
        self.input.setFocus()

    def _on_delta(self, text: str) -> None:
        self._reply_has_text = True
        self._append(text)

    def _note(self, text: str) -> None:
        prefix = "\n" if self._reply_has_text else ""
        self._append(f"{prefix}[{text}]", italic=True)

    def _on_completed(self, stop_reason: str) -> None:
        if stop_reason and stop_reason not in _NORMAL_STOPS:
            self._note(_stop_note(stop_reason))
        self._finish("")

    def _on_failed(self, message: str) -> None:
        self._note(message)
        self._finish("Request failed")

    def _on_cancelled(self) -> None:
        self._note("stopped")
        self._finish("Stopped")

    # ---- settings / shutdown -------------------------------------------------------

    def _open_settings(self) -> None:
        dialog = SettingsDialog(self._load_prefs(), self._vault, self)
        if dialog.exec():
            self._save_prefs(dialog.preferences())
            self._refresh_provider_label()

    def closeEvent(self, event: QCloseEvent) -> None:  # noqa: N802 (Qt override)
        self.stop()
        super().closeEvent(event)


_NORMAL_STOPS = {"end_turn", "stop", "stop_sequence"}


def _stop_note(stop_reason: str) -> str:
    if stop_reason in ("max_tokens", "length"):
        return "reply cut off at the output limit"
    if stop_reason == "refusal":
        return "the model declined this request"
    return f"stopped: {stop_reason}"

"""Drive the real Nexus desktop window against real Ollama (Phase 1 evidence).

Usage: .venv/Scripts/python.exe scripts/phase1_evidence.py run|reopen <evidence_dir>
Set NEXUS_DATA_DIR to a throwaway folder first; run `run`, then `reopen` in a new process.
Needs Ollama on loopback with the default model (llama3.2) pulled.
"""

from __future__ import annotations

import sys
import time
from pathlib import Path

from nexus_desktop.main_window import MainWindow
from nexus_desktop.runner import AsyncRunner
from PySide6.QtCore import QElapsedTimer, QPoint, Qt, QTimer
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from nexus.config import Settings, load_preferences, save_preferences
from nexus.core.chat import ChatService
from nexus.providers.registry import make_resolver
from nexus.storage.db import create_db_engine, run_migrations
from nexus.storage.repository import ConversationStore
from nexus.vault import KeyringVault


def wait(app: QApplication, cond, timeout_s: float) -> bool:
    end = time.monotonic() + timeout_s
    while time.monotonic() < end:
        app.processEvents()
        if cond():
            return True
        time.sleep(0.01)
    return cond()


def main() -> int:
    mode, evidence = sys.argv[1], Path(sys.argv[2])
    settings = Settings()
    settings.data_dir.mkdir(parents=True, exist_ok=True)
    engine = create_db_engine(settings.db_path)
    run_migrations(engine)
    store = ConversationStore(engine)
    vault = KeyringVault()
    load = lambda: load_preferences(settings.preferences_path)  # noqa: E731
    save = lambda p: save_preferences(settings.preferences_path, p)  # noqa: E731
    chat = ChatService(store, make_resolver(vault), load)
    runner = AsyncRunner()
    app = QApplication(sys.argv)
    w = MainWindow(
        store=store, chat=chat, runner=runner, vault=vault, load_prefs=load, save_prefs=save
    )
    w.show()
    wait(app, lambda: False, 1.0)
    print("platform:", app.platformName(), "| status bar:", w.provider_label.text())

    try:
        if mode == "run":
            # M2: real reply streams to completion.
            w.input.setPlainText("In one short sentence, what is the capital of France?")
            QTest.mouseClick(w.send_button, Qt.MouseButton.LeftButton)
            ok = wait(app, lambda: not w.is_busy, 180)
            print("reply 1 finished:", ok)
            print("transcript 1:\n" + w.transcript.toPlainText())
            w.grab().save(str(evidence / "phase1-real-ollama-reply.png"))

            # M4 + Stop: long reply; measure UI-thread gaps, move the window, press Stop.
            QTest.mouseClick(w.new_chat_button, Qt.MouseButton.LeftButton)
            w.input.setPlainText("Write a 600-word story about a lighthouse keeper.")
            QTest.mouseClick(w.send_button, Qt.MouseButton.LeftButton)
            got_text = wait(
                app,
                lambda: (
                    "\n" in w.transcript.toPlainText().split("Nexus\n", 1)[-1]
                    or len(w.transcript.toPlainText().split("Nexus\n", 1)[-1]) > 40
                ),
                180,
            )
            print("streaming started:", got_text)
            gaps: list[int] = []
            clock = QElapsedTimer()
            clock.start()
            tick = QTimer()
            tick.setInterval(20)

            def on_tick() -> None:
                gaps.append(clock.restart())

            tick.timeout.connect(on_tick)
            tick.start()
            start_pos = w.pos()
            w.move(start_pos + QPoint(60, 40))
            wait(app, lambda: False, 3.0)
            moved = w.pos() != start_pos
            chars_before_stop = len(w.transcript.toPlainText())
            print("stop enabled during reply:", w.stop_button.isEnabled())
            QTest.mouseClick(w.stop_button, Qt.MouseButton.LeftButton)
            stopped = wait(app, lambda: not w.is_busy, 15)
            tick.stop()
            print(f"window moved during reply: {moved}; stop finished: {stopped}")
            print(f"UI timer ticks: {len(gaps)}, max gap {max(gaps)} ms (interval 20 ms)")
            print("transcript 2 tail:", repr(w.transcript.toPlainText()[-160:]))
            print("chars at stop:", chars_before_stop)
            w.grab().save(str(evidence / "phase1-real-ollama-stopped.png"))
        else:
            # Restart: fresh process over the same database.
            print(
                "conversations after restart:",
                [w.conversations.item(i).text() for i in range(w.conversations.count())],
            )
            for conv in store.list_conversations():
                for m in store.get_messages(conv.id):
                    print(
                        f"  [{conv.title[:30]}] {m.role:9} status={m.status:9} "
                        f"stop={m.stop_reason} chars={len(m.content)}"
                    )
            w.grab().save(str(evidence / "phase1-real-ollama-after-restart.png"))
    finally:
        w.close()
        runner.stop()
        engine.dispose()
    return 0


if __name__ == "__main__":
    sys.exit(main())
